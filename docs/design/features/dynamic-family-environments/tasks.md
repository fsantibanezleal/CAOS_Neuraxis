# Dynamic family environments tasks

## Convergence

**Not converged.** Eight domain handlers now execute through Reflexmesh and `DynamicEpisodeRunner`; build/test uses bounded local subprocess checks, async jobs use a request-bound child process, and the HTTP workflow uses an episode-owned loopback service. These are engineering fixtures, not pilot evidence. Event timing and cross-method pairing still need stronger domain-wide acceptance.

| Task | Requirement | State | Exit evidence |
|---|---|---|---|
| Define shared isolated episode workspace and Runtime tool-registration harness | DFE-001 | Implemented, not converged | `tests/test_dynamic_environments.py`; all eight workflows pass native receipts in fixtures |
| Implement file patch/rebase and dependency-frontier environments | DFE-001/004/005 | File-backed path implemented; acceptance open | Current tests cover safe/unsafe transitions; real patch/rebuild workloads and event races remain |
| Implement build/test provenance environment | DFE-001/004/005 | Implemented with local subprocess checks; acceptance open | Source verification and `py_compile` subprocesses now run; stale test evidence and artifact lineage remain covered |
| Implement async job and cancellation/revision environment | DFE-001/003/004/005 | Implemented with child-process lifecycle; acceptance open | Fixed-argument child writes request-bound output and cancellation joins it; event races and all outcomes remain |
| Implement scoped permission environment | DFE-001/003/004/005 | Partial | Runtime capability revocation test passes; event timing/domain-wide authority cases remain |
| Implement loopback HTTP idempotency environment | DFE-001/003/004/005 | Implemented with loopback service; acceptance open | Episode-owned ephemeral 127.0.0.1 service handles status/idempotency; unknown-response/event reconciliation tests remain |
| Implement goal revision and multi-resource recovery environments | DFE-001/003/004/005 | File-backed path implemented; acceptance open | Replan/retract and transaction counterfactuals pass fixture checks; concurrent transaction tests remain |
| Prove oracle separation, event semantics and cross-method pairing | DFE-002/003/006 | Partial | Scenario-bound event identity/kind/timing/action/target/scope/outcome checks, duplicate-delivery rejection, domain-specific resource invalidation, stale-candidate rejection and in-effect timing checks across all eight domains pass. The local 432-row matrix covers every factor cell once per validation domain, but it is not randomized pilot evidence and the full matched method set remains untested. |
| Validate on representative local workloads and update evidence limits | DFE-001/003/006 | In progress | The local characterization records per-domain latency, memory, startup, file/process/service cost and retained failures; a single Windows workstation does not establish population cost or production capacity. |
| Execute and audit the balanced validation workload receipt and readable summary | DFE-007 | Implemented, engineering-only | `docs/evaluation/dynamic-environment-workload-baseline.json`; digest-bound Markdown summary; all 54 timing/outcome/dependency cells per domain; one seed per domain; not pilot or method-comparison evidence |
| Run feature convergence and update NXR-DYN-001 progress | DFE-001..006 | Blocked | Every gate passes; pilot remains a distinct subsequently authorized protocol stage |

## Current engineering checks

- `tests/test_dynamic_environments.py`: focused outcomes cover eight native Runtime task paths, unsafe counterfactuals, permission revocation, file and loopback HTTP event outcomes, policy-oracle separation, scenario tampering, and matched replays.
- `tests/test_dynamic_families.py` and `tests/test_dynamic_control_protocol.py`: pass with pilot specs now requiring a 256-bit external key.
- Ruff, SDD/preregistration/runner guards and `git diff --check`: pass for the current implementation files.
- Full `scripts/check_product_gates.py --scope source` passed on commit `52a8b36`, including repository-wide content/contract checks, fresh-kernel execution of all 38 bilingual notebooks, artifact audits, and the complete Python suite. This evidence does not close the planned environment gates or authorize pilot/confirmatory claims.
- PR #157 merged as `a671ed1`; hosted CI run `49039668703` passed. The post-merge full source gate passed with `.venv` and an external `CAOS_TEMP_ROOT`; the Windows Store `python` shim was not used.
- Event-coverage follow-up adds hash-bound schedule enforcement and cross-domain event invalidation tests. The full single-seed local validation factorial and eight-domain event-window integration tests now pass; cross-method and pilot acceptance remain open.
- Runner records absolute effect start/finish times. Dynamic-family `during_execution` events use an admitted-effect handoff and are rejected outside the measured native-effect interval; late or missed windows remain failures.
- The environment's coarse effect lock previously delayed scheduled during-execution events until after native effects; 42/432 local rows were therefore schedule drift. PR #163 adds a controlled admitted-effect handoff and eight-domain timing tests. The rerun retains 404/432 verified successes and 28 failures, with zero schedule-drift rows; this is harness/engineering characterization only.
- These are local engineering checks only. There are no pilot receipts, no power receipt, no independent external reviews, and no held-out result.
