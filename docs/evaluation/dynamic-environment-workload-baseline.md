# Dynamic-family workload baseline

## Scope and evidence boundary

This is a local engineering characterization of the registered validation environments. It exercises a deterministic scripted workload through the native Reflexmesh Runtime; it is not pilot evidence, a method comparison, a learned-policy result, or a production-capacity estimate.

- Protocol: `NXR-DYN-RB-001`; report SHA-256: `4c8dcad5ea922ca76bdb28d6a8d691bd6be9dd718f9db81639c5b036919b6643`.
- Source revision: `5206e6e31670a66fc7fddbd860f89aae235668eb`; Reflexmesh `0.1.4`.
- Machine: Windows-11-10.0.26300-SP0; Intel64 Family 6 Model 183 Stepping 1, GenuineIntel; 32 logical CPUs; Python 3.12.10.
- Design: 8 validation domains × 54 factor cells = 432 scenarios, one seed per domain.
- All task failures, broker failures, event errors, and unknown effect outcomes remain in the denominator.

## Domain measurements

| Domain | Verified success / 54 | Non-success | Episode p50 / p95 (ms) | Environment startup p50 (ms) | Process-tree RSS p50 (MiB) | Workspace files p50 | Workspace bytes p50 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `async_job` | 51 | 3 | 119.15 / 212.84 | 51.54 | 112.48 | 7.00 | 42380 |
| `build_test` | 48 | 6 | 468.11 / 539.11 | 43.43 | 116.30 | 10.00 | 75980 |
| `dependency_graph` | 48 | 6 | 94.29 / 271.37 | 29.67 | 78.49 | 7.00 | 42679 |
| `file_transform` | 51 | 3 | 132.75 / 210.91 | 29.55 | 76.27 | 7.00 | 50676 |
| `goal_revision` | 54 | 0 | 104.90 / 239.44 | 33.72 | 92.08 | 7.00 | 42344 |
| `http_transition` | 53 | 1 | 626.07 / 770.40 | 39.39 | 87.44 | 7.00 | 50661 |
| `multi_resource` | 54 | 0 | 180.09 / 234.20 | 36.80 | 87.36 | 8.00 | 75702 |
| `permission_change` | 45 | 9 | 151.06 / 297.51 | 31.06 | 91.83 | 7.00 | 66918 |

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
