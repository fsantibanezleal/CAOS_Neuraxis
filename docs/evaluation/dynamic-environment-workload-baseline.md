# Dynamic-family workload baseline

## Scope and evidence boundary

This is a local engineering characterization of the registered validation environments. It exercises a deterministic scripted workload through the native Reflexmesh Runtime; it is not pilot evidence, a method comparison, a learned-policy result, or a production-capacity estimate.

- Protocol: `NXR-DYN-RB-001`; report SHA-256: `e45a5bf6192fbc51baec3519de49bbb61cd0485750f2483291e1ff6ba66320d0`.
- Source revision: `174f588d6e80dd05a1209945e269af97b4560d5e`; Reflexmesh `0.1.4`.
- Machine: Windows-11-10.0.26300-SP0; Intel64 Family 6 Model 183 Stepping 1, GenuineIntel; 32 logical CPUs; Python 3.12.10.
- Design: 8 validation domains × 54 factor cells = 432 scenarios, one seed per domain.
- All task failures, broker failures, event errors, and unknown effect outcomes remain in the denominator.

## Domain measurements

| Domain | Verified success / 54 | Non-success | Episode p50 / p95 (ms) | Environment startup p50 (ms) | Process-tree RSS p50 (MiB) | Workspace files p50 | Workspace bytes p50 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `async_job` | 51 | 3 | 174.61 / 269.62 | 74.18 | 122.87 | 7.00 | 42380 |
| `build_test` | 48 | 6 | 611.27 / 917.32 | 69.89 | 121.86 | 10.00 | 75970 |
| `dependency_graph` | 48 | 6 | 142.26 / 345.41 | 47.94 | 82.37 | 7.00 | 42679 |
| `file_transform` | 51 | 3 | 194.92 / 292.37 | 48.07 | 79.43 | 7.00 | 50676 |
| `goal_revision` | 54 | 0 | 164.81 / 329.92 | 55.86 | 97.10 | 7.00 | 42344 |
| `http_transition` | 53 | 1 | 687.68 / 832.46 | 64.43 | 92.07 | 7.00 | 50661 |
| `multi_resource` | 54 | 0 | 285.91 / 458.45 | 62.82 | 91.79 | 8.00 | 75702 |
| `permission_change` | 45 | 9 | 223.11 / 412.34 | 51.19 | 96.45 | 7.00 | 66918 |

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
