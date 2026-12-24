"""What the engine returns, and the approval step in front of every plan change."""

from datetime import date
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from .plan import Plan
from .reasons import Reason
from .types import Cents, ItemId, Model, PositiveCents, SignedCents

RevisionNumber = Annotated[int, Field(strict=True, ge=1)]


class ExtraPayday(Model):
    """Money beyond reliable monthly income. Never part of spending room."""

    item_id: ItemId
    payday: date
    cents: PositiveCents


class GoalProjection(Model):
    """Where a goal or payoff is heading."""

    item_id: ItemId
    monthly_cents: Cents
    projected_date: date | None = Field(description="Null when it never finishes at this rate.")


class PlanSummary(Model):
    """What the money can do in a normal month, at the amounts in effect on the plan's as_of.

    Null means an unknown amount makes the number unsupportable. `reasons`
    says which one.
    """

    reliable_income_cents: Cents | None
    commitments_cents: Cents | None
    contributions_cents: Cents | None = Field(description="Payoffs, goals, reserves and investing.")
    spending_room_cents: Cents | None
    shortfall_cents: Cents | None
    lowest_cash_cents: SignedCents | None = Field(description="Lowest projected cash, earmarked money excluded.")
    extra_paydays: list[ExtraPayday]
    projections: list[GoalProjection]
    reasons: list[Reason]

    @model_validator(mode="after")
    def _no_room_during_a_shortfall(self) -> Self:
        if self.spending_room_cents and self.shortfall_cents:
            raise ValueError("a plan with a shortfall has no spending room")
        return self


class FundEffect(Model):
    """How one payoff, goal or reserve changes."""

    item_id: ItemId
    monthly_before_cents: Cents = Field(description="0 if the item is new.")
    monthly_after_cents: Cents = Field(description="0 if the item was removed.")
    change_cents: SignedCents

    @model_validator(mode="after")
    def _adds_up(self) -> Self:
        if self.change_cents != self.monthly_after_cents - self.monthly_before_cents:
            raise ValueError("change_cents doesn't match before and after")
        return self


class Impact(Model):
    """After minus before. Null when either side is unknown."""

    spending_room_change_cents: SignedCents | None
    lowest_cash_change_cents: SignedCents | None


def _change(before: int | None, after: int | None) -> int | None:
    return None if before is None or after is None else after - before


class Proposal(Model):
    """A previewed change. Approving it saves exactly `proposed_plan`."""

    proposal_id: UUID
    base_revision: RevisionNumber | None = Field(description="Null for a first plan.")
    created_at: AwareDatetime
    expires_at: AwareDatetime
    proposed_plan: Plan
    before: PlanSummary | None = Field(description="Null for a first plan.")
    after: PlanSummary
    fund_effects: list[FundEffect]
    impact: Impact | None = Field(description="Null for a first plan.")

    @model_validator(mode="after")
    def _is_consistent(self) -> Self:
        if self.expires_at <= self.created_at:
            raise ValueError("expires_at must be after created_at")
        if len({self.base_revision is None, self.before is None, self.impact is None}) > 1:
            raise ValueError("base_revision, before and impact are all set, or all null for a first plan")
        if self.before and self.impact:
            expected = Impact(
                spending_room_change_cents=_change(self.before.spending_room_cents, self.after.spending_room_cents),
                lowest_cash_change_cents=_change(self.before.lowest_cash_cents, self.after.lowest_cash_cents),
            )
            if self.impact != expected:
                raise ValueError("impact doesn't match before and after")
        return self


class ApprovalRequest(Model):
    """The approver comes from the signed-in session, never from this body."""

    proposal_id: UUID
    base_revision: RevisionNumber | None


class Approval(Model):
    status: Literal["approved"]
    proposal_id: UUID
    revision: RevisionNumber


class Rejection(Model):
    """Nothing was changed."""

    status: Literal["rejected"]
    proposal_id: UUID
    why: Literal["not_found", "expired", "stale", "already_decided"] = Field(
        description="not_found also covers someone else's proposal, so it doesn't reveal that one exists."
    )


ApprovalResult = Annotated[Approval | Rejection, Field(discriminator="status")]
