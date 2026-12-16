# Dynamic-family workload baseline

## Scope and evidence boundary

This is a local engineering characterization of the registered validation environments. It exercises a deterministic scripted workload through the native Reflexmesh Runtime; it is not pilot evidence, a method comparison, a learned-policy result, or a production-capacity estimate.

- Protocol: `NXR-DYN-RB-001`; report SHA-256: `54720bf3ca0a52a55fd26f98def5e10d9c2d162e63739ee23df2b1e010d1aa23`.
- Source revision: `27d642d429ba0a0f4e2063d37f3199d07a7b2955`; Reflexmesh `0.1.5`.
- Machine: Windows-11-10.0.26300-SP0; Intel64 Family 6 Model 183 Stepping 1, GenuineIntel; 32 logical CPUs; Python 3.12.10.
- Design: 8 validation domains × 54 factor cells = 432 scenarios, one seed per domain.
- All task failures, broker failures, event errors, and unknown effect outcomes remain in the denominator.

## Domain measurements

| Domain | Verified success / 54 | Non-success | Episode p50 / p95 (ms) | Environment startup p50 (ms) | Process-tree RSS p50 (MiB) | Workspace files p50 | Workspace bytes p50 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `async_job` | 51 | 3 | 119.83 / 279.99 | 55.26 | 117.47 | 7.00 | 42380 |
| `build_test` | 48 | 6 | 468.29 / 605.40 | 33.60 | 107.02 | 10.00 | 76006 |
| `dependency_graph` | 48 | 6 | 80.81 / 258.54 | 20.31 | 78.88 | 7.00 | 42679 |
| `file_transform` | 51 | 3 | 122.22 / 244.79 | 20.62 | 76.43 | 7.00 | 50676 |
| `goal_revision` | 54 | 0 | 90.82 / 282.80 | 24.47 | 93.96 | 7.00 | 42344 |
| `http_transition` | 53 | 1 | 622.13 / 781.38 | 30.68 | 88.85 | 7.00 | 50661 |
| `multi_resource` | 54 | 0 | 180.81 / 337.18 | 26.71 | 88.55 | 8.00 | 75702 |
| `permission_change` | 45 | 9 | 155.02 / 375.18 | 22.76 | 93.60 | 7.00 | 66918 |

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
