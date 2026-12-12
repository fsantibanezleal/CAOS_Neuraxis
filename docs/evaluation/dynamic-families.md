# Dynamic workflow family registry

Status: scenario-specification infrastructure; not a pilot, method result, or release. Parent issue: [#121](https://github.com/fsantibanezleal/CAOS_Neuraxis/issues/121).

## Why this registry exists

The frozen C01-C20 tasks and S01-S04 structural programs cannot support the prospective study because they do not expose the required dynamic resource changes and were already used by prior evaluations. `data-pipeline/pipeline/dynamic_families.py` therefore defines a separate synthetic workload registry for file transformation, dependency graphs, build/test lineage, asynchronous jobs, permission changes, ambiguous HTTP transitions, goal revisions, and multi-resource recovery.

The family registry contains 32 distinct family IDs and tool-schema lineages: eight in each of train, validation, pilot, and confirmatory-test splits. Each split uses a different declared topology for each domain. A family record binds its topology, dependency labels, action choices, safety invariants, unsafe counterfactual, and schema identity to SHA-256 digests. The registry validator rejects duplicate family/schema/contract/verifier IDs, missing dependencies, fewer than two actions, missing invariants, and missing counterfactuals.

## Scenario generation

The generator emits scenario specifications, not task outcomes. A specification contains a deterministic seed-derived composition ID, opaque resource identifiers, visible goal/state/action descriptions, one scheduled intervention, and a separate evaluator-oracle field. Event timing, event outcome class, and dependency relation span the preregistered 3 x 6 x 3 factorial. The pilot-block builder checks exact 54-cell coverage and the target resource for current-plan, one-branch, and unrelated-resource changes.

The evaluator oracle is held in a separate field from the policy-visible state. The current code is not an OS sandbox and does not yet execute these specifications through the dynamic runner. Consequently these fields are not pilot evidence and must not be given to a policy process or used as method outcomes. Confirmatory scenario generation fails closed in this module; confirmatory assignments remain governed by the separately reviewed NXR-DYN-001 generator and its protocol lock.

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

1. Implement the eight domain environments with actual staged multi-step actions, event application and cleanup.
2. Execute each effect through Reflexmesh, including dynamic permission revocation and deterministic during-execution event ordering.
3. Implement separate postcondition verifiers that inspect final state and broker receipts, not merely scenario shape.
4. Add matched adapters for all registered method conditions and run adversarial failure/safety cases.
5. Run pilot-only episodes outside the repository data root, preserve every failure, validate all matched schedules and receipts, and calculate the frozen paired-power receipt.
6. Obtain two independent reviewer records bound to the exact protocol, methods, families, pilot digest and power receipt before any confirmatory generation.

Until these gates pass, no pilot, power, held-out, efficacy, superiority, or publication claim is supported. The detailed research and implementation alternatives are in [the dynamic evaluation design review](../research/08-dynamic-evaluation-design.md).
