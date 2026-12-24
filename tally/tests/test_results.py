import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import TypeAdapter, ValidationError

from budget.contract import ActualEntry, ApprovalResult, Proposal, Reason, Revision
from budget.engine import StubEngine
from budget.export_schemas import SCHEMA_DIR, render
from budget.loader import load_plan

NOW = datetime(2027, 1, 1, 12, tzinfo=UTC)
PLAN = load_plan((Path(__file__).parent.parent / "fixtures" / "fits.json").read_text())
UUID = "7b0c1f0e-2f7a-4c55-9d0b-0f6c1c1f5a11"


def test_committed_schemas_match_the_models():
    committed = {p.name: p.read_text() for p in SCHEMA_DIR.iterdir()}
    assert committed == render(), "run: uv run python -m budget.export_schemas"


@pytest.mark.parametrize(("current", "base"), [(PLAN, 3), (None, None)], ids=["edit", "first plan"])
def test_stub_proposal_round_trips(current, base):
    proposal = StubEngine().simulate(current, base, PLAN, NOW)
    assert proposal.proposed_plan == PLAN
    assert Proposal.model_validate_json(proposal.model_dump_json()) == proposal


def test_stub_uses_ids_from_the_sample_plan():
    items = [*PLAN.income, *PLAN.payoffs, *PLAN.goals, *PLAN.reserves]
    summary = StubEngine().summarize(PLAN)
    used = {x.item_id for x in [*summary.extra_paydays, *summary.projections]}
    assert used <= {item.id for item in items}


def edited(change):
    raw = json.loads(StubEngine().simulate(PLAN, 3, PLAN, NOW).model_dump_json())
    change(raw)
    return json.dumps(raw)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda p: p["after"].update(shortfall_cents=1), "no spending room"),
        (lambda p: p["impact"].update(spending_room_change_cents=1), "impact doesn't match"),
        (lambda p: p["fund_effects"][0].update(change_cents=1), "doesn't match before and after"),
        (lambda p: p.update(expires_at=p["created_at"]), "after created_at"),
        (lambda p: p.update(base_revision=None), "all null for a first plan"),
        (lambda p: p.update(created_at="2027-01-01T12:00:00"), "timezone"),
    ],
)
def test_inconsistent_proposals_are_rejected(change, message):
    with pytest.raises(ValidationError, match=message):
        Proposal.model_validate_json(edited(change))


def test_reason_codes_are_closed():
    adapter = TypeAdapter(Reason)
    assert adapter.validate_python({"code": "TARGET_REACHED", "item_id": "beach-trip"}).item_id == "beach-trip"
    with pytest.raises(ValidationError, match="NOT_A_CODE"):
        adapter.validate_python({"code": "NOT_A_CODE", "item_id": "beach-trip"})


ENTRY = {"idempotency_key": "phone-0001", "effective_date": "2027-01-09", "source": "manual"}


@pytest.mark.parametrize(
    "extra",
    [
        {"kind": "spend", "cents": 4_250},
        {"kind": "withdrawal", "cents": 10_000, "item_id": "car-repairs"},
        {"kind": "balance_correction", "balance_cents": 0, "item_id": None},
        {"kind": "reversal", "reverses": UUID},
    ],
    ids=lambda e: e["kind"],
)
def test_actual_entries_round_trip(extra):
    adapter = TypeAdapter(ActualEntry)
    entry = adapter.validate_json(json.dumps(ENTRY | extra))
    assert adapter.validate_json(adapter.dump_json(entry)) == entry


@pytest.mark.parametrize(
    "extra",
    [{"kind": "spend", "cents": 0}, {"kind": "spend", "cents": -5}, {"kind": "withdrawal", "cents": 5}, {"kind": "edit"}],
)
def test_bad_actual_entries(extra):
    with pytest.raises(ValidationError):
        TypeAdapter(ActualEntry).validate_json(json.dumps(ENTRY | extra))


def test_rejection_reasons_are_closed():
    adapter = TypeAdapter(ApprovalResult)
    assert adapter.validate_python({"status": "rejected", "proposal_id": UUID, "why": "stale"}).why == "stale"
    with pytest.raises(ValidationError):
        adapter.validate_python({"status": "rejected", "proposal_id": UUID, "why": "because"})


def test_a_restore_points_backward():
    revision = dict(
        revision_id=UUID, budget_id=UUID, owner_id="u1", number=4, approved_at=NOW, approved_by="u1", plan=PLAN
    )
    assert Revision(**revision, restored_from=1).restored_from == 1
    with pytest.raises(ValidationError, match="earlier revision"):
        Revision(**revision, restored_from=4)
