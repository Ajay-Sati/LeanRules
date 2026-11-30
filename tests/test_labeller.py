"""Label schema and labeller logic. The Gemini client is mocked (allowed in unit tests only)."""
import json
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from leanrules.labeller import Label, LabelResponse, RuleLabel, label_rules, parse_label_response
from leanrules.pricing import Usage
from leanrules.splitter import Rule


def rules(n):
    return [Rule(f"R{i:03d}", f"rule {i}", "S", "bullet", i) for i in range(1, n + 1)]


def test_schema_accepts_valid_and_squashes_reason_to_one_line():
    item = RuleLabel(rule_id="R001", label="overview", reason="  line one\nline two ")
    assert item.label is Label.overview
    assert item.reason == "line one line two"


def test_schema_rejects_unknown_label_and_empty_reason():
    with pytest.raises(ValidationError):
        RuleLabel(rule_id="R001", label="important", reason="x")
    with pytest.raises(ValidationError):
        RuleLabel(rule_id="R001", label="overview", reason="   ")


def test_json_schema_lists_all_six_labels():
    schema = json.dumps(LabelResponse.model_json_schema())
    for label in ["overview", "non_standard_practice", "command_or_tooling", "duplicate",
                  "obvious_from_code", "other"]:
        assert label in schema


def test_parse_ignores_unknown_ids_and_clears_duplicate_of_for_non_duplicates():
    text = json.dumps({"labels": [
        {"rule_id": "R001", "label": "overview", "reason": "r", "duplicate_of": "R009"},
        {"rule_id": "R999", "label": "other", "reason": "r"},
        {"rule_id": "R001", "label": "other", "reason": "second answer ignored"},
    ]})
    out = parse_label_response(text, ["R001", "R002"])
    assert list(out) == ["R001"]
    assert out["R001"].label is Label.overview and out["R001"].duplicate_of is None


def test_parse_rejects_malformed_json():
    with pytest.raises(ValidationError):
        parse_label_response('{"labels": [{"rule_id": "R001"}]}', ["R001"])


class FakeGemini:
    """Returns canned JSON answers in order and records how many rules each prompt contained."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.prompts = []

    def generate(self, prompt, config, purpose):
        self.prompts.append(prompt)
        return SimpleNamespace(text=json.dumps(self.answers.pop(0))), Usage(calls=1, total_tokens=10)


def test_label_rules_asks_again_for_missing_rules():
    first = {"labels": [{"rule_id": "R001", "label": "overview", "reason": "a"}]}
    second = {"labels": [{"rule_id": "R002", "label": "duplicate", "reason": "b", "duplicate_of": "R001"}]}
    fake = FakeGemini([first, second])
    labels, usages = label_rules(rules(2), "repo view", fake)
    assert len(fake.prompts) == 2
    assert '"rule_id": "R001"' not in fake.prompts[1]  # only the missing rule is asked again
    assert labels["R002"].duplicate_of == "R001"
    assert len(usages) == 2


def test_label_rules_invalid_duplicate_target_is_cleared():
    answer = {"labels": [
        {"rule_id": "R001", "label": "duplicate", "reason": "a", "duplicate_of": "R002"},
        {"rule_id": "R002", "label": "overview", "reason": "b"},
    ]}
    labels, _ = label_rules(rules(2), "view", FakeGemini([answer]))
    assert labels["R001"].duplicate_of is None
    assert "invalid" in labels["R001"].reason


def test_label_rules_gives_up_after_max_rounds():
    empty = {"labels": []}
    with pytest.raises(RuntimeError):
        label_rules(rules(1), "view", FakeGemini([empty, empty]), max_rounds=2)
