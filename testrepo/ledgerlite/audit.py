"""Audit log of every change made to a Ledger."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class AuditEntry:
    action: str
    details: dict = field(default_factory=dict)


class AuditLog:
    def __init__(self) -> None:
        self._entries: list[AuditEntry] = []

    def record(self, action: str, **details) -> None:
        self._entries.append(AuditEntry(action, dict(details)))

    @property
    def entries(self) -> list[AuditEntry]:
        return list(self._entries)

    def last(self) -> AuditEntry | None:
        return self._entries[-1] if self._entries else None

    def __len__(self) -> int:
        return len(self._entries)
