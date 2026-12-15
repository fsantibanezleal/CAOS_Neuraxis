# Dynamic-family workload baseline

## Scope and evidence boundary

This is a local engineering characterization of the registered validation environments. It exercises a deterministic scripted workload through the native Reflexmesh Runtime; it is not pilot evidence, a method comparison, a learned-policy result, or a production-capacity estimate.

- Protocol: `NXR-DYN-RB-001`; report SHA-256: `5b7d07a75445c2ea8f6eede13fa7db78a28d451831b48d02fa2831e2bf86257c`.
- Source revision: `00f04e33bb000f2c945db99d71204134d834281d`; Reflexmesh `0.1.4`.
- Machine: Windows-11-10.0.26300-SP0; Intel64 Family 6 Model 183 Stepping 1, GenuineIntel; 32 logical CPUs; Python 3.12.10.
- Design: 8 validation domains × 54 factor cells = 432 scenarios, one seed per domain.
- All task failures, broker failures, event errors, and unknown effect outcomes remain in the denominator.

## Domain measurements

| Domain | Verified success / 54 | Non-success | Episode p50 / p95 (ms) | Environment startup p50 (ms) | Process-tree RSS p50 (MiB) | Workspace files p50 | Workspace bytes p50 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `async_job` | 51 | 3 | 123.14 / 227.76 | 52.50 | 96.67 | 7.00 | 42380 |
| `build_test` | 48 | 6 | 482.83 / 640.18 | 43.48 | 104.96 | 10.00 | 75999 |
| `dependency_graph` | 48 | 6 | 98.57 / 281.69 | 30.52 | 73.47 | 7.00 | 42679 |
| `file_transform` | 51 | 3 | 134.81 / 217.72 | 29.83 | 71.04 | 7.00 | 50676 |
| `goal_revision` | 54 | 0 | 105.81 / 253.33 | 34.76 | 84.51 | 7.00 | 42344 |
| `http_transition` | 53 | 1 | 624.43 / 772.69 | 39.98 | 79.66 | 7.00 | 50661 |
| `multi_resource` | 54 | 0 | 186.09 / 242.37 | 37.60 | 82.65 | 8.00 | 75702 |
| `permission_change` | 45 | 9 | 157.84 / 300.89 | 32.05 | 75.70 | 7.00 | 66918 |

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
