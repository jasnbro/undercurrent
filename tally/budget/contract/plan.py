"""The plan: what a JSON import contains and what each approved revision stores."""

from datetime import date
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from .types import (
    Amount,
    Balance,
    Cents,
    DatedAmount,
    ExpenseSchedule,
    IncomeSchedule,
    ItemId,
    Model,
    Name,
    Note,
    PositiveCents,
    Priority,
    Purpose,
)


class _Item(Model):
    id: ItemId
    name: Name
    source: Note | None = Field(default=None, description='Where the numbers came from, e.g. "lease".')
    effective_from: date | None = None
    effective_to: date | None = Field(default=None, description="Last day this applies.")

    @model_validator(mode="after")
    def _dates_in_order(self) -> Self:
        if self.effective_from and self.effective_to and self.effective_to < self.effective_from:
            raise ValueError("effective_to is before effective_from")
        return self


class _Recurring(_Item):
    """Money that repeats, and may change to a new amount on a known day."""

    amount: Amount = Field(description="Per payday or per bill, not per month. Applies until the first change.")
    amount_changes: list[DatedAmount] = Field(default=[], description="Earliest first. The ID stays the same.")

    @model_validator(mode="after")
    def _changes_in_order(self) -> Self:
        days = [change.starts_on for change in self.amount_changes]
        if days != sorted(set(days)):
            raise ValueError("amount_changes needs different dates, earliest first")
        if days and self.effective_from and days[0] <= self.effective_from:
            raise ValueError("the first amount change must come after effective_from")
        if days and self.effective_to and days[-1] > self.effective_to:
            raise ValueError("an amount change starts after effective_to")
        return self


class Income(_Recurring):
    """Take-home pay."""

    schedule: IncomeSchedule


class _Allocation(_Item):
    purpose: Purpose
    category: Name | None = Field(default=None, description="Your own label.")
    giving: bool = Field(default=False, description="Counts as giving in Financial Pulse.")
    paused: bool = False


class Commitment(_Allocation, _Recurring):
    """Permanent funding: a recurring cost with no end target."""

    schedule: ExpenseSchedule


class _Funded(_Allocation):
    priority: Priority
    monthly_contribution: Cents | None = Field(
        default=None, description="What you chose to put in. Null lets the engine work it out."
    )


class Goal(_Funded):
    """Target-based funding: save up to a target, then stop."""

    target_cents: PositiveCents
    balance: Balance
    in_cash_balance: bool = Field(
        default=True,
        description="True if this money sits in the accounts counted in cash.balance, so it isn't counted twice.",
    )
    target_date: date | None = None


class Payoff(_Funded):
    """Target-based funding: pay a debt down to zero.

    The required minimum payment is a Commitment. This is only the extra.
    """

    owed: Balance
    target_date: date | None = None


class Reserve(_Funded):
    """Conditional funding: refill up to a cap, pause, resume after spending."""

    cap_cents: PositiveCents
    balance: Balance
    in_cash_balance: bool = Field(
        default=True,
        description="True if this money sits in the accounts counted in cash.balance, so it isn't counted twice.",
    )


class Cash(Model):
    balance: Balance = Field(description="Everything in the accounts that pay the bills, earmarked money included.")
    protected_cushion_cents: Cents = Field(description="Never planned for spending.")


class InvestFixed(Model):
    mode: Literal["fixed"]
    monthly_cents: PositiveCents


class InvestRemaining(Model):
    """Invest what's left after needs, the cushion, reserves and goals."""

    mode: Literal["remaining"]


class InvestNone(Model):
    mode: Literal["none"]


Investing = Annotated[InvestFixed | InvestRemaining | InvestNone, Field(discriminator="mode")]


class ExtraAsk(Model):
    """Hold it as an exception until the user decides."""

    use: Literal["ask"]


class ExtraBonus(Model):
    """Free to spend in the month it arrives."""

    use: Literal["bonus"]


class ExtraToFund(Model):
    """Put it toward one payoff, goal or reserve."""

    use: Literal["fund"]
    item_id: ItemId


ExtraIncomePolicy = Annotated[ExtraAsk | ExtraBonus | ExtraToFund, Field(discriminator="use")]


class Policies(Model):
    """Choices the user made once, so the engine doesn't have to ask again."""

    funding_order: Literal["reserves_first", "goals_first"] = Field(
        default="reserves_first", description="Payoffs count as goals here."
    )
    investing: Investing = InvestNone(mode="none")
    when_goal_finishes: Literal["ask", "next_goal", "spending_room"] = "ask"
    extra_income: ExtraIncomePolicy = ExtraAsk(use="ask")


class Plan(Model):
    schema_version: Literal[1]
    name: Name
    currency: Literal["USD"] = "USD"
    as_of: date = Field(description="The day calculations start from, never today. Each balance has its own observed_on.")
    cash: Cash
    income: list[Income]
    commitments: list[Commitment]
    payoffs: list[Payoff] = []
    goals: list[Goal] = []
    reserves: list[Reserve] = []
    policies: Policies = Policies()

    @model_validator(mode="after")
    def _ids_are_unique(self) -> Self:
        seen: set[str] = set()
        for item in [*self.income, *self.commitments, *self.payoffs, *self.goals, *self.reserves]:
            if item.id in seen:
                raise ValueError(f'two items share the id "{item.id}"')
            seen.add(item.id)
        return self

    @model_validator(mode="after")
    def _balances_were_already_seen(self) -> Self:
        balances = [self.cash.balance, *(p.owed for p in self.payoffs)]
        balances += [item.balance for item in [*self.goals, *self.reserves]]
        if any(b.observed_on and b.observed_on > self.as_of for b in balances):
            raise ValueError("a balance was observed after as_of")
        return self

    @model_validator(mode="after")
    def _extra_income_goes_somewhere_real(self) -> Self:
        extra = self.policies.extra_income
        if isinstance(extra, ExtraToFund):
            funds = {item.id for item in [*self.payoffs, *self.goals, *self.reserves]}
            if extra.item_id not in funds:
                raise ValueError(f'extra_income points at "{extra.item_id}", which isn\'t a payoff, goal or reserve')
        return self
