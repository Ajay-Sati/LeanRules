"""Turn token counts (read from the API's usage metadata) into a dollar cost."""
from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass
class Usage:
    """Token counts for one or more model calls. All values come from usage_metadata."""

    calls: int = 0
    input_tokens: int = 0      # prompt_token_count (includes cached tokens)
    cached_tokens: int = 0     # cached_content_token_count (subset of input_tokens)
    output_tokens: int = 0     # candidates_token_count (visible answer + function calls)
    thinking_tokens: int = 0   # thoughts_token_count
    total_tokens: int = 0      # total_token_count as reported by the API

    def add(self, other: "Usage") -> "Usage":
        for k in asdict(self):
            setattr(self, k, getattr(self, k) + getattr(other, k))
        return self

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_metadata(cls, um) -> "Usage":
        """Build from a google-genai GenerateContentResponseUsageMetadata object."""
        if um is None:
            return cls(calls=1)
        g = lambda name: int(getattr(um, name, None) or 0)  # noqa: E731
        return cls(
            calls=1,
            input_tokens=g("prompt_token_count") + g("tool_use_prompt_token_count"),
            cached_tokens=g("cached_content_token_count"),
            output_tokens=g("candidates_token_count"),
            thinking_tokens=g("thoughts_token_count"),
            total_tokens=g("total_token_count"),
        )


def prices_for(pricing: dict, model: str | None) -> dict:
    """Accept either one flat price dict or {"models": {name: prices}} and return the prices for `model`."""
    if "models" not in pricing:
        return pricing
    if model not in pricing["models"]:
        raise KeyError(f"no price in config.yaml for model {model!r}")
    return pricing["models"][model]


def cost_usd(u: Usage, pricing: dict) -> float:
    """Paid-tier cost. Cached input tokens are billed at the cache price, the rest at input price.
    Thinking tokens are billed as output tokens (per Google's pricing page)."""
    fresh_input = max(u.input_tokens - u.cached_tokens, 0)
    return (
        fresh_input * pricing["input_per_million"]
        + u.cached_tokens * pricing["cached_input_per_million"]
        + (u.output_tokens + u.thinking_tokens) * pricing["output_per_million"]
    ) / 1_000_000
