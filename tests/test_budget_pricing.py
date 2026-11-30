import json
from types import SimpleNamespace

import pytest

from leanrules.budget import BudgetExceeded, BudgetGuard
from leanrules.gemini import GeminiClient, backoff_delay
from leanrules.pricing import Usage, cost_usd

PRICING = {"input_per_million": 0.75, "output_per_million": 3.75, "cached_input_per_million": 0.075}


def test_usage_from_metadata_reads_api_fields():
    um = SimpleNamespace(prompt_token_count=1000, cached_content_token_count=400,
                         candidates_token_count=50, thoughts_token_count=30, total_token_count=1080,
                         tool_use_prompt_token_count=None)
    u = Usage.from_metadata(um)
    assert (u.calls, u.input_tokens, u.cached_tokens, u.output_tokens, u.thinking_tokens,
            u.total_tokens) == (1, 1000, 400, 50, 30, 1080)


def test_usage_from_missing_metadata_counts_the_call():
    assert Usage.from_metadata(None).calls == 1


def test_cost_bills_cache_and_thinking_correctly():
    u = Usage(calls=1, input_tokens=1_000_000, cached_tokens=200_000, output_tokens=100_000,
              thinking_tokens=100_000, total_tokens=1_200_000)
    expected = 0.8 * 0.75 + 0.2 * 0.075 + 0.2 * 3.75
    assert cost_usd(u, PRICING) == pytest.approx(expected)


def test_guard_blocks_when_call_cap_reached(tmp_path):
    g = BudgetGuard(tmp_path / "ledger.jsonl", max_calls=2, max_total_tokens=10**9, pricing=PRICING)
    for _ in range(2):
        g.check()
        g.record(Usage(calls=1, total_tokens=5), "t", "m")
    with pytest.raises(BudgetExceeded, match="call cap"):
        g.check()


def test_guard_blocks_on_token_and_cost_caps(tmp_path):
    g = BudgetGuard(tmp_path / "a.jsonl", 100, max_total_tokens=50, pricing=PRICING)
    g.record(Usage(calls=1, total_tokens=50), "t", "m")
    with pytest.raises(BudgetExceeded, match="token cap"):
        g.check()
    g2 = BudgetGuard(tmp_path / "b.jsonl", 100, 10**9, PRICING, max_cost_usd=0.001)
    g2.record(Usage(calls=1, input_tokens=10_000, total_tokens=10_000), "t", "m")
    with pytest.raises(BudgetExceeded, match="cost cap"):
        g2.check()


def test_guard_reloads_ledger_so_caps_survive_restart(tmp_path):
    path = tmp_path / "ledger.jsonl"
    g = BudgetGuard(path, max_calls=3, max_total_tokens=10**9, pricing=PRICING)
    g.record(Usage(calls=1, total_tokens=7), "t", "m")
    g.record(Usage(calls=1, total_tokens=8), "t", "m")
    restarted = BudgetGuard(path, max_calls=3, max_total_tokens=10**9, pricing=PRICING)
    assert restarted.used.calls == 2 and restarted.used.total_tokens == 15
    assert json.loads(path.read_text().splitlines()[0])["purpose"] == "t"


def test_backoff_grows_and_is_capped():
    assert 4 <= backoff_delay(0, 4, 120) < 5
    assert 16 <= backoff_delay(2, 4, 120) < 17
    assert 120 <= backoff_delay(10, 4, 120) < 121


class FakeAPIError(Exception):
    pass


def make_client(tmp_path, responses, monkeypatch, max_calls=100):
    """GeminiClient with a fake SDK client; responses are exceptions or response objects."""
    import leanrules.gemini as gem

    class Err(gem.errors.APIError):
        def __init__(self, code):
            self.code = code

    calls = []

    def generate_content(model, contents, config):
        calls.append(1)
        item = responses.pop(0)
        if isinstance(item, int):
            raise Err(item)
        return item

    fake_sdk = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    cfg = {"model": {"name": "m"}, "budget": {"max_calls": max_calls, "max_total_tokens": 10**9},
           "pricing": PRICING, "eval": {"ledger_file": str(tmp_path / "l.jsonl")},
           "retry": {"max_retries": 3, "base_delay_seconds": 0, "max_delay_seconds": 0}}
    guard = BudgetGuard(tmp_path / "l.jsonl", max_calls, 10**9, PRICING)
    monkeypatch.setattr(gem.time, "sleep", lambda s: None)
    return GeminiClient(cfg, guard=guard, client=fake_sdk), calls


def ok_response():
    um = SimpleNamespace(prompt_token_count=10, candidates_token_count=2, total_token_count=12)
    return SimpleNamespace(usage_metadata=um)


def test_429_is_retried_then_succeeds(tmp_path, monkeypatch):
    client, calls = make_client(tmp_path, [429, 503, ok_response()], monkeypatch)
    _, usage = client.generate("hi", None, "test")
    assert len(calls) == 3 and usage.total_tokens == 12
    assert client.guard.used.calls == 1  # failed attempts are not billed calls


def test_non_retryable_error_is_raised(tmp_path, monkeypatch):
    import leanrules.gemini as gem
    client, _ = make_client(tmp_path, [400], monkeypatch)
    with pytest.raises(gem.errors.APIError):
        client.generate("hi", None, "test")


def test_402_no_credits_is_fatal_and_not_retried(tmp_path, monkeypatch):
    import leanrules.gemini as gem
    client, calls = make_client(tmp_path, [402, ok_response()], monkeypatch)
    with pytest.raises(gem.errors.APIError) as info:
        client.generate("hi", None, "test")
    assert len(calls) == 1 and gem.is_fatal(info.value)
    assert not gem.is_fatal(ValueError("x"))


def test_generate_refuses_when_budget_exhausted(tmp_path, monkeypatch):
    client, calls = make_client(tmp_path, [ok_response()], monkeypatch, max_calls=1)
    client.generate("hi", None, "test")
    with pytest.raises(BudgetExceeded):
        client.generate("hi", None, "test")
    assert len(calls) == 1
