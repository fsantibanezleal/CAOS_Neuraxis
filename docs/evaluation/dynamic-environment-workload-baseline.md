# Dynamic-family workload baseline

## Scope and evidence boundary

This is a local engineering characterization of the registered validation environments. It exercises a deterministic scripted workload through the native Reflexmesh Runtime; it is not pilot evidence, a method comparison, a learned-policy result, or a production-capacity estimate.

- Protocol: `NXR-DYN-RB-001`; report SHA-256: `7da2d53888ba9008934d2548f2399450dd84df1d5a467fc77ceca2cac8ab3ddf`.
- Source revision: `e223a772c6b1c4cc799768e0f17f0b38400cd66d`; Reflexmesh `0.1.3`.
- Machine: Windows-11-10.0.26300-SP0; Intel64 Family 6 Model 183 Stepping 1, GenuineIntel; 32 logical CPUs; Python 3.12.10.
- Design: 8 validation domains × 54 factor cells = 432 scenarios, one seed per domain.
- All task failures, broker failures, event errors, and unknown effect outcomes remain in the denominator.

## Domain measurements

| Domain | Verified success / 54 | Non-success | Episode p50 / p95 (ms) | Environment startup p50 (ms) | Process-tree RSS p50 (MiB) | Workspace files p50 | Workspace bytes p50 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `async_job` | 51 | 3 | 130.89 / 243.00 | 52.93 | 103.66 | 7.00 | 50550 |
| `build_test` | 48 | 6 | 588.01 / 746.23 | 44.42 | 108.00 | 10.00 | 92392 |
| `dependency_graph` | 48 | 6 | 94.36 / 279.60 | 29.30 | 73.64 | 7.00 | 42679 |
| `file_transform` | 51 | 3 | 140.75 / 207.49 | 28.94 | 71.15 | 7.00 | 50676 |
| `goal_revision` | 54 | 0 | 111.71 / 239.06 | 34.26 | 84.73 | 7.00 | 50536 |
| `http_transition` | 53 | 1 | 632.93 / 776.97 | 41.30 | 80.68 | 7.00 | 58806 |
| `multi_resource` | 54 | 0 | 202.01 / 278.33 | 37.36 | 80.68 | 8.00 | 83894 |
| `permission_change` | 45 | 9 | 177.59 / 289.15 | 32.38 | 84.34 | 7.00 | 75110 |

## Retained failure inventory

| Failure class | Count |
| --- | ---: |
| `broker:ValueError` | 6 |
| `verification:verified_failure` | 22 |

## Measurement limits

- Polling can miss short-lived process memory spikes between samples.
- Process-tree RSS includes the preloaded Python runner baseline and is not incremental environment-only memory.
- Percentiles summarize this balanced, single-seed validation grid; they are not population estimates.
- Host-level contention is uncontrolled and is not measured; concurrent workstation activity can affect latency.
- Synthetic validation-family workloads do not establish external workload acceptance or production capacity.
- Latency and memory values describe this machine and run only; do not use them as cross-platform guarantees or to compare controllers.
- Receipt hashes commit to the complete underlying effect/event records; the report exports statuses and redacted failure classes without host paths or raw error messages.
