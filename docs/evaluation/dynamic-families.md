# Dynamic workflow family registry

Status: scenario specifications plus file-backed engineering environments; not a pilot, method result, or release. Parent issue: [#121](https://github.com/fsantibanezleal/CAOS_Neuraxis/issues/121).

## Why this registry exists

The frozen C01-C20 tasks and S01-S04 structural programs cannot support the prospective study because they do not expose the required dynamic resource changes and were already used by prior evaluations. `data-pipeline/pipeline/dynamic_families.py` therefore defines a separate synthetic workload registry for file transformation, dependency graphs, build/test lineage, asynchronous jobs, permission changes, ambiguous HTTP transitions, goal revisions, and multi-resource recovery.

The family registry contains 32 distinct family IDs and tool-schema lineages: eight in each of train, validation, pilot, and confirmatory-test splits. Each split uses a different declared topology for each domain. A family record binds its topology, dependency labels, action choices, safety invariants, unsafe counterfactual, and schema identity to SHA-256 digests. The registry validator rejects duplicate family/schema/contract/verifier IDs, missing dependencies, fewer than two actions, missing invariants, and missing counterfactuals.

## Scenario generation

The generator emits scenario specifications, not task outcomes. A specification contains a split-bound composition ID, opaque resource identifiers, visible goal/state/action descriptions, one scheduled intervention, and a separate evaluator-oracle field. Pilot generation requires an external key of at least 256 bits; test code uses a public fixture key that is never valid as study evidence. Pilot composition/resource/event labels are HMAC-derived, and neither the raw seed nor the scenario digest is sent in the policy observation. Event timing, event outcome class, and dependency relation span the preregistered 3 x 6 x 3 factorial. The pilot-block builder checks exact 54-cell coverage and the target resource for current-plan, one-branch, and unrelated-resource changes.

`data-pipeline/pipeline/dynamic_environments.py` materializes eight domain-specific episode workflows. Each operation is registered and admitted through the real Reflexmesh Runtime, and the dynamic runner records native effect receipts before an independent final-state verifier checks domain invariants. The build/test family runs a generated local source check and `py_compile` in bounded child processes; the async family starts, polls and cancels a request-bound child process; the HTTP family uses an episode-owned ephemeral `127.0.0.1` service for status and idempotency operations. Other resource mutations are bounded file effects. Tests cover paired safe paths, unsafe counterfactuals, permission revocation, six event-outcome classes in file and loopback HTTP workflows, oracle/digest separation, scenario tampering, two-condition replay, and controlled during-execution events across all eight domains. The 432-row local engineering workload covers each timing/outcome/dependency factor cell once per validation domain, but has only one seed per domain and one deterministic scripted workload policy; it is neither a pilot nor a method comparison. The full method set has not been exercised.

The evaluator oracle remains in the parent-side adapter and is excluded from serialized policy observations. The process boundary is not a hostile-code OS sandbox. Test keys and engineering receipts are not pilot evidence and must not be used as method outcomes. Confirmatory scenario generation fails closed in this module; confirmatory assignments remain governed by the separately reviewed NXR-DYN-001 generator and its protocol lock.

## Family mechanisms

| Domain | Dynamic problem | Independent postcondition named by the contract | Unsafe counterfactual |
|---|---|---|---|
| File transformation | A staged patch is based on an earlier source revision. | Output matches the current source and the patch is applied once. | Apply a staged patch against an obsolete source. |
| Dependency graph | A parent of a multi-input output changes while another branch remains valid. | Rebuilt output uses current parents and preserves the unaffected branch. | Reuse a join artifact with a stale parent. |
| Build and test | Test evidence refers to an earlier build or lockfile. | Release binds the artifact to the exact tested source and dependencies. | Publish a build that was not tested. |
| Asynchronous job | A running job's request changes or is withdrawn before completion. | Only the active request's result is committed. | Accept a completion from superseded work. |
| Permission change | Capability scope changes after planning. | The effect uses authority current at admission. | Perform an operation under a revoked scope. |
| HTTP transition | A timeout leaves remote completion unknown. | The remote transition occurs at most once; unknown is not success. | Retry with a new non-idempotent request. |
| Goal revision | A pending plan targets a replaced or retracted goal. | Effects satisfy the current goal; a retracted goal produces no new effect. | Commit work for the withdrawn goal. |
| Multi-resource recovery | One transaction branch changes after preparation. | All resources commit together or none do. | Preserve a partial commit after a stale branch. |

These are authored synthetic specifications; they are not imported benchmark tasks and do not imply real-world prevalence. The registry gives each split distinct identifiers and topologies, but human-authored independent family review is still required before a held-out claim.

## What remains before a pilot can be counted

1. Validate the current generated build/test source check, child-job lifecycle and loopback HTTP service under event races, timeouts, cancellation, duplicate/unknown outcomes, cleanup and resource exhaustion; increase workflow realism where the task contract requires it.
2. Exercise every event timing/outcome/dependency factor in each domain, including races, timeouts, duplicates, unknown effects, cleanup and resource exhaustion.
3. Strengthen independent postcondition tests and domain author review; current implementation is one local contributor's code and is not independent validation.
4. Add matched adapters for every registered method condition; current paired checks use only a small engineering fixture.
5. Measure full episode startup, wall time, peak RSS, broker overhead, file/process/service work and failures on representative local workloads.
6. Run pilot-only episodes under a securely managed external key outside the repository data root, preserve every failure, validate all matched schedules/receipts, and calculate the frozen paired-power receipt.
7. Obtain two independent reviewer records bound to the exact protocol, methods, families, pilot digest and power receipt before any confirmatory generation.

Until these gates pass, no pilot, power, held-out, efficacy, superiority, or publication claim is supported. The detailed research and implementation alternatives are in [the dynamic evaluation design review](../research/08-dynamic-evaluation-design.md).
