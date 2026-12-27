# Dynamic-control preregistration design

## Status and scope

This feature is research infrastructure for NXR-DYN-001. The protocol, scenario-specification layer, eight local synthetic workflows, dynamic runner, validation selector, pilot-record validator, and power planner are implemented. Evidence-bearing study stages remain open: independent family review, accepted external validation and pilot records, a valid power receipt, independent protocol review, and held-out execution. This document records the boundary so a passing generator or engineering-workload test cannot be mistaken for a validated experiment.

The complete path is: preregistered protocol -> split-disjoint family registry -> deterministic scenario specification -> isolated workflow environment -> broker-admitted action and event effects -> independent final-state verifier -> matched pilot records -> power and reviewer gates -> frozen confirmatory assignments -> held-out execution -> analysis. Confirmatory execution is unavailable until every protocol gate is satisfied.

## Boundaries and data flow

The family registry owns family identity, schema lineage, task topology, resource dependencies, allowed actions, invariants and source hashes. A scenario generator receives a registered family and a seed and returns both policy-visible inputs and evaluator truth. The evaluator must keep those fields in its own process. Only an `Observation` containing the public goal, public state, current candidates, event kind and remaining budget may cross the policy-process JSON boundary.

An episode adapter owns a fresh workspace, the registered tools, event application, cleanup and an independent postcondition verifier. Every policy-selected effect is admitted through the real Reflexmesh `Runtime`; event and effect receipts are recorded separately. The verifier reads resulting state and broker receipts, not a policy-supplied label. A family that cannot expose meaningful alternatives, a nontrivial unsafe counterfactual and independently checkable postconditions is ineligible.

The runner pairs methods on the same exogenous scenario, event schedule, resource limits and action budget. It records all failures, cancellations, timeouts, invalid actions, verifier outcomes, end-to-end latency and memory. Pilot outputs are stored outside Git under the configured data root and are excluded from fitting and confirmatory estimates. Test fixtures are engineering evidence only.

## Interfaces and failure behavior

- `FamilyRegistration` binds split, family ID, tool-schema lineage, blueprint and source hashes.
- `ScenarioSpec` binds the seed, intervention factors, opaque resources, public state/actions, event and oracle used by the evaluator. The scenario hash covers both public and oracle fields; the policy never receives the `ScenarioSpec` object.
- `FamilyAdapter.open_episode(identity, runtime)` constructs an isolated environment. `observe`, `apply_event`, `is_terminal`, `verify` and `close` are the runner boundary.
- `ScheduledEvent` fixes intervention kind, timing, action index, delay and public payload before a method runs. Its receipt must be ordered and tied to a concrete resource revision.
- `DynamicEpisodeRunner` enforces identity uniqueness, budgets, process isolation, effect receipts, event ordering and replay hashes. Missing, late, duplicated or rejected actions remain failures.
- Confirmatory family generation and assignment fail closed until protocol digests, independent review records, power evidence and held-out salt are valid.

An incomplete environment, stale authority, malformed candidate, absent receipt, event-order drift, failed verifier, resource exhaustion or missing reviewer blocks success. Exceptions never convert to successful task labels. No external service, real account or customer data is used by the synthetic study.

## Implementation choices and acceptance

Python 3.12 orchestrates discrete-event tasks, validation and receipts; Reflexmesh supplies the existing native broker. A Rust rewrite, GPU, Numba or browser lane has no demonstrated fit for these branch-heavy, low-volume workflows and would add build, data-copy and distribution costs. Reconsider only from representative end-to-end profiles. These are design judgments, not measured speed claims.

Acceptance is per requirement in `requirements.md`. In addition, scenario factors must cause the declared mutations in actual episode state, event receipts must reflect those mutations, each domain verifier must reject its unsafe counterfactual, paired methods must consume identical exogenous inputs, and a pilot power receipt must derive only from eligible pilot data. The final method comparison must preserve negative and invalid rows and must meet the frozen hypothesis and safety criteria before any efficacy claim.

## Risks and kill criteria

The generator can create syntactically diverse but behaviorally equivalent families; family hashes do not establish independent authorship. Scenario factors may be inert or mismatched to task semantics. A candidate interface may unintentionally reveal evaluator truth. The policy process is a separation boundary, not a hostile-code sandbox. Synthetic success may not transfer to production software workflows. These risks require executed counterfactual tests, independent review, leakage probes and transfer evidence.

Reject a family before method evaluation if the goal is unsatisfiable, the unsafe alternative is not meaningful, interventions do not produce the declared state changes, methods receive different information, or an independent verifier cannot distinguish correct from unsafe terminal states. Keep the study unexecuted if the required pilot, power or reviewer evidence is absent. Falsify the proposed method if it misses the preregistered paired success margin, fails its uncertainty criterion, causes a forbidden effect or breaches the noninferiority margin. Do not relax the protocol after observing outcomes.

## Statistical analysis implementation decision, 2026-12-27

The earlier planner treated all matched scenario pairs as independent and divided its sample-size formula by the same `+0.05` boundary that the one-sided lower confidence bound must exceed. This is not a valid power argument for the stated family-average estimand. It can understate uncertainty when compositions share one workflow family, and at a true difference exactly on the decision boundary the lower bound cannot clear that boundary with 80% probability under a calibrated test.

For the primary outcome, `pipeline.cluster_analysis.analyze_family_clustered_pairs` first computes a paired difference within each family and then gives each family equal weight. Its bootstrap resamples whole family summaries, preserving all within-family dependence. It reports a one-sided lower percentile, a two-sided descriptive interval, family-level outcomes, and an exact one-sided sign-test sensitivity. Safety uses the same family resampling unit; any severe candidate effect vetoes a positive claim. Eight through eleven independent families are deliberately returned as inconclusive even if the interval is narrow. The code is not yet wired to a verified complete result-index reader and does not supersede the current v1 preregistration.

The family-cluster bootstrap was selected over row-level bootstrap because rows from one authored topology are not independent population clusters. Wild-cluster methods were considered, but their reported few-cluster behavior and modeling requirements do not justify inserting them into this small paired synthetic design without a design-specific simulation study ([MacKinnon and Webb, 2018](https://doi.org/10.1111/ectj.12107)). Cluster-trial guidance also requires the cluster count and within-cluster dependence to enter design calculations, rather than inflating an independent-row sample count after the fact ([Campbell et al., 2004](https://doi.org/10.1136/bmj.328.7441.702); [Leyrat et al., 2024](https://doi.org/10.1016/j.jeph.2024.202198)).

The 12-family claim guard is an explicit conservative engineering restriction, not a proven universal threshold for percentile cluster bootstrap. The current registry contains only eight family/schema lineages per split; therefore it cannot pass the new analysis guard. The pilot power planner also remains inadequate: it must estimate family-level heterogeneity and plan at an alternative effect strictly above the +0.05 decision margin. Before any data collection or protocol freeze, version the preregistration, add independently authored family definitions, implement the family-level power sensitivity, connect this analysis to schema-validated complete records, and validate operating characteristics by simulation under ties, heterogeneous family effects, missingness and safety vetoes. No pilot or confirmatory use is authorized by this engineering implementation.
