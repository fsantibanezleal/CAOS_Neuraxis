# Dynamic-family workload baseline

## Scope and evidence boundary

This is a local engineering characterization of the registered validation environments. It exercises a deterministic scripted workload through the native Reflexmesh Runtime; it is not pilot evidence, a method comparison, a learned-policy result, or a production-capacity estimate.

- Protocol: `NXR-DYN-RB-001`; report SHA-256: `145aea17a041aa8237b5b0232b3bf00e110a2787d2a76ccfe1c78060537425d7`.
- Source revision: `ccda8aba9a9bc0ee1be646fe8b6963459770cc0c`; Reflexmesh `0.1.3`.
- Machine: Windows-11-10.0.26300-SP0; Intel64 Family 6 Model 183 Stepping 1, GenuineIntel; 32 logical CPUs; Python 3.12.10.
- Design: 8 validation domains × 54 factor cells = 432 scenarios, one seed per domain.
- All task failures, broker failures, event errors, and unknown effect outcomes remain in the denominator.

## Domain measurements

| Domain | Verified success / 54 | Non-success | Episode p50 / p95 (ms) | Environment startup p50 (ms) | Process-tree RSS p50 (MiB) | Workspace files p50 | Workspace bytes p50 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `async_job` | 45 | 9 | 696.32 / 2179.88 | 230.94 | 109.82 | 7.00 | 50550 |
| `build_test` | 37 | 17 | 7583.01 / 13131.61 | 153.02 | 113.76 | 10.00 | 92366 |
| `dependency_graph` | 42 | 12 | 565.23 / 1606.85 | 66.15 | 77.70 | 7.00 | 42679 |
| `file_transform` | 45 | 9 | 941.42 / 1950.64 | 44.01 | 75.54 | 7.00 | 50676 |
| `goal_revision` | 47 | 7 | 426.42 / 5241.65 | 43.93 | 91.01 | 7.00 | 50536 |
| `http_transition` | 45 | 9 | 1238.12 / 2863.17 | 190.79 | 86.27 | 7.00 | 58806 |
| `multi_resource` | 50 | 4 | 1188.61 / 3394.88 | 75.01 | 86.45 | 8.00 | 83847 |
| `permission_change` | 42 | 12 | 1150.88 / 2345.49 | 45.24 | 90.75 | 7.00 | 75110 |

## Retained failure inventory

| Failure class | Count |
| --- | ---: |
| `broker:ValueError` | 5 |
| `event:PermissionError` | 1 |
| `schedule:EventOrderDrift` | 43 |
| `verification:effect_effect_unknown` | 9 |
| `verification:verified_failure` | 21 |

Effect exception classes are redacted to action and type:

| Action and exception | Count |
| --- | ---: |
| `rebuild:TimeoutExpired` | 5 |
| `run_tests:TimeoutExpired` | 4 |

## Measurement limits

- Polling can miss short-lived process memory spikes between samples.
- Process-tree RSS includes the preloaded Python runner baseline and is not incremental environment-only memory.
- Percentiles summarize this balanced, single-seed validation grid; they are not population estimates.
- Host-level contention is uncontrolled and is not measured; concurrent workstation activity can affect latency.
- Synthetic validation-family workloads do not establish external workload acceptance or production capacity.
- Latency and memory values describe this machine and run only; do not use them as cross-platform guarantees or to compare controllers.
- Receipt hashes commit to the complete underlying effect/event records; the report exports statuses and redacted failure classes without host paths or raw error messages.
