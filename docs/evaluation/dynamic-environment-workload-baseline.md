# Dynamic-family workload baseline

## Scope and evidence boundary

This is a local engineering characterization of the registered validation environments. It exercises a deterministic scripted workload through the native Reflexmesh Runtime; it is not pilot evidence, a method comparison, a learned-policy result, or a production-capacity estimate.

- Protocol: `NXR-DYN-RB-001`; report SHA-256: `6f8c6fa3eb28842a443b058d741e12a0f3e9e1f3da5d315c51488c6f3077ce7c`.
- Source revision: `475f317e0354734dcfed8aeb881477ce7c4dc11e`; Reflexmesh `0.1.3`.
- Machine: Windows-11-10.0.26300-SP0; Intel64 Family 6 Model 183 Stepping 1, GenuineIntel; 32 logical CPUs; Python 3.12.10.
- Design: 8 validation domains × 54 factor cells = 432 scenarios, one seed per domain.
- All task failures, broker failures, event errors, and unknown effect outcomes remain in the denominator.

## Domain measurements

| Domain | Verified success / 54 | Non-success | Episode p50 / p95 (ms) | Environment startup p50 (ms) | Process-tree RSS p50 (MiB) | Workspace files p50 | Workspace bytes p50 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `async_job` | 51 | 3 | 138.91 / 239.73 | 55.78 | 104.40 | 7.00 | 50550 |
| `build_test` | 48 | 6 | 804.33 / 1617.57 | 47.79 | 112.07 | 10.00 | 92366 |
| `dependency_graph` | 48 | 6 | 110.03 / 298.47 | 30.45 | 77.29 | 7.00 | 42679 |
| `file_transform` | 51 | 3 | 161.84 / 249.21 | 30.82 | 74.79 | 7.00 | 50676 |
| `goal_revision` | 54 | 0 | 122.45 / 284.53 | 35.07 | 88.19 | 7.00 | 50536 |
| `http_transition` | 53 | 1 | 659.42 / 814.06 | 46.99 | 84.38 | 7.00 | 58806 |
| `multi_resource` | 54 | 0 | 233.29 / 428.29 | 38.29 | 84.07 | 8.00 | 83894 |
| `permission_change` | 45 | 9 | 195.87 / 333.63 | 32.72 | 88.05 | 7.00 | 75110 |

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
