from __future__ import annotations

import importlib.util
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "build_contract_sections.py"
SPEC = importlib.util.spec_from_file_location("build_contract_sections", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_enum_values_are_preserved_once_and_long_identifiers_can_break() -> None:
    values = ["verified_success", "tool_call_budget_exceeded", "effect_cancelled_verified"]
    schema = {"type": "string", "enum": values}

    assert MODULE.type_name(schema) == "string enum"
    constraints = MODULE.constraint(schema)
    assert constraints == "one of " + ", ".join(values)

    typeset_constraints = MODULE.tex(constraints).replace(r"\_", r"\_\allowbreak{}")
    assert r"tool\_\allowbreak{}call\_\allowbreak{}budget\_\allowbreak{}exceeded" in typeset_constraints
