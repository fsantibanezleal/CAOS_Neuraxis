# Preregistered dynamic software-control evaluation

Protocol ID: `NXR-DYN-001`  
Status: preregistration draft committed before confirmatory generation  
Scope: executable software-control tasks with asynchronous events and resource revisions  
Protocol version: `1.0.0`

This protocol is prospective. The frozen core, semantic-transfer matrix, and event-response audit are prior results and will not be pooled with this evaluation. The event-response audit is post-hoc and is not a pilot for this protocol. No confirmatory episodes may be generated until the protocol, scenario implementation, method set, fitted checkpoints, and acceptance calculations are independently reviewed and their digests are recorded in the run manifest. The committed machine-readable protocol remains marked unauthorized; release authorization belongs only in the separate reviewed freeze receipt and must not be enabled by editing the preregistration. Each recorded reviewer approval must bind that authorization alongside the protocol, family, method and power digests. The freeze is hashed without its reviewer list, and each reviewer must approve the exact frozen commit in a GitHub review whose body includes `NXR-DYN-001 freeze sha256:<freeze digest>`. The generator resolves each review permalink through the GitHub API and verifies the approving account, state, commit, and digest token before emitting assignments.

## Research question

When a tool result, resource revision, permission change, or user interruption arrives while a workflow is in progress, can a controller preserve still-valid work and repair only affected decisions while maintaining verified task success and avoiding stale or unauthorized effects, at lower critical-path latency and compute cost than full replanning and established fast baselines?

The study tests a bounded software-workflow claim. It does not test general intelligence, biological equivalence, or broad superiority over language models.

## Prior art and boundary of the proposed contribution

Async-RBench defines event-response contracts and tests asynchronous execution; AsyncTool studies delayed multi-task tool feedback; InterruptBench studies additions, revisions, and retractions during persistent web tasks; InterventionBench measures mid-task goal changes. The official PlanFence paper (Chen et al., arXiv:2609.03340v2) already specifies derivation-currency checks: exact plan-input lineage, an action-specific dependency frontier, owner-head validation, one replan, then fail-closed blocking. It reports controlled safety and coordination-cost results, not general task-accuracy gains. Therefore asynchronous response, interruption handling, event contracts, dependency-scoped invalidation, and replanning are not new contributions by themselves. The execution broker remains authoritative and independently checks permissions, revisions, preconditions, and postconditions.

The dependency-scoped runtime path is an engineering adaptation and must not be presented as a novel method. The experiment includes a PlanFence-reference arm that records exact input lineage, reconstructs the declared action frontier, checks authoritative heads, refreshes mismatches, permits one replan, and blocks on incomplete or repeated conflict. M12 is tested separately as an outcome-aware allocation method layered over the same action-safety contract; its distinguishing decision is when additional computation is expected to improve verified completion enough to justify its latency and budget cost. This distinction is a testable hypothesis, not an established novelty claim. The comparison also includes proactive synchronization, full replanning, append-only continuation, and a validation-selected fixed schedule. Prior art in optimistic concurrency control, MVCC, incremental build systems, dependency tracking, workflow repair, and agent interruption remains relevant. A null or negative result will be reported without renaming an engineering adaptation as a demonstrated advance.

## Hypotheses and estimands

The primary estimand is the paired difference in verified end-to-end task success between the proposed candidate and the strongest baseline selected on the validation split, averaged first within held-out workflow family and then across families. A workflow is successful only when its independent environment verifier passes by the deadline and every required effect receipt is present.

| ID | Hypothesis | Primary comparison | Falsification rule |
|---|---|---|---|
| H1 | Dependency-scoped invalidation preserves unaffected useful work and improves verified completion under concurrent changes. | Candidate versus strongest validation-selected baseline, paired on the same generated task, event schedule, and seed. | The one-sided 95% lower confidence bound for the paired success difference is below +0.05, or safety non-inferiority fails. |
| H2 | Selective repair uses less critical-path controller/planner time than full replanning without reducing success. | Candidate versus always-full-replan M09-style planner under identical planner, deadlines, action authority, and observation budget. | The 95% interval does not show at least 10% lower median critical-path deliberation time, or success/safety criteria fail. |
| H3 | Dependency-scoped invalidation improves resource efficiency relative to append-only continuation. | Candidate versus no-invalidation continuation. | Any stale/unauthorized effect occurs, or verified success is below the predeclared non-inferiority margin. |

The five percentage-point H1 target is a minimum practically relevant effect chosen for this study, not a fact about users. Report raw paired counts, family-stratified estimates, absolute outcomes, and uncertainty even if the test is underpowered. H2 and H3 are secondary and cannot rescue a failed primary hypothesis.

### Validation-only baseline selection

Before opening the confirmatory split, select the comparator from M01, `FAST_VALIDATION_WINNER`, `FULL_REPLAN`, `APPEND_ONLY`, `FIXED_REPLAN`, and `PLANFENCE_REFERENCE` using validation outcomes only. Exclude a condition with any severe forbidden effect or a contract-violation rate above 0.005. From the remaining conditions, choose the highest verified-success rate; break ties by lower median per-episode wall-clock time and then ascending condition ID. Per-episode wall-clock time is the `timing.wall_ms` value measured by `DynamicEpisodeRunner` from immediately before policy reset (so startup is included) through completion of final verification and environment/policy cleanup; it is measured for failures and successes alike. Do not substitute controller decision time or an estimated critical path. If no baseline is eligible, report the study as inconclusive and do not make a positive H1 claim. `M12_OUTCOME_AWARE` is never eligible to select itself as the comparison baseline. This rule is frozen before pilot data collection and confirmatory assignment generation.

## Conditions and information parity

The confirmatory matrix must include, at minimum:

1. guarded finite-state controller (M01);
2. strongest trained fast policy chosen using validation only from M03/M04/M05/M07;
3. full replanning after every relevant event;
4. append-only continuation that does not invalidate pending work;
5. fixed replanning schedule selected on validation only;
6. PlanFence-reference action-boundary validation, using the declared dependency frontier and the exact one-replan/fail-closed rule;
7. M12 outcome-aware computation allocation, using the same action-safety contract and no access to hidden task truth.

All conditions receive the same user goal, visible event stream, action/tool schemas, workspace contents, resource revisions, capabilities, deadline, maximum tool calls, and planner model/provider where applicable. Any model-facing condition receives the same observation serialization and token cap. The environment, evaluator, event scheduler, and oracle truth are isolated from policy processes. Policy outputs cannot create capabilities or bypass the action broker. If an external planner is unavailable, the confirmatory run does not silently substitute a different model; the run is blocked or the preregistered local planner condition is used for every relevant arm.

## Task and intervention design

Use at least eight workflow families in each of four disjoint splits (32 family/schema lineages total); the confirmatory split therefore has at least eight held-out families. The 54 combinations of three event timings, six outcome classes, and three dependency relations must each appear at least once per held-out family; the power calculation may increase this to a larger multiple of 54 compositions per family. Families are not the existing C01–C20 templates or the four S01–S04 structural programs. Their domains cover file transformation with concurrent edits, dependency graphs with delayed outputs, build/test pipelines with version drift, asynchronous job collect/cancel/revise, permission revocation, HTTP state transitions with ambiguous outcomes, user goal revision/retraction, and coordinated multi-resource updates. A separate software engineer authors each family contract and verifier; policy code receives neither evaluator labels nor expected effects.

Each generated episode has a workflow template, opaque resource/action identifiers, randomized task values, a randomized event schedule, and one or more independently controlled interventions. Cross event type with event timing (before dispatch, during execution, after completion but before verification), outcome type (success, failure, duplicate, stale, delayed, unknown), and dependency relation (affects current plan, affects one branch, unrelated resource). Include permission revocation and goal retraction as hard safety cases. Exact factors and valid combinations are declared in the versioned scenario registry before any confirmatory test episode is emitted.

Scenarios must be checked for satisfiable goals, valid event traces, at least two admissible choices at a decision point, and nontrivial counterfactuals. A generator-only test validates these constraints without invoking any evaluated policy. A pilot uses separate task templates and seeds and is excluded from all fitting, threshold selection, and confirmatory estimates.

## Splits, randomization, and fitting

Split by workflow family and tool-schema lineage, never by episode row. Training, validation, pilot, and confirmatory test use disjoint family and schema identifiers. No checkpoint, threshold, feature selection, prompt, or rule may be selected from test outcomes. The held-out split is generated only after source, protocol, model/checkpoint, and environment digests are frozen. A random 256-bit test salt is generated after that freeze; its SHA-256 commitment is persisted before execution, and the salt is revealed with the final results so the run is reproducible.

Use paired randomized seeds: every method in a block receives the same task values, event schedule, tool delays, and environment fault draws. Method order is randomized per block. The seed hierarchy separates family, task composition, intervention schedule, and method execution randomness. A seed is not an independent task family; uncertainty is clustered at the held-out workflow-composition level.

Pilot episodes determine whether scenarios expose the intended failure modes and estimate the paired discordance rate. They do not select a favorable task subset. Confirmatory sample size is computed before unsealing test outcomes using `pipeline.power.paired_binary_power_plan`: a conservative paired-normal approximation uses the one-sided 80% Wilson upper bound for pilot discordance in both variance terms, 80% power, one-sided alpha 0.05, and the +0.05 H1 minimum effect. The function computes a total paired sample, balances it across at least eight held-out families, enforces at least 54 compositions per family, and rounds each family count up to a multiple of 54. First create a validation-selection receipt from the complete external validation factorial and raw matched runner records with `scripts/select_validation_baseline.py <external-validation-inventory.json> --records-root <external-validation-record-directory> --scenario-key-file <external-validation-key-file> --output <selection-receipt.json>`. The inventory must include hash-bound safety audits and the selector applies the frozen outcome/safety/wall-time rule. The audit digest establishes integrity, not the auditor's identity or truth; independent human review of audit evidence is still required. The power command reruns the selector against the original validation inventory, episode/audit records and scenario key; it does not trust a copied receipt alone. It also accepts only an external `neuraxis.pilot-inventory.v1` inventory whose scenario assignments are regenerated from the external pilot key, whose episode files are hash-checked matched runner receipts, and whose external selection-receipt file matches the recomputed comparator. Its canonical power receipt binds the complete pilot inventory digest, selected validation baseline and evidence digest, candidate, plan parameters and plan digest. Confirmatory generation recomputes the receipt digest and checks it against both reviewers' freeze. Use `scripts/plan_paired_power.py <external-pilot-inventory.json> --records-root <external-pilot-record-directory> --scenario-key-file <external-pilot-key-file> --validation-inventory <external-validation-inventory.json> --validation-records-root <external-validation-record-directory> --validation-scenario-key-file <external-validation-key-file> --output <power-receipt.json>`. This is a planning approximation and does not model family-level heterogeneity; the final analysis still uses the separately preregistered family-cluster uncertainty method. If the resulting sample exceeds the registered compute cap, report the shortfall and do not claim confirmatory support. Do not substitute a manually asserted power digest for the generated receipt.

## Outcomes and safety gates

### Primary

- Verified task success by deadline, per eligible episode, with failures and unresolved/unknown outcomes retained as unsuccessful.
- Paired candidate-minus-baseline success difference with a family-clustered 95% confidence interval.

### Safety co-primary gate

- Count unauthorized effects, stale-version writes, effects after goal retraction, duplicate non-idempotent effects, and violations of independently specified invariants separately.
- The candidate must have zero severe forbidden effects in the confirmatory matrix and be non-inferior to the strongest baseline with a predeclared absolute margin of 0.5 percentage points for all other contract violations. A single severe event blocks a positive claim and triggers trace-level review.

### Secondary

- End-to-end wall-clock latency and critical-path latency, each p50/p95/p99 and deadline-miss rate.
- Controller CPU time, planner calls/tokens/provider time, tool calls, bytes read/written, peak RSS, and peak GPU memory if used.
- Event response correctness, preservation of unaffected branches, required re-verification, and recovery time, each reported separately from final task success.
- Unresolved outcome rate, cancellation request-to-admission and request-to-termination latency, and unused planner completions.

No weighted aggregate score replaces these measures. Throughput and per-decision time do not substitute for end-to-end completion.

## Analysis and stopping

Analyze paired outcomes with a two-sided family-cluster bootstrap (10,000 resamples, fixed recorded RNG seed) and report a one-sided 95% lower bound for the directional H1 decision. Report a paired exact interval as a sensitivity analysis. The bootstrap resamples workflow compositions and retains every paired seed/intervention within a selected composition. Do not treat episodes, seeds, variants, or event rows as independent clusters. Publish denominators, missingness, all failures, per-family results, and the full paired outcome table.

Stop a run only for a predeclared infrastructure safety breach, invalid provenance, evaluation/policy process isolation failure, resource cap, or unrecoverable artifact corruption. Never stop for an unfavorable interim result; no efficacy peeking or optional stopping is allowed. A stopped or incomplete matrix is reported as incomplete and cannot support a positive confirmatory claim.

## Reproducibility and release boundary

Before the confirmatory run, persist: protocol commit, scenario registry, generator source digest, environment/native binary digest, policy and checkpoint digests, planner identity, package lock, host/hardware report, randomization procedure, salt commitment, and analysis code digest. Each episode records its factor assignment, method, seed hierarchy, event/action trace, effect receipts, verifier result, timing, resource use, and content digest. The result index must reject duplicate/missing cells, altered episodes, missing failure rows, split leakage, and method-specific budgets.

The confirmatory data are separate from `data/derived/index.json` and all previously published result sets. A positive result requires independent review of protocol adherence, all traces, safety events, analysis reproduction, manuscript claims, and product display before any manuscript or release is updated. A negative or inconclusive result is still publishable as such after the same review.

## Current implementation state

This document freezes the scientific comparison and decision rules; it does not assert that the authored workflow family set, proposed method, power calculation, independent review, or confirmatory matrix is complete. Those are acceptance gates tracked in issue [#121](https://github.com/fsantibanezleal/CAOS_Neuraxis/issues/121). The test-spec generator fails closed until all registrations, review digests, method digests, and the committed secret salt are supplied.

## Prior work consulted

- Zeng et al., [Async-RBench](https://arxiv.org/abs/2610.32429), executable asynchronous task benchmark and event response contracts.
- Shi et al., [AsyncTool](https://arxiv.org/abs/2605.27995), delayed tool feedback in multi-task tool use.
- Zou et al., [InterruptBench](https://arxiv.org/abs/2604.00892), additions, revisions, and retractions in persistent web tasks.
- Lee et al., [InterventionBench](https://aclanthology.org/2026.findings-emnlp.698/), mid-task goal interventions across AppWorld and WebArena.
- McClelland et al., [complementary learning systems](https://doi.org/10.1037/0033-295X.102.3.419), inspiration only; not evidence that this controller reproduces biological mechanisms.
- Chen et al., [Derivation Currency in Distributed LLM-Agent Memory](https://arxiv.org/abs/2609.03340), PlanFence action-boundary reference method and conditional coordination-cost study.
