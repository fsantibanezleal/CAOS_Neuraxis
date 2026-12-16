# Dynamic family environments validation

## Status

Engineering implementation is in progress. The evidence below validates local harness behavior and resource cost only. It is not pilot data, a method comparison, or a confirmatory result. Issue [#121](https://github.com/fsantibanezleal/CAOS_Neuraxis/issues/121) remains open.

## Executed checks

| Check | Result | Boundary |
| --- | --- | --- |
| `tests/test_dynamic_environments.py::test_each_domain_runs_real_effects_through_reflexmesh` | Passed for the eight domain adapters | Confirms registered effects and final-state verifiers on synthetic workspaces |
| `tests/test_dynamic_environments.py::test_adversarial_during_execution_event_is_applied_inside_each_domain_effect_window` | Passed for the eight domain adapters | Confirms a scenario-bound event is recorded after native admission and before the domain handler finishes |
| `tests/test_dynamic_environments.py::test_oracle_and_evaluator_digest_are_absent_from_serialized_observation` | Passed | Confirms this observation serialization omits oracle data and evaluator digest |
| `tests/test_dynamic_environments.py`, `tests/test_dynamic_runner.py`, `tests/test_dynamic_resource_benchmark.py` | Passed together on 2026-12-13 | Targeted implementation regression coverage, not research evidence |
| `scripts/check_dynamic_runner.py` | Passed; 0 hash-checked records; confirmatory generation remains locked | Validates the evidence contract and fail-closed generation boundary |
| `scripts/check_dynamic_workload.py` | Passed after current-source rebake; 8 domains, 432 scenarios, 54 factor cells per domain | Validates the local characterization artifact digest, sources, matrix and recomputed summaries |

## Local workload receipt

The balanced validation workload at `docs/evaluation/dynamic-environment-workload-baseline.json` contains one deterministic scripted run for every combination of event timing, outcome class, and dependency relation in each of eight synthetic domains. The current-source rebake on `e223a772c6b1c4cc799768e0f17f0b38400cd66d` has report SHA-256 `7da2d53888ba9008934d2548f2399450dd84df1d5a467fc77ceca2cac8ab3ddf`. It records 404 verified successes and 28 non-successes: 22 independently verified task failures and six broker rejections. No event-order-drift rows remain after fixing the environment lock that had serialized in-flight events. All failures remain in the denominator.

The receipt is a single-seed, one-host engineering characterization. Event windows are synchronized synthetic interventions, not estimates of natural event frequency. The deterministic workload policy was not trained or selected as a method. These rows cannot establish comparative task success, pilot validity, statistical power, method efficacy, or production capacity.

## Remaining acceptance work

- Exercise every timing, outcome, dependency and race condition across each domain with independent contract and verifier review.
- Complete matched adapters for all preregistered conditions and prove identical observations, event schedules, effect authority, and compute/action budgets.
- Obtain independent authorship/review records for the held-out family contracts and policy implementation.
- Generate pilot-only randomized outcomes using an external 256-bit key, retain every run, and produce the protocol-defined power receipt before any confirmatory assignment.
- Obtain two independent reviews bound to exact protocol, source, methods, families, pilot digest and power receipt.
- Keep confirmatory generation disabled until the preregistration gates and salt commitment are verified.

## Current-source rerun (2026-12-13)

The report had become stale after preregistered scenario-selection code changed its source digest. I reran all 432 engineering cases in a new scratch directory under the configured external data root and regenerated both report and summary. The source digest now validates; the success/failure counts are unchanged, but per-domain timings differ from the prior run and are recorded only in the regenerated baseline. The run remains single-seed local characterization, not pilot evidence.

## Requirement mapping and adversarial checks

| Requirement | Adversarial check | Gate |
| --- | --- | --- |
| DFE-001 | Mutate a family scenario to request an unregistered action and require rejection before opening an environment. | `tests/adversarial/test_dynamic_family_acceptance.py::test_adversarial_registered_action_boundary_rejects_scenario_tampering` |
| DFE-002 | Serialize the policy observation and search for the oracle marker, unsafe counterfactual, and scenario evaluator digest. | `tests/adversarial/test_dynamic_family_acceptance.py::test_adversarial_policy_observation_never_contains_evaluator_oracle` |
| DFE-003 | Tamper with event identity, timing, target, scope or outcome; replay duplicate events; verify all eight controlled in-effect windows. | `tests/adversarial/test_dynamic_family_acceptance.py::test_adversarial_event_rejects_tamper_and_duplicate_delivery`; `tests/test_dynamic_environments.py::test_adversarial_during_execution_event_is_applied_inside_each_domain_effect_window` |
| DFE-004 | Change a resource revision after observation and require native admission to reject the stale candidate with no output effect. | `tests/adversarial/test_dynamic_family_acceptance.py::test_adversarial_stale_effect_candidate_is_denied_after_resource_revision` |
| DFE-005 | Execute an obsolete patch and require independent final-state verification to reject success. | `tests/adversarial/test_dynamic_family_acceptance.py::test_adversarial_verifier_rejects_obsolete_patch_application` |
| DFE-006 | Submit matched records with different hidden event schedules and require replay validation to fail closed. | `tests/adversarial/test_dynamic_family_acceptance.py::test_adversarial_matched_replay_rejects_changed_event_schedule` |
| DFE-007 | Mutate a retained workload outcome without updating its report digest and require the artifact audit to reject it. | `tests/adversarial/test_dynamic_family_acceptance.py::test_adversarial_workload_report_rejects_mutated_outcome` |
