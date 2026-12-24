import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from budget.contract import RELIABLE_PAYDAYS_PER_MONTH, Plan
from budget.contract.types import IncomeCadence
from budget.export_schemas import SCHEMA_DIR
from budget.loader import load_plan

FIXTURES = sorted((Path(__file__).parent.parent / "fixtures").glob("*.json"))


@pytest.fixture
def raw():
    return json.loads((FIXTURES[0].parent / "fits.json").read_text())


def rejects(raw, message):
    with pytest.raises(ValueError, match=message):
        load_plan(json.dumps(raw))


@pytest.mark.parametrize("path", FIXTURES, ids=lambda p: p.stem)
def test_fixture_loads_and_round_trips(path):
    plan = load_plan(path.read_text())
    assert load_plan(plan.model_dump_json()) == plan
    schema = json.loads((SCHEMA_DIR / "plan.schema.json").read_text())
    Draft202012Validator(schema).validate(json.loads(path.read_text()))


def test_all_fixtures_exist():
    assert {p.stem for p in FIXTURES} == {
        "fits", "shortfall", "bill-before-payday", "goal-misses-date", "reserve-at-cap", "rent-goes-up",
        "estimated-side-income",
        "unknown-amount",
    }


@pytest.mark.parametrize("money", [1400.5, 1400.0, "1400", True])
def test_money_must_be_whole_cents(raw, money):
    raw["commitments"][0]["amount"]["cents"] = money
    rejects(raw, r"commitments.0.amount.cents")


def test_negative_money_is_rejected(raw):
    raw["goals"][0]["target_cents"] = -1
    rejects(raw, "goals.0.save.target_cents")


def test_a_typo_is_an_error(raw):
    raw["commitments"][0]["ammount"] = raw["commitments"][0].pop("amount")
    rejects(raw, "ammount")


def test_unknown_stays_unknown():
    plan = load_plan((FIXTURES[0].parent / "unknown-amount.json").read_text())
    again = json.loads(plan.model_dump_json())
    assert again["commitments"][1]["amount"] == {"cents": None, "evidence": "unknown"}


@pytest.mark.parametrize("amount", [{"cents": 0, "evidence": "unknown"}, {"cents": None, "evidence": "confirmed"}])
def test_unknown_and_null_go_together(raw, amount):
    raw["commitments"][0]["amount"] = amount
    rejects(raw, "unknown amount")


def test_ids_are_unique_across_the_whole_plan(raw):
    raw["goals"][0]["id"] = "rent"
    rejects(raw, 'share the id "rent"')


@pytest.mark.parametrize("bad", ["Car Insurance", "car_insurance", "-car", ""])
def test_ids_are_readable_slugs(raw, bad):
    raw["commitments"][0]["id"] = bad
    rejects(raw, "commitments.0.id")


@pytest.mark.parametrize("target", ["nope", "rent"])
def test_extra_income_needs_a_real_fund(raw, target):
    raw["policies"]["extra_income"]["item_id"] = target
    rejects(raw, "isn't a goal or reserve")


@pytest.mark.parametrize("use", ["ask", "bonus", "top_goal"])
def test_extra_income_options(raw, use):
    raw["policies"]["extra_income"] = {"use": use}
    assert load_plan(json.dumps(raw)).policies.extra_income.use == use


def test_top_goal_needs_a_goal(raw):
    raw["policies"]["extra_income"] = {"use": "top_goal"}
    raw["goals"] = []
    rejects(raw, "has no goals")


def test_extra_income_defaults_to_asking(raw):
    del raw["policies"]
    assert load_plan(json.dumps(raw)).policies.extra_income.use == "ask"


def test_every_income_cadence_has_a_reliable_count():
    assert set(RELIABLE_PAYDAYS_PER_MONTH) == set(IncomeCadence)
    assert RELIABLE_PAYDAYS_PER_MONTH[IncomeCadence.biweekly] == 2


@pytest.mark.parametrize(
    ("schedule", "message"),
    [
        ({"cadence": "monthly", "days_of_month": [1, 15]}, "only for a semimonthly"),
        ({"cadence": "semimonthly", "next_date": "2027-01-15"}, "uses days_of_month"),
        ({"cadence": "semimonthly", "days_of_month": [15, 1]}, "earliest first"),
        ({"cadence": "fortnightly"}, "cadence"),
    ],
)
def test_bad_schedules(raw, schedule, message):
    raw["income"][0]["schedule"] = schedule
    rejects(raw, message)


def test_effective_dates_in_order(raw):
    raw["commitments"][0] |= {"effective_from": "2027-02-01", "effective_to": "2027-01-01"}
    rejects(raw, "before effective_from")


def test_known_balances_need_a_date(raw):
    del raw["goals"][0]["balance"]["observed_on"]
    rejects(raw, "needs observed_on")


@pytest.mark.parametrize(
    "where",
    [
        lambda p: p["cash"]["balance"],
        lambda p: p["goals"][1]["owed"],
        lambda p: p["goals"][0]["balance"],
        lambda p: p["reserves"][0]["balance"],
    ],
    ids=["cash", "payoff", "goal", "reserve"],
)
def test_a_balance_cannot_be_from_the_future(raw, where):
    where(raw)["observed_on"] = "2027-01-02"
    rejects(raw, "observed after as_of")


def test_an_unknown_balance_is_allowed(raw):
    raw["cash"]["balance"] = {"cents": None, "evidence": "unknown"}
    assert load_plan(json.dumps(raw)).cash.balance.cents is None


@pytest.mark.parametrize("section", ["income", "commitments"])
@pytest.mark.parametrize(
    ("days", "item", "message"),
    [
        (["2027-03-01", "2027-02-01"], {}, "earliest first"),
        (["2027-03-01", "2027-03-01"], {}, "different dates"),
        (["2027-03-01"], {"effective_from": "2027-03-01"}, "after effective_from"),
        (["2027-03-01"], {"effective_to": "2027-02-01"}, "after effective_to"),
    ],
)
def test_bad_amount_changes(raw, section, days, item, message):
    changes = [{"starts_on": d, "amount": {"cents": 1, "evidence": "confirmed"}} for d in days]
    raw[section][0] |= item | {"amount_changes": changes}
    rejects(raw, message)


@pytest.mark.parametrize("flags", [(False, False), (True, True)], ids=["none", "two"])
def test_exactly_one_primary_income(raw, flags):
    raw["income"] = [raw["income"][0] | {"id": f"pay-{i}", "primary": flag} for i, flag in enumerate(flags)]
    rejects(raw, "exactly one income")


def test_a_plan_can_have_no_income(raw):
    raw["income"] = []
    assert load_plan(json.dumps(raw)).income == []


@pytest.mark.parametrize("wrong", [{"kind": "pay_off"}, {"kind": "wish"}, {"owed": None}])
def test_goal_kinds_do_not_mix(raw, wrong):
    raw["goals"][0] |= wrong
    rejects(raw, "goals.0")


def test_other_schema_versions_are_rejected(raw):
    raw["schema_version"] = 2
    rejects(raw, "schema_version")


def test_a_repeated_key_is_an_error(raw):
    text = json.dumps(raw)
    with pytest.raises(ValueError, match='"commitments" appears twice'):
        load_plan(text[:-1] + ', "commitments": []}')


def test_income_and_commitments_cannot_be_left_out(raw):
    del raw["commitments"]
    rejects(raw, "commitments")
    assert Plan.model_fields["income"].is_required()
