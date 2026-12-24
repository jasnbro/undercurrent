"""Read a plan from JSON text."""

import json

from .contract import Plan


def _no_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    out: dict[str, object] = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f'"{key}" appears twice in the same object')
        out[key] = value
    return out


def load_plan(text: str) -> Plan:
    """Validate a plan file. Raises ValueError (pydantic's ValidationError is one).

    JSON parsers keep the last of two equal keys and drop the first, so a
    file with two "commitments" lists would lose bills. Refuse it instead.
    """
    json.loads(text, object_pairs_hook=_no_duplicate_keys)
    return Plan.model_validate_json(text)
