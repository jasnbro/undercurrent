"""Building blocks: money, evidence, IDs and schedules."""

from datetime import date
from enum import StrEnum
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

SCHEMA_VERSION = 1

# Whole cents. strict=True rejects 12.5, 12.0, "12" and true. The cap only
# catches typos (it's $1 billion).
_MAX_CENTS = 100_000_000_000
Cents = Annotated[int, Field(strict=True, ge=0, le=_MAX_CENTS)]
PositiveCents = Annotated[int, Field(strict=True, gt=0, le=_MAX_CENTS)]
SignedCents = Annotated[int, Field(strict=True, ge=-_MAX_CENTS, le=_MAX_CENTS)]

# Permanent and readable: "car-insurance". Renaming an item changes its
# `name`, never its ID.
ItemId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=64)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
DayOfMonth = Annotated[int, Field(strict=True, ge=1, le=31)]
Priority = Annotated[int, Field(strict=True, ge=1, le=999, description="1 is funded first.")]


class Model(BaseModel):
    """Unknown fields are errors, so a typo can't quietly drop a bill."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class Evidence(StrEnum):
    confirmed = "confirmed"
    estimated = "estimated"
    unknown = "unknown"


class Amount(Model):
    """Money plus how sure we are of it. Unknown is null, never zero."""

    cents: Cents | None
    evidence: Evidence

    @model_validator(mode="after")
    def _unknown_means_null(self) -> Self:
        if (self.evidence is Evidence.unknown) != (self.cents is None):
            raise ValueError('an unknown amount needs "cents": null, and a known one needs a number')
        return self


class DatedAmount(Model):
    """A new amount from a given day on, e.g. rent going up in March."""

    starts_on: date
    amount: Amount


class Balance(Amount):
    """A balance someone actually saw, and when. Never a projection."""

    observed_on: date | None = Field(default=None, description="Required unless the balance is unknown.")
    source: Note | None = Field(default=None, description='Where it came from, e.g. "bank app".')

    @model_validator(mode="after")
    def _known_balances_are_dated(self) -> Self:
        if (self.cents is None) != (self.observed_on is None):
            raise ValueError("a known balance needs observed_on, and an unknown one can't have it")
        return self


class Purpose(StrEnum):
    required = "required"
    adjustment = "adjustment"
    future = "future"
    lifestyle = "lifestyle"


class IncomeCadence(StrEnum):
    weekly = "weekly"
    biweekly = "biweekly"
    semimonthly = "semimonthly"
    monthly = "monthly"
    quarterly = "quarterly"
    annual = "annual"
    one_time = "one_time"
    irregular = "irregular"


class ExpenseCadence(StrEnum):
    weekly = "weekly"
    biweekly = "biweekly"
    semimonthly = "semimonthly"
    monthly = "monthly"
    quarterly = "quarterly"
    semiannual = "semiannual"
    annual = "annual"


# How many paydays every calendar month is sure to have. Only these count
# toward monthly income; any payday beyond them is extra income.
RELIABLE_PAYDAYS_PER_MONTH: dict[IncomeCadence, int] = {
    IncomeCadence.weekly: 4,
    IncomeCadence.biweekly: 2,
    IncomeCadence.semimonthly: 2,
    IncomeCadence.monthly: 1,
    IncomeCadence.quarterly: 0,
    IncomeCadence.annual: 0,
    IncomeCadence.one_time: 0,
    IncomeCadence.irregular: 0,
}


class _Schedule(Model):
    next_date: date | None = Field(
        default=None,
        description="Next payday or due date; later ones repeat from it. Null means unknown.",
    )
    days_of_month: tuple[DayOfMonth, DayOfMonth] | None = Field(
        default=None,
        description="Semimonthly only: the two days, earliest first. 31 means the last day of the month.",
    )

    @model_validator(mode="after")
    def _days_only_when_semimonthly(self) -> Self:
        semimonthly = self.cadence == "semimonthly"
        if not semimonthly and self.days_of_month is not None:
            raise ValueError("days_of_month is only for a semimonthly schedule")
        if semimonthly and self.next_date is not None:
            raise ValueError("a semimonthly schedule uses days_of_month, not next_date")
        if self.days_of_month and self.days_of_month[0] >= self.days_of_month[1]:
            raise ValueError("days_of_month needs two different days, earliest first")
        return self


class IncomeSchedule(_Schedule):
    cadence: IncomeCadence


class ExpenseSchedule(_Schedule):
    cadence: ExpenseCadence
