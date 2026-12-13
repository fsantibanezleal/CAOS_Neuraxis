# Dynamic family environments tasks

## Convergence

**Engineering implementation complete; study acceptance remains open.** Eight synthetic domain handlers execute through Reflexmesh and `DynamicEpisodeRunner`. The local balanced workload and adversarial checks exercise the declared event factors, resource changes, effect receipts, independent verifiers, and unsafe counterfactuals. These establish harness behavior only; they do not establish independent family authorship, representative external validation, a method comparison, or pilot evidence.

| Task | Requirement | State | Exit evidence |
|---|---|---|---|
| Define isolated episode workspace, registered actions, and Runtime boundary | DFE-001 | Implemented; independent family acceptance open | `tests/adversarial/test_dynamic_family_acceptance.py`; registered-action tampering is rejected |
| Implement eight domain workflows with concrete effects and verifiers | DFE-001/004/005 | Implemented as synthetic local environments | `tests/test_dynamic_environments.py`; file, process, child-job, and loopback HTTP effects use native receipts and independent final-state checks |
| Separate policy-visible observations from evaluator truth | DFE-002 | Implemented; local boundary checks pass | `tests/adversarial/test_dynamic_family_acceptance.py::test_adversarial_policy_observation_never_contains_evaluator_oracle` |
| Apply events at authenticated, scenario-bound timing and reject stale/duplicate effects | DFE-003/004 | Implemented; local event-window checks pass | Event identity, kind, timing, action index, target, scope, outcome, resource revision, duplicate delivery, and in-effect timing are covered across domains |
| Reject unsafe terminal states and preserve matched exogenous inputs | DFE-005/006 | Implemented at harness boundary; empirical matched-method acceptance open | Independent verifier/counterfactual and schedule-equivalence adversarial checks; no complete method-comparison inventory exists |
| Characterize the complete local timing/outcome/dependency matrix | DFE-007 | Implemented; engineering-only | `docs/evaluation/dynamic-environment-workload-baseline.json`; current-source report SHA-256 `7da2d53888ba9008934d2548f2399450dd84df1d5a467fc77ceca2cac8ab3ddf`; 432 runs, 404 verified successes, 28 non-successes; one deterministic seed per validation family |
| Establish independent family authorship and representative semantic review | DFE-003 | Open | Attributable reviewers with recorded scope/conflicts must verify family contracts and actual verifier behavior; hashes alone are insufficient |
| Execute the method set on externally validated, randomized pilot scenarios | DFE-004/006 | Blocked on family review and external pilot execution | Complete matched runner receipts, failures, source/runtime/method digests, and resource measures must be generated from the external pilot key |
| Converge the study and report method evidence | DFE-001..007 | Blocked | Validation and pilot records, independent reviews, a power receipt, and two reviews of the frozen protocol are absent; held-out execution remains locked |

## Current engineering checks

- `tests/test_dynamic_environments.py`: focused outcomes cover eight native Runtime task paths, unsafe counterfactuals, permission revocation, file and loopback HTTP event outcomes, policy-oracle separation, scenario tampering, and matched replays.
- `tests/test_dynamic_families.py` and `tests/test_dynamic_control_protocol.py`: pass with pilot specs now requiring a 256-bit external key.
- Ruff, SDD/preregistration/runner guards and `git diff --check`: pass for the current implementation files.
- `tests/test_dynamic_environments.py`, `tests/test_dynamic_runner.py`, `tests/test_dynamic_families.py`, and `tests/test_dynamic_control_protocol.py` pass in the current source-gate run.
- The complete product source gate passed on develop commit `d2fcd69`, including fresh-kernel execution of 38 bilingual notebooks, research/artifact checks, and the full Python suite (three skips). Hosted Neuraxis CI also passed on that commit (run `49113972189`).
- The notebook-quality workflow addition is merged as `e223a77`; hosted CI run `49114536481` passed. The current-source rebake on that source revision produced receipt `7da2d53888ba9008934d2548f2399450dd84df1d5a467fc77ceca2cac8ab3ddf` and passed `scripts/check_dynamic_workload.py`.
- After adding the current-source receipt verifier to the product source gate and hosted/release workflows, the complete local source gate passed again on this task branch. It reran all 38 notebooks and the complete Python suite (three skips); the new receipt verifier accepted the rebaked 432-row report.
- The event-window correction retains 404/432 verified successes and 28 non-successes, with zero schedule-drift rows. The denominator and failure classes remain visible; this is one-host engineering characterization, not a method comparison.
- There are no accepted external validation records, pilot receipts, power receipt, independent family reviews, two external protocol reviews, or held-out result. Confirmatory generation remains locked.
