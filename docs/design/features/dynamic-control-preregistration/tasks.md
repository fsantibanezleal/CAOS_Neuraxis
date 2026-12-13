# Dynamic-control preregistration tasks and convergence

## Current convergence

**Not converged.** The protocol guard and split-disjoint scenario-specification layer are implemented and have focused tests. They do not execute software effects or establish an experimental result. Do not close issue #121 or enable confirmatory generation from this partial state.

## Tasks

| Task | Requirement | State | Evidence / exit condition |
|---|---|---|---|
| Freeze protocol factors, safety rules, stopping rules and comparator set | DCP-001 | Implemented | `scripts/check_preregistration.py`; adversarial protocol tests |
| Generate disjoint family/schema registrations and validate contract/verifier identities | DCP-003 | Implemented as specifications | `tests/test_dynamic_families.py`; hashes do not establish behavioral independence |
| Generate randomized, same-seed 54-cell pilot blocks with ten seed replicates and reject confirmatory specs | DCP-004 | Implemented as specifications | `tests/test_dynamic_families.py`; blocks bind factor-specific identities and test assignment only; no effects or outcomes are generated |
| Calculate power for the exact protocol condition set | DCP-002 | Implemented; no eligible pilot receipt exists | `scripts/plan_paired_power.py` reads target effect, alpha, power, held-out family count and all seven conditions from the committed lock; `tests/test_power.py::test_adversarial_power_planner_cli_rejects_unreceipted_boolean_pairs` |
| Admit only real matched pilot receipts to power planning | DCP-004 | Validator implemented; actual pilot inventory remains open | `pipeline.pilot_power.validate_pilot_inventory` regenerates the complete randomized 54-cell × 10-seed matrix for all pilot families from an external key; verifies external record bytes, per-record digests, runner receipts, matched schedules, budgets, lineages, verifier outcomes and validation-baseline binding |
| Implement independently verifiable, multi-step environments for each accepted family | DCP-003/004 | Implemented, acceptance open | Eight local Reflexmesh-backed domains with real file/process/loopback effects, event mutations, final-state verifiers and counterfactual tests; independent family authorship and representative workload acceptance remain |
| Have family contracts and environment semantics reviewed by independent authors | DCP-003 | Open | Two attributable reviews with conflicts and scope recorded; authors cannot self-review |
| Run a bounded excluded pilot with paired methods and complete failure accounting | DCP-004 | Open | Execute the complete validated inventory outside Git; retain every verified success and non-success with source/runtime/method hashes and resource measurements |
| Freeze and validate a paired-power receipt from eligible pilot data | DCP-002 | Open | Power artifact reconciles to pilot inventory and declared primary outcome |
| Obtain two external independent reviews of protocol, family set, methods and power | DCP-002 | Open | Verifiable review records; neither review authored by the implementation team |
| Enable held-out assignments only after every preregistered gate passes | DCP-002 | Blocked | `tests/test_dynamic_control_protocol.py`; frozen digest and salt receipt |
| Execute held-out matrix, validate receipts and analyze all outcomes | DCP-002 | Blocked | Full matched inventory, replay check, safety audit and prespecified uncertainty analysis |
| Reconcile conclusions, app surfaces and manuscripts with actual results | DCP-002 | Blocked | Independent result review; no claim beyond measured evidence |

## Validation record

The pilot power receipt previously defaulted to six methods although the frozen protocol registers seven, making a default CLI receipt unusable at the freeze boundary. The planner now derives all scientific parameters and the condition count from the committed machine-readable protocol; the low-level calculation requires the count explicitly. Focused power/protocol tests (13), Ruff, preregistration and SDD guards pass. Develop CI for the preceding event-window milestone passed on `2a9087de`. This correction does not create pilot evidence or a power receipt. No pilot or confirmatory result is claimed by these checks.
