"""The contract every part of Tally shares. Why it looks like this:
docs/contract.md."""

from .actuals import ActualEntry, BalanceCorrection, RecordedEntry, Reversal, Spend, Withdrawal
from .plan import (
    Cash,
    Commitment,
    ExtraIncomePolicy,
    Goal,
    Income,
    Investing,
    PayoffGoal,
    Plan,
    Policies,
    Reserve,
    SavingsGoal,
)
from .proposal import (
    Approval,
    ApprovalRequest,
    ApprovalResult,
    ExtraPayday,
    FundEffect,
    GoalProjection,
    Impact,
    PlanSummary,
    Proposal,
    Rejection,
)
from .reasons import Reason
from .revision import Revision
from .types import (
    RELIABLE_PAYDAYS_PER_MONTH,
    SCHEMA_VERSION,
    Amount,
    Balance,
    DatedAmount,
    ExpenseSchedule,
    IncomeSchedule,
)

__all__ = [
    "RELIABLE_PAYDAYS_PER_MONTH",
    "SCHEMA_VERSION",
    "ActualEntry",
    "Amount",
    "Approval",
    "ApprovalRequest",
    "ApprovalResult",
    "Balance",
    "BalanceCorrection",
    "Cash",
    "Commitment",
    "DatedAmount",
    "ExpenseSchedule",
    "ExtraIncomePolicy",
    "ExtraPayday",
    "FundEffect",
    "Goal",
    "GoalProjection",
    "Impact",
    "Income",
    "IncomeSchedule",
    "Investing",
    "PayoffGoal",
    "Plan",
    "PlanSummary",
    "Policies",
    "Proposal",
    "Reason",
    "RecordedEntry",
    "Rejection",
    "Reserve",
    "Reversal",
    "Revision",
    "SavingsGoal",
    "Spend",
    "Withdrawal",
]
