"""Data model."""
from dataclasses import dataclass, field
from datetime import date


@dataclass
class Expense:
    id: int
    date: date
    amount: int  # integer cents
    category: str
    description: str = ""
    tags: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "date": self.date.isoformat(),
            "amount": self.amount,
            "category": self.category,
            "description": self.description,
            "tags": list(self.tags),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Expense":
        return cls(
            id=int(data["id"]),
            date=date.fromisoformat(data["date"]),
            amount=int(data["amount"]),
            category=data["category"],
            description=data.get("description", ""),
            tags=tuple(data.get("tags", ())),
        )
