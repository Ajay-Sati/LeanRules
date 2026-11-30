"""Global budget guard.

Every model call is appended to a ledger file (JSONL) the moment it returns. On start-up the
guard re-reads the ledger, so the caps apply to the WHOLE project, across crashes and resumes.
Before each call, `check()` raises BudgetExceeded if the next call would break a cap.
Each call is priced with the prices of the model that made it (see config.yaml `pricing.models`).
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from .pricing import Usage, cost_usd, prices_for


class BudgetExceeded(RuntimeError):
    pass


class BudgetGuard:
    def __init__(self, ledger_path: Path | str, max_calls: int, max_total_tokens: int,
                 pricing: dict, max_cost_usd: float | None = None):
        self.ledger_path = Path(ledger_path)
        self.max_calls = max_calls
        self.max_total_tokens = max_total_tokens
        self.max_cost_usd = max_cost_usd
        self.pricing = pricing
        self.used = Usage()
        self.cost = 0.0
        self._lock = threading.Lock()
        self._load()

    def _load(self) -> None:
        if not self.ledger_path.exists():
            return
        with open(self.ledger_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                u = Usage(**rec["usage"])
                self.used.add(u)
                self.cost += cost_usd(u, prices_for(self.pricing, rec.get("model")))

    def check(self) -> None:
        """Raise BudgetExceeded if one more call is not allowed."""
        with self._lock:
            if self.used.calls >= self.max_calls:
                raise BudgetExceeded(f"call cap reached ({self.used.calls}/{self.max_calls})")
            if self.used.total_tokens >= self.max_total_tokens:
                raise BudgetExceeded(
                    f"token cap reached ({self.used.total_tokens}/{self.max_total_tokens})")
            if self.max_cost_usd is not None and self.cost >= self.max_cost_usd:
                raise BudgetExceeded(f"cost cap reached (${self.cost:.4f}/${self.max_cost_usd})")

    def record(self, usage: Usage, purpose: str, model: str) -> None:
        with self._lock:
            self.used.add(usage)
            self.cost += cost_usd(usage, prices_for(self.pricing, model))
            self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.ledger_path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"ts": time.time(), "model": model, "purpose": purpose,
                                    "usage": usage.to_dict()}) + "\n")

    def summary(self) -> dict:
        d = self.used.to_dict()
        d["cost_usd"] = round(self.cost, 6)
        return d
