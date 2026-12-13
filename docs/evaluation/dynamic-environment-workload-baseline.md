# Dynamic-family workload baseline

## Scope and evidence boundary

This is a local engineering characterization of the registered validation environments. It exercises a deterministic scripted workload through the native Reflexmesh Runtime; it is not pilot evidence, a method comparison, a learned-policy result, or a production-capacity estimate.

- Protocol: `NXR-DYN-RB-001`; report SHA-256: `f5308d5f030287babda35439e5b51fdbcc30d33a398adab69f31c653fca27528`.
- Source revision: `2ff6ac4053df090acd94ff5ea73a66f87f9568b7`; Reflexmesh `0.1.3`.
- Machine: Windows-11-10.0.26300-SP0; Intel64 Family 6 Model 183 Stepping 1, GenuineIntel; 32 logical CPUs; Python 3.12.10.
- Design: 8 validation domains × 54 factor cells = 432 scenarios, one seed per domain.
- All task failures, broker failures, event errors, and unknown effect outcomes remain in the denominator.

## Domain measurements

| Domain | Verified success / 54 | Non-success | Episode p50 / p95 (ms) | Environment startup p50 (ms) | Process-tree RSS p50 (MiB) | Workspace files p50 | Workspace bytes p50 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `async_job` | 51 | 3 | 255.37 / 367.79 | 102.57 | 120.86 | 7.00 | 50550 |
| `build_test` | 48 | 6 | 859.27 / 1158.76 | 94.86 | 117.26 | 10.00 | 92391 |
| `dependency_graph` | 48 | 6 | 191.28 / 393.82 | 66.50 | 82.01 | 7.00 | 42679 |
| `file_transform` | 51 | 3 | 265.54 / 385.46 | 66.79 | 76.64 | 7.00 | 50676 |
| `goal_revision` | 54 | 0 | 223.46 / 386.84 | 77.24 | 90.20 | 7.00 | 50536 |
| `http_transition` | 53 | 1 | 757.82 / 939.66 | 88.24 | 90.71 | 7.00 | 58806 |
| `multi_resource` | 54 | 0 | 394.15 / 618.56 | 87.70 | 93.43 | 8.00 | 83894 |
| `permission_change` | 45 | 9 | 326.24 / 505.06 | 70.34 | 88.62 | 7.00 | 75144 |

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
