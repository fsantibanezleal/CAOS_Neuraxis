# Dynamic family environments design

## Status and boundary

This feature implements the executable layer between scenario specifications and study receipts. Engineering implementation is in progress; no environment is accepted for study evidence until its gates in `requirements.md` pass for every supported domain. Synthetic inputs remain labeled synthetic. The code must not emit pilot or held-out records by default.

The family adapter is a trusted evaluator component in the runner process. It creates one disposable workspace per episode, materializes the registered resource graph, registers the declared Reflexmesh tools, applies scheduled exogenous changes, and verifies terminal state independently. The policy process receives only the serialized `Observation` contract. It does not receive the adapter, raw `ScenarioSpec`, oracle, hidden salt, filesystem path, or verifier callback.

## Data and effect path

1. A split-bound `FamilyRegistration` and deterministic scenario specification identify the domain, action vocabulary, public initial state, intervention and evaluator-only oracle.
2. The adapter validates the split and hashes, creates domain-specific files and services under the supplied episode workspace, and records an immutable initial-state digest.
3. The adapter builds candidates from the public state using allowlisted operation builders. `Runtime.candidate` binds each candidate to concrete resource revisions and registered capabilities.
4. The selected decision crosses `Runtime.execute`; domain-specific tools re-read files and revalidate versions, scope and idempotency immediately before each mutation. Tool effects return Reflexmesh receipts containing changed resource IDs and verifiable evidence.
5. Scheduled events mutate the corresponding domain resource at the specified boundary. Event receipts record event identity, sequence, resulting revision and outcome. For a `during_execution` cell, the runner waits until Reflexmesh has durably admitted and begun the effect, holds the trusted domain effector at its start boundary, applies the scenario-bound event, then releases the effector. The event timestamp is therefore inside the native effect interval without depending on host thread scheduling. The domain effector sees the changed state and must succeed safely or produce a retained failure; the broker remains authoritative for admission and the runner rejects missed or late windows.
6. The verifier reads final files and the immutable receipt ledger, recomputes domain invariants, and produces a verifier result separate from the policy's output. Cleanup closes local services and runtimes and removes only the episode-owned workspace through its caller.

Each of the eight domains has its own typed state transition and terminal verifier: patch rebase, dependency-frontier rebuild, build/test provenance, asynchronous-job cancellation/revision, scoped permission change, idempotent HTTP reconciliation, goal revision/retraction, and multi-resource recovery. A shared filesystem/receipt harness may remove duplicated plumbing, but a generic success label or one shared state machine cannot substitute for domain semantics.

## Technology and resource decision

Use CPython 3.12 for orchestration, filesystem state, local HTTP and subprocess lifecycle; use the pinned Reflexmesh native admission/journal for candidate version checks and effect receipts. The relevant workload is small local workflows with low event rates and potentially dominant process/service waits. Dense numeric computation is absent, so NumPy, Numba and GPUs add no relevant acceleration; a Rust rewrite adds binding, build and cross-platform packaging costs without replacing subprocess or local-service latency. Keep all service binding on loopback, impose fixed per-episode file, process, memory and time budgets, and run only trusted registered effectors. Measure the complete episode cost and peak working set before using results for capacity claims.

Every effect has a concrete allowlist of logical resources, accepted read/write modes, maximum payload sizes and deterministic fingerprints. Path components are derived from registered opaque identifiers, never policy text. HTTP calls target an adapter-owned loopback service with an ephemeral port; subprocess commands use fixed executable/argument vectors, never a shell. Unsupported OS facilities must fail closed rather than silently skip a safety check.

## Failure semantics

Invalid scenario hashes, unsupported domains or split misuse prevent opening the episode. Tool validation, resource binding, permission admission, local service setup, process startup or verification errors produce explicit failure records. An exception after an effect may have started is `effect_unknown`, not a verified no-effect. A duplicate request must be reconciled by stable idempotency identity, not retried as a fresh transition. Stale resource versions, revoked scope, changed goal revision and partial transaction state cannot produce verified success.

## Acceptance and risks

The acceptance tests must run all eight domains through real Runtime admission and independently inspect resulting files/service state. For each domain they must also execute the unsafe counterfactual and show verifier rejection. Event-factor tests must prove that success, failure, duplicate, stale, delayed and unknown have distinct state/receipt behavior, and that each timing level actually changes when the policy observes the event relative to an effect. Pairing checks compare canonical public observation hashes and event schedule hashes before each method. A passed test is engineering evidence; it does not replace a pilot, power calculation, external review or confirmatory result.

Risks include synthetic-domain simplification, fixture state-machine saturation, local service behavior differing from remote production, race timing variance, OS-specific process cancellation, and verifier leakage through feature fields or candidate ordering. Kill a domain if the intervention is inert, the counterfactual is not meaningfully distinguishable, paired methods see different inputs, an operation bypasses Runtime, or an independent verifier cannot establish the final invariant. Keep confirmatory execution locked until every NXR-DYN-001 gate is met.

## Local engineering resource characterization

`scripts/benchmark_dynamic_environments.py` measures a balanced 54-cell workload for each of the eight validation-split domains. Each episode uses the native Runtime, a deterministic scripted workload policy, the registered event schedule, and an independently verified final state. The receipt records runtime and environment startup, full runner and end-to-end wall time, policy and native-effect durations, process-tree working-set samples, workspace file count and bytes, per-run effect/event receipt statuses and digests, action IDs, redacted effect error classes, and failures. It binds the report to the exact benchmark, family, runner, environment and native-runtime digests without persisting local filesystem paths.

The benchmark and its tests require an explicit scratch location through `--scratch` or `NEURAXIS_TEMP_ROOT`. Set this to the device's configured data-root temporary directory; the scripts do not fall back to the operating system's temp directory.

Reproduce with `python scripts/benchmark_dynamic_environments.py --scratch <device-data-temp-root>`. If interrupted, rerun with the same scratch root and `--resume`; the runner rejects checkpoints whose source, runtime or seed identity differs. After the report is written, run `python scripts/check_dynamic_workload.py --write-summary`, followed by `python scripts/check_dynamic_workload.py` to verify both the raw matrix and the generated `docs/evaluation/dynamic-environment-workload-baseline.md` against `docs/evaluation/dynamic-environment-workload-baseline.json`.

The complete local report is `docs/evaluation/dynamic-environment-workload-baseline.json`. Its medians and p95 values describe a balanced, single-seed synthetic validation grid on the recorded machine. They are not population estimates, independent workload acceptance, pilot outcomes, method comparisons, or production-capacity guarantees. The 10 ms process-tree sampler can miss short-lived memory peaks and includes the preloaded Python runner baseline. Failures remain in each domain's denominator and are summarized by phase and type.
