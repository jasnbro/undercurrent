"""Write the committed JSON Schemas: uv run python -m budget.export_schemas"""

import json
from pathlib import Path

from pydantic import TypeAdapter

from .contract import (
    SCHEMA_VERSION,
    ActualEntry,
    ApprovalRequest,
    ApprovalResult,
    Plan,
    PlanSummary,
    Proposal,
    RecordedEntry,
    Revision,
)

SCHEMA_DIR = Path(__file__).resolve().parent.parent / "schemas" / f"v{SCHEMA_VERSION}"

# mode: what a client sends ("validation") or receives ("serialization").
_EXPORTS = {
    "plan": (Plan, "validation"),
    "actual-entry": (ActualEntry, "validation"),
    "approval-request": (ApprovalRequest, "validation"),
    "approval-result": (ApprovalResult, "serialization"),
    "plan-summary": (PlanSummary, "serialization"),
    "proposal": (Proposal, "serialization"),
    "recorded-entry": (RecordedEntry, "serialization"),
    "revision": (Revision, "serialization"),
}


def render() -> dict[str, str]:
    return {
        f"{name}.schema.json": json.dumps(
            {"$schema": "https://json-schema.org/draft/2020-12/schema"} | TypeAdapter(kind).json_schema(mode=mode),
            indent=2,
        )
        + "\n"
        for name, (kind, mode) in _EXPORTS.items()
    }


if __name__ == "__main__":
    SCHEMA_DIR.mkdir(parents=True, exist_ok=True)
    for name, text in render().items():
        (SCHEMA_DIR / name).write_text(text)
        print(f"wrote {SCHEMA_DIR.name}/{name}")
