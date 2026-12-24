"""What really happened. Recording it needs no approval and never changes the plan."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, StringConstraints

from .types import Cents, ItemId, Model, Note, PositiveCents


class _Entry(Model):
    idempotency_key: Annotated[str, StringConstraints(min_length=8, max_length=100)] = Field(
        description="Sending the same key twice records the entry once."
    )
    effective_date: date
    source: Literal["manual", "bank"]
    note: Note | None = None


class Spend(_Entry):
    kind: Literal["spend"]
    cents: PositiveCents
    item_id: ItemId | None = Field(default=None, description="The plan item it belongs to, if any.")


class Withdrawal(_Entry):
    """Money taken out of a goal or reserve."""

    kind: Literal["withdrawal"]
    cents: PositiveCents
    item_id: ItemId


class BalanceCorrection(_Entry):
    """The real balance, when it doesn't match ours."""

    kind: Literal["balance_correction"]
    balance_cents: Cents
    item_id: ItemId | None = Field(description="Null corrects cash.balance.")


class Reversal(_Entry):
    """Undoes one whole entry. Both stay on record."""

    kind: Literal["reversal"]
    reverses: UUID


ActualEntry = Annotated[Spend | Withdrawal | BalanceCorrection | Reversal, Field(discriminator="kind")]


class RecordedEntry(Model):
    entry_id: UUID
    recorded_at: AwareDatetime
    entry: ActualEntry
