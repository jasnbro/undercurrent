"""The engine's interface, and a stub to build against until #20 replaces it."""

from datetime import date, datetime, timedelta
from typing import Protocol
from uuid import uuid4

from .contract import (
    ExtraPayday,
    FundEffect,
    GoalProjection,
    Impact,
    Plan,
    PlanSummary,
    Proposal,
)

PROPOSAL_LIFETIME = timedelta(hours=24)


class BudgetEngine(Protocol):
    def summarize(self, plan: Plan) -> PlanSummary: ...

    def simulate(
        self, current: Plan | None, base_revision: int | None, proposed: Plan, now: datetime
    ) -> Proposal:
        """Compare two whole plans. Editing one field and importing a file
        both arrive here as a proposed plan, so they can't behave differently."""
        ...


class StubEngine:
    """FIXED, FAKE NUMBERS. They ignore the plan passed in.

    The IDs match fixtures/fits.json, so screens built on that file look right.
    """

    _BEFORE = PlanSummary(
        reliable_income_cents=400_000,
        commitments_cents=250_000,
        contributions_cents=60_000,
        spending_room_cents=90_000,
        shortfall_cents=0,
        lowest_cash_cents=120_000,
        extra_paydays=[ExtraPayday(item_id="paycheck", payday=date(2027, 4, 30), cents=200_000)],
        projections=[GoalProjection(item_id="beach-trip", monthly_cents=20_000, projected_date=date(2027, 9, 1))],
        reasons=[],
    )
    _AFTER = _BEFORE.model_copy(
        update={
            "contributions_cents": 65_000,
            "spending_room_cents": 85_000,
            "projections": [
                GoalProjection(item_id="beach-trip", monthly_cents=25_000, projected_date=date(2027, 7, 1))
            ],
        }
    )

    def summarize(self, plan: Plan) -> PlanSummary:
        return self._BEFORE

    def simulate(
        self, current: Plan | None, base_revision: int | None, proposed: Plan, now: datetime
    ) -> Proposal:
        first = current is None
        return Proposal(
            proposal_id=uuid4(),
            base_revision=base_revision,
            created_at=now,
            expires_at=now + PROPOSAL_LIFETIME,
            proposed_plan=proposed,
            before=None if first else self._BEFORE,
            after=self._AFTER,
            fund_effects=[
                FundEffect(
                    item_id="beach-trip",
                    monthly_before_cents=0 if first else 20_000,
                    monthly_after_cents=25_000,
                    change_cents=25_000 if first else 5_000,
                )
            ],
            impact=None if first else Impact(spending_room_change_cents=-5_000, lowest_cash_change_cents=0),
        )
