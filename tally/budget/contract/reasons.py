"""Why the engine said what it said: a closed set of codes with their numbers.

Clients turn these into sentences. They may only use the numbers given here.
"""

from datetime import date
from typing import Annotated, Literal

from pydantic import Field

from .types import Cents, ItemId, Model, PositiveCents


class IncomeShortfall(Model):
    """Reliable monthly income doesn't cover the monthly commitments."""

    code: Literal["INCOME_SHORTFALL"]
    reliable_income_cents: Cents
    needed_cents: PositiveCents
    gap_cents: PositiveCents


class TimingGap(Model):
    """Cash runs out when this bill is due, even if the month adds up. gap_cents is how far below zero."""

    code: Literal["TIMING_GAP"]
    item_id: ItemId
    due_date: date
    gap_cents: PositiveCents


class CushionShort(Model):
    """Bills get paid, but cash dips into the cushion. gap_cents is how far."""

    code: Literal["CUSHION_SHORT"]
    on_date: date
    cushion_cents: PositiveCents
    gap_cents: PositiveCents


class DeadlineMissed(Model):
    """Funded, but too slowly for its date."""

    code: Literal["DEADLINE_MISSED"]
    item_id: ItemId
    target_date: date
    projected_date: date | None = Field(description="Null when it never gets there at this rate.")
    needed_monthly_cents: PositiveCents
    funded_monthly_cents: Cents


class StretchGoal(Model):
    """Nothing is left to fund it."""

    code: Literal["STRETCH_GOAL"]
    item_id: ItemId
    needed_monthly_cents: PositiveCents


class PriorityDisplaced(Model):
    """A higher priority took the money this one needed."""

    code: Literal["PRIORITY_DISPLACED"]
    item_id: ItemId
    displaced_by: ItemId
    gap_monthly_cents: PositiveCents


class TargetReached(Model):
    """A savings goal hit its target or a debt reached zero. Funding stops."""

    code: Literal["TARGET_REACHED"]
    item_id: ItemId


class CapReached(Model):
    """A reserve is full. Funding pauses until it's spent from."""

    code: Literal["CAP_REACHED"]
    item_id: ItemId
    cap_cents: PositiveCents


class ExtraIncomeUnassigned(Model):
    """A payday beyond the reliable ones needs a job."""

    code: Literal["EXTRA_INCOME_UNASSIGNED"]
    item_id: ItemId
    payday: date
    cents: PositiveCents


class AmountUnknown(Model):
    code: Literal["AMOUNT_UNKNOWN"]
    item_id: ItemId


class DateUnknown(Model):
    code: Literal["DATE_UNKNOWN"]
    item_id: ItemId


class CashUnknown(Model):
    code: Literal["CASH_UNKNOWN"]


Reason = Annotated[
    IncomeShortfall
    | TimingGap
    | CushionShort
    | DeadlineMissed
    | StretchGoal
    | PriorityDisplaced
    | TargetReached
    | CapReached
    | ExtraIncomeUnassigned
    | AmountUnknown
    | DateUnknown
    | CashUnknown,
    Field(discriminator="code"),
]
