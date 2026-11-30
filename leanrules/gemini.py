"""Thin wrapper around the google-genai client.

Every call goes through `GeminiClient.generate`, which:
  1. asks the BudgetGuard whether another call is allowed,
  2. retries rate-limit (429) and temporary server errors (500/503/504) with exponential backoff,
  3. reads token counts from response.usage_metadata and writes them to the ledger.
"""
from __future__ import annotations

import random
import time

from google import genai
from google.genai import errors, types

from .budget import BudgetGuard
from .config import ROOT, get_api_key, load_config
from .pricing import Usage

RETRYABLE = {429, 500, 502, 503, 504}
# Errors that no amount of retrying will fix (bad key, no credits, no permission): stop the whole run.
FATAL = {401, 402, 403}


def is_fatal(exc: BaseException) -> bool:
    return isinstance(exc, errors.APIError) and getattr(exc, "code", None) in FATAL


def backoff_delay(attempt: int, base: float, cap: float) -> float:
    """Exponential backoff with jitter: base * 2**attempt, capped, plus up to 1s of jitter."""
    return min(cap, base * (2 ** attempt)) + random.random()


class GeminiClient:
    def __init__(self, cfg: dict | None = None, guard: BudgetGuard | None = None, client=None):
        self.cfg = cfg or load_config()
        self.model = self.cfg["model"]["name"]
        self.client = client or genai.Client(api_key=get_api_key())
        b = self.cfg["budget"]
        self.guard = guard or BudgetGuard(
            ROOT / self.cfg["eval"]["ledger_file"], b["max_calls"], b["max_total_tokens"],
            self.cfg["pricing"], b.get("max_cost_usd"))
        self.retry = self.cfg["retry"]

    def generate(self, contents, config: types.GenerateContentConfig, purpose: str):
        """Return (response, Usage). Raises BudgetExceeded when a cap is hit."""
        attempt = 0
        while True:
            self.guard.check()
            try:
                resp = self.client.models.generate_content(
                    model=self.model, contents=contents, config=config)
            except errors.APIError as e:
                code = getattr(e, "code", None)
                if code in RETRYABLE and attempt < self.retry["max_retries"]:
                    delay = backoff_delay(attempt, self.retry["base_delay_seconds"],
                                          self.retry["max_delay_seconds"])
                    print(f"    [gemini] HTTP {code}, retry {attempt + 1} in {delay:.1f}s")
                    time.sleep(delay)
                    attempt += 1
                    continue
                raise
            usage = Usage.from_metadata(resp.usage_metadata)
            self.guard.record(usage, purpose, self.model)
            return resp, usage
