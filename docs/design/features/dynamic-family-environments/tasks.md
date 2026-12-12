# Dynamic family environments tasks

## Convergence

**Not converged.** The first effectful vertical exists on the implementation branch: eight domain handlers write episode-owned files through Reflexmesh, and the dynamic runner has exercised matched safe action sequences. It is still engineering-fixture evidence. The HTTP and subprocess tasks below are not implemented; event timing and cross-method pairing need stronger domain-wide acceptance.

| Task | Requirement | State | Exit evidence |
|---|---|---|---|
| Define shared isolated episode workspace and Runtime tool-registration harness | DFE-001 | Implemented, not converged | `tests/test_dynamic_environments.py`; all eight workflows pass native receipts in fixtures |
| Implement file patch/rebase and dependency-frontier environments | DFE-001/004/005 | File-backed path implemented; acceptance open | Current tests cover safe/unsafe transitions; real patch/rebuild workloads and event races remain |
| Implement build/test provenance environment | DFE-001/004/005 | File-backed path implemented; process validation open | Real source/build/test subprocesses and artifact provenance still required |
| Implement async job and cancellation/revision environment | DFE-001/003/004/005 | File-backed path implemented; process validation open | Real child-process lifecycle, cancellation and late completion receipts still required |
| Implement scoped permission environment | DFE-001/003/004/005 | Partial | Runtime capability revocation test passes; event timing/domain-wide authority cases remain |
| Implement loopback HTTP idempotency environment | DFE-001/003/004/005 | File-backed model only | Episode-owned local HTTP service, unknown response reconciliation and exactly-once test still required |
| Implement goal revision and multi-resource recovery environments | DFE-001/003/004/005 | File-backed path implemented; acceptance open | Replan/retract and transaction counterfactuals pass fixture checks; concurrent transaction tests remain |
| Prove oracle separation, event semantics and cross-method pairing | DFE-002/003/006 | Partial | Pilot secret-key and no-digest leakage checks pass; event factors across all domains and paired receipts remain |
| Validate on representative local workloads and update evidence limits | DFE-001/003/006 | Open | Per-domain latency, memory, startup, file/process/service cost and failure inventory |
| Run feature convergence and update NXR-DYN-001 progress | DFE-001..006 | Blocked | Every gate passes; pilot remains a distinct subsequently authorized protocol stage |

## Current engineering checks

- `tests/test_dynamic_environments.py`: 33 focused outcomes pass, including eight native Runtime task paths, unsafe counterfactuals, permission revocation, event outcome distinctions, policy-oracle separation, and matched public observations.
- `tests/test_dynamic_families.py` and `tests/test_dynamic_control_protocol.py`: pass with pilot specs now requiring a 256-bit external key.
- Ruff, SDD/preregistration/runner guards and `git diff --check`: pass for the current implementation files.
- These are local engineering checks only. There are no pilot receipts, no power receipt, no independent external reviews, and no held-out result.
