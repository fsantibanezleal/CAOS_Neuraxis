from __future__ import annotations

import json

from scripts.check_preregistration import CONFIG, PROTOCOL, validate


def test_preregistration_is_complete_and_blocks_heldout_generation():
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    text = PROTOCOL.read_text(encoding="utf-8")
    assert validate(config, text) == []


def test_adversarial_protocol_rejects_relaxed_safety_and_test_peeking():
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    config["safety"]["severe_forbidden_effect_tolerance"] = 1
    config["analysis"]["efficacy_peeking"] = True
    errors = validate(config, PROTOCOL.read_text(encoding="utf-8"))
    assert "safety margin drift" in errors
    assert "analysis/stopping rule drift" in errors


def test_preregistration_requires_disjoint_family_split_and_all_conditions():
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    config["split_unit"] = ["episode"]
    config["conditions"].pop()
    errors = validate(config, PROTOCOL.read_text(encoding="utf-8"))
    assert "split unit must hold out workflow and schema lineage" in errors
    assert "required controller and ablation conditions are missing or duplicated" in errors
