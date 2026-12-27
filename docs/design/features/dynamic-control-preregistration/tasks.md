# Dynamic-control preregistration tasks and convergence

## Current convergence

**Not converged.** The protocol, split-disjoint scenario specifications, eight executable synthetic workflow structures, dynamic runner, raw validation comparator selector, pilot-record validator, and power planner are implemented. The 32 split-specific fixture labels reuse those eight structures and are not independent authored families. They are infrastructure, not completed evidence-bearing study stages. No qualifying independently authored family set, external validation inventory, pilot inventory, power receipt, or independent review records are present; confirmatory generation remains locked. Do not close issue #121 or claim efficacy.

## Tasks

| Task | Requirement | State | Evidence / exit condition |
|---|---|---|---|
| Freeze protocol factors, safety rules, stopping rules, and comparator-selection rule | DCP-001 | Implemented | `docs/evaluation/preregistered-dynamic-control-v1.md`; `scripts/check_preregistration.py`; adversarial protocol tests |
| Register split-disjoint family/schema specifications and generate randomized factor-complete pilot specifications | DCP-003/004 | Implemented as specifications; family behavior review open | `tests/test_dynamic_families.py`; hashes and generated assignments do not establish independent authorship or task validity |
| Execute all eight synthetic workflows with real native effects, receipts, and independent verifiers | DCP-003/004 | Implemented as local engineering harness | Dynamic environment and adversarial tests; 432-row single-seed workload is not pilot data |
| Recompute the validation comparator from raw matched validation episodes and safety-audit records | DCP-001/002 | Validator implemented; no qualifying external inventory/audits | `scripts/select_validation_baseline.py`; selector regenerates assignments, checks record/audit hashes, and computes outcomes and full episode wall time; no accepted selection receipt exists |
| Validate the external randomized pilot inventory and every paired runner receipt | DCP-004 | Validator implemented; no actual pilot inventory | `pipeline.pilot_power.validate_pilot_inventory` verifies the key-derived 8-family × 54-cell × ≥10-seed assignment matrix, byte digests, matched schedules/budgets/lineages, and verifier outcomes |
| Calculate and freeze power from the eligible pilot and validation receipts | DCP-002/004 | Planner implemented; no eligible receipt | `scripts/plan_paired_power.py`; no accepted pilot or power artifact exists |
| Obtain independent authorship/review of family contracts and verifier behavior | DCP-003 | Open | Two attributable reviewers, scope/conflicts, and findings linked to the exact family/verifier digests |
| Run a bounded, excluded pilot with full failure and resource accounting | DCP-004 | Blocked on external family validation and pilot execution | Preserve every success and non-success with source/runtime/method hashes and measured resources; do not fabricate input records |
| Obtain two external independent reviews of exact protocol, families, method set, and power | DCP-002 | Open | Two verifiable review records bound to the exact reviewed digests; implementation authors cannot self-review |
| Enable held-out assignments only after every preregistered gate passes | DCP-002 | Blocked; fail-closed | `tests/test_dynamic_control_protocol.py`; verified freeze and committed salt receipt |
| Execute the held-out matrix, verify all records, and analyze all outcomes | DCP-002 | Blocked | Complete matched inventory, replay/safety audit, and preregistered family-clustered uncertainty analysis |
| Reconcile app, notebooks, manuscripts, and publication files to validated results | DCP-002 | Blocked | Independent result review; report only measured conclusions and negative outcomes |

## Validation record

## Current validation record (2026-12-13)

- Raw validation comparator selection and pilot-receipt validation have been implemented and merged through PRs #165 and #166. The latest full source gate passed on develop `d2fcd69`; all 38 EN/ES notebooks executed in fresh kernels and the complete Python suite passed with three skips.
- Hosted Neuraxis CI passed on `d2fcd69` (run `49113972189`) and on `e223a77` (run `49114536481`). The current workload baseline was rebaked against `e223a77`; its current-source receipt is `7da2d53888ba9008934d2548f2399450dd84df1d5a467fc77ceca2cac8ab3ddf`. It remains engineering-only and creates no validation or pilot records.
- No qualifying external validation inventory, independent safety-audit set, pilot inventory, power receipt, family-review records, external protocol reviews, or held-out result exists. The runner check reports zero hash-checked study records, and confirmatory generation remains locked.
- The single-seed local engineering characterization remains 404/432 verified successes and 28 non-successes after eliminating event-order drift. These observations are not evidence for selecting a comparator, computing study power, or claiming a method advantage.
- Earlier validation notes remain in Git history. The current release decision must use the latest receipts and gates above, not historical status text.
