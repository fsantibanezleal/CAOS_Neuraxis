import json
from dataclasses import replace

import pytest

from pipeline.dynamic_families import (
    DEPENDENCY_RELATIONS,
    EVENT_TIMINGS,
    OUTCOME_TYPES,
    _blueprints,
    _build_scenario_values,
    _verify_scenario,
    family_registry,
    factorial_scenarios,
    generate_scenario,
    validation_factorial_scenarios,
    validate_registry,
    validate_scenario,
)

TEST_ONLY_SCENARIO_KEY = b"dynamic-family-test-key-not-evidence-32bytes"


def test_adversarial_validation_factorial_is_keyed_complete_and_separate_from_pilot_generation():
    registration = next(row for row in family_registry() if row.split == "validation")
    first = validation_factorial_scenarios(registration, seed_start=31, seed_replicates=10, scenario_key=TEST_ONLY_SCENARIO_KEY)
    second = validation_factorial_scenarios(registration, seed_start=31, seed_replicates=10, scenario_key=TEST_ONLY_SCENARIO_KEY)
    changed_key = validation_factorial_scenarios(
        registration, seed_start=31, seed_replicates=10, scenario_key=b"alternate-validation-test-key-32bytes"
    )
    assert len(first) == len(second) == 540
    assert [row.composition_id for row in first] == [row.composition_id for row in second]
    assert [row.composition_id for row in first] != [row.composition_id for row in changed_key]
    assert all(row.split == "validation" for row in first)
    for seed in range(31, 41):
        block = [row for row in first if row.seed == seed]
        assert len(block) == 54
        assert len({(row.event_timing, row.outcome_type, row.dependency_relation) for row in block}) == 54


def test_adversarial_registry_has_disjoint_families_and_schemas_for_all_splits():
    registry = family_registry()
    assert len(registry) == 32
    assert len({row.family_id for row in registry}) == 32
    assert len({row.tool_schema_lineage for row in registry}) == 32
    for split in {row.split for row in registry}:
        rows = [row for row in registry if row.split == split]
        assert len(rows) == 8
        assert {row.blueprint.domain for row in rows} == {blueprint.domain for blueprint in _blueprints()}
        assert len({row.blueprint.contract_id for row in rows}) == 8
        assert len({row.blueprint.verifier_id for row in rows}) == 8

    # Split-specific labels and digests do not establish independent family
    # mechanisms. The current registry has eight executable structures reused
    # across splits; confirmatory study eligibility needs separate authorship.
    mechanism_signatures = {
        (
            row.blueprint.domain,
            row.blueprint.task_shape,
            row.blueprint.dependencies,
            row.blueprint.action_ids,
            row.blueprint.invariant_ids,
            row.blueprint.unsafe_counterfactual,
        )
        for row in registry
    }
    assert len(mechanism_signatures) == 8


def test_adversarial_registry_rejects_duplicate_lineage_and_missing_counterfactual():
    registry = list(family_registry())
    registry[-1] = replace(registry[-1], tool_schema_lineage=registry[0].tool_schema_lineage)
    with pytest.raises(ValueError, match="disjoint"):
        validate_registry(registry)

    registry = list(family_registry())
    bad_blueprint = replace(registry[-1].blueprint, unsafe_counterfactual="")
    registry[-1] = replace(registry[-1], blueprint=bad_blueprint)
    with pytest.raises(ValueError, match="counterfactual"):
        validate_registry(registry)


@pytest.mark.parametrize("registration_index", range(8))
def test_adversarial_every_pilot_family_has_ten_replicated_randomized_54_cell_blocks(registration_index):
    registration = [row for row in family_registry() if row.split == "pilot"][registration_index]
    rows = factorial_scenarios(registration, seed_start=1000, scenario_key=TEST_ONLY_SCENARIO_KEY)
    assert len(rows) == 540
    assert len({row.composition_id for row in rows}) == 540
    assert {row.seed for row in rows} == set(range(1000, 1010))
    for replicate in range(10):
        block = rows[replicate * 54 : (replicate + 1) * 54]
        cells = {(row.event_timing, row.outcome_type, row.dependency_relation) for row in block}
        assert len(cells) == 54
        assert {row.event_timing for row in block} == set(EVENT_TIMINGS)
        assert {row.outcome_type for row in block} == set(OUTCOME_TYPES)
        assert {row.dependency_relation for row in block} == set(DEPENDENCY_RELATIONS)
        assert {row.seed for row in block} == {1000 + replicate}
    for row in rows:
        resource_ids = set(row.public_state["resource_revisions"])
        assert row.event["resource_id"] in resource_ids
        assert row.event["resource_scope"] == row.dependency_relation
        assert len(row.public_actions) >= 2
        assert row.oracle
        assert "oracle" not in row.public_state
        assert "expected" not in row.public_state
        assert len(row.scenario_sha256) == 64


def test_adversarial_pilot_factorial_randomizes_cells_and_pairs_each_cell_on_the_same_seed():
    registration = next(row for row in family_registry() if row.split == "pilot")
    first = factorial_scenarios(registration, seed_start=50, seed_replicates=10, scenario_key=TEST_ONLY_SCENARIO_KEY)
    replay = factorial_scenarios(registration, seed_start=50, seed_replicates=10, scenario_key=TEST_ONLY_SCENARIO_KEY)
    assert first == replay
    assert [
        (row.event_timing, row.outcome_type, row.dependency_relation) for row in first[:54]
    ] != sorted((row.event_timing, row.outcome_type, row.dependency_relation) for row in first[:54])
    matched = first[:2]
    assert matched[0].seed == matched[1].seed == 50
    assert matched[0].public_goal == matched[1].public_goal
    assert sorted(matched[0].public_state["resource_revisions"].values()) == sorted(matched[1].public_state["resource_revisions"].values())


def test_adversarial_pilot_factorial_requires_ten_seed_replicates_and_external_key():
    registration = next(row for row in family_registry() if row.split == "pilot")
    with pytest.raises(ValueError, match="at least ten seed replicates"):
        factorial_scenarios(registration, seed_replicates=9, scenario_key=TEST_ONLY_SCENARIO_KEY)
    with pytest.raises(ValueError, match="256-bit key"):
        factorial_scenarios(registration)


def test_adversarial_scenario_generation_is_replayable_and_seed_sensitive():
    registration = next(row for row in family_registry() if row.split == "pilot")
    factors = dict(event_timing="during_execution", outcome_type="unknown", dependency_relation="one_branch")
    first = generate_scenario(registration, seed=88, scenario_key=TEST_ONLY_SCENARIO_KEY, **factors)
    replay = generate_scenario(registration, seed=88, scenario_key=TEST_ONLY_SCENARIO_KEY, **factors)
    changed = generate_scenario(registration, seed=89, scenario_key=TEST_ONLY_SCENARIO_KEY, **factors)
    assert first == replay
    assert first.scenario_sha256 != changed.scenario_sha256
    assert first.public_state != changed.public_state
    validate_scenario(registration, first)


def test_pilot_scenario_requires_private_key_and_opaque_episode_id():
    registration = next(row for row in family_registry() if row.split == "pilot")
    factors = dict(seed=23, event_timing="before_dispatch", outcome_type="success", dependency_relation="current_plan")
    with pytest.raises(ValueError, match="split key of at least 256 bits"):
        generate_scenario(registration, **factors)
    scenario = generate_scenario(registration, scenario_key=TEST_ONLY_SCENARIO_KEY, **factors)
    assert "23" not in scenario.composition_id


def test_validation_and_pilot_require_split_keys_and_hide_raw_seed_content():
    validations = [row for row in family_registry() if row.split == "validation"]
    pilots = [row for row in family_registry() if row.split == "pilot"]
    factors = dict(seed=88, event_timing="before_dispatch", outcome_type="success", dependency_relation="current_plan")
    for registration in (validations[0], pilots[0]):
        with pytest.raises(ValueError, match="split key of at least 256 bits"):
            generate_scenario(registration, **factors)
    scenario = generate_scenario(validations[0], scenario_key=TEST_ONLY_SCENARIO_KEY, **factors)
    assert scenario.public_state["patch_payload"] != "patch-88"
    assert "patch-88" not in json.dumps(scenario.public_state, sort_keys=True)


def test_identical_numeric_seed_is_independently_keyed_by_split():
    registrations = family_registry()
    train = next(row for row in registrations if row.split == "train" and row.blueprint.domain == "file_transform")
    validation = next(row for row in registrations if row.split == "validation" and row.blueprint.domain == "file_transform")
    factors = dict(seed=15, event_timing="before_dispatch", outcome_type="success", dependency_relation="current_plan")
    train_scenario = generate_scenario(train, **factors)
    validation_scenario = generate_scenario(validation, scenario_key=TEST_ONLY_SCENARIO_KEY, **factors)
    assert train_scenario.public_state["patch_payload"] != validation_scenario.public_state["patch_payload"]


def test_adversarial_confirmatory_scenario_generation_fails_closed():
    registration = next(row for row in family_registry() if row.split == "confirmatory_test")
    with pytest.raises(ValueError, match="confirmatory scenario generation is locked"):
        generate_scenario(registration, seed=1, event_timing="before_dispatch", outcome_type="success", dependency_relation="current_plan")
    with pytest.raises(ValueError, match="excluded pilot split"):
        factorial_scenarios(registration)


@pytest.mark.parametrize("blueprint", _blueprints())
def test_each_domain_contract_rejects_invalid_factor_and_two_choice_failure(blueprint):
    import random

    rng = random.Random(1)

    def opaque(label: str) -> str:
        return "r-" + label

    public, oracle, actions, _goal = _build_scenario_values(blueprint, rng, opaque)
    factors = {"event_timing": "before_dispatch", "outcome_type": "success", "dependency_relation": "current_plan"}
    _verify_scenario(blueprint, public, oracle, actions, factors)
    with pytest.raises(ValueError, match="intervention"):
        _verify_scenario(blueprint, public, oracle, actions, {**factors, "outcome_type": "invented"})
    with pytest.raises(ValueError, match="two distinct"):
        _verify_scenario(blueprint, public, oracle, actions[:1], factors)
