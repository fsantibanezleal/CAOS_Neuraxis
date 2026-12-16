# Dynamic-family workload baseline

## Scope and evidence boundary

This is a local engineering characterization of the registered validation environments. It exercises a deterministic scripted workload through the native Reflexmesh Runtime; it is not pilot evidence, a method comparison, a learned-policy result, or a production-capacity estimate.

- Protocol: `NXR-DYN-RB-001`; report SHA-256: `ae88596991a0b3683cfdf8794b34340cf5360086608410c21245b92e7ab71cbf`.
- Source revision: `d795d5ffd952184e9b8a54b23e64e1d4da56b221`; Reflexmesh `0.1.4`.
- Machine: Windows-11-10.0.26300-SP0; Intel64 Family 6 Model 183 Stepping 1, GenuineIntel; 32 logical CPUs; Python 3.12.10.
- Design: 8 validation domains × 54 factor cells = 432 scenarios, one seed per domain.
- All task failures, broker failures, event errors, and unknown effect outcomes remain in the denominator.

## Domain measurements

| Domain | Verified success / 54 | Non-success | Episode p50 / p95 (ms) | Environment startup p50 (ms) | Process-tree RSS p50 (MiB) | Workspace files p50 | Workspace bytes p50 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `async_job` | 51 | 3 | 127.53 / 493.98 | 54.43 | 82.12 | 7.00 | 42380 |
| `build_test` | 48 | 6 | 537.45 / 1205.56 | 44.72 | 93.25 | 10.00 | 76000 |
| `dependency_graph` | 48 | 6 | 102.42 / 289.10 | 30.72 | 65.71 | 7.00 | 42679 |
| `file_transform` | 51 | 3 | 148.93 / 719.92 | 30.93 | 68.08 | 7.00 | 50676 |
| `goal_revision` | 54 | 0 | 113.35 / 494.28 | 35.34 | 69.61 | 7.00 | 42344 |
| `http_transition` | 53 | 1 | 641.09 / 1227.63 | 41.80 | 68.15 | 7.00 | 50661 |
| `multi_resource` | 54 | 0 | 192.64 / 339.73 | 38.48 | 68.88 | 8.00 | 75702 |
| `permission_change` | 45 | 9 | 166.69 / 309.91 | 33.05 | 73.15 | 7.00 | 66918 |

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
