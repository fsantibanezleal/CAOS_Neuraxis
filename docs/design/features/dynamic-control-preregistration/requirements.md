# Prospective dynamic-control study requirements

The prospective evaluation now has a fail-closed protocol/specification generator and a versioned synthetic family/scenario-spec generator. It still lacks executable dynamic workflow environments, independently reviewed family authorship, matched pilot receipts, the power receipt, two external review records, a validated candidate comparison, and confirmatory results.

| ID | Requirement | Gate |
|---|---|---|
| DCP-001 | WHEN the prospective study protocol is checked, THE repository SHALL reject changes that relax its split, comparator, outcome, safety, uncertainty, or stopping rules. | `scripts/check_preregistration.py` |
| DCP-002 | WHEN a confirmatory test-spec matrix is generated, THE generator SHALL require disjoint family/schema lineages, exact protocol/source/method digests, dual independent review records, a frozen power calculation, and a committed held-out salt before it emits any test assignment. | `tests/test_dynamic_control_protocol.py::test_adversarial_confirmatory_generation_is_locked_in_current_protocol` |
| DCP-003 | WHEN the authored registry is loaded, THE system SHALL require at least eight unique family and tool-schema lineages in each split, with explicit task topology, resource dependencies, action choices, invariants, counterfactual failure, and content hashes. | `tests/test_dynamic_families.py::test_adversarial_registry_has_disjoint_families_and_schemas_for_all_splits` |
| DCP-004 | WHEN an excluded pilot scenario block is generated, THE system SHALL generate all 54 preregistered intervention cells reproducibly, target a resource consistent with its dependency relation, keep oracle fields separate from policy-visible state, and reject confirmatory scenario generation. | `tests/test_dynamic_families.py::test_adversarial_every_pilot_family_has_a_nontrivial_54_cell_scenario_block`; `tests/test_dynamic_families.py::test_adversarial_confirmatory_scenario_generation_fails_closed` |
