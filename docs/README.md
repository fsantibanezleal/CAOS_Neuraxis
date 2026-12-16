# Neuraxis documentation

Use [matched investigations and fresh local execution](workbench/investigations.md) to compare semantic decisions and actual file effects.

Read the [corrected scientific results](evaluation/corrected-results.md) for the full comparison and negative findings, and the [software design](design/SDD.md) for contracts and requirement gates.

The prospective dynamic-control study is specified in [protocol NXR-DYN-001](evaluation/preregistered-dynamic-control-v1.md), with its machine-checked decision rules in [`dynamic-control-v1.json`](evaluation/preregistration/dynamic-control-v1.json). The pilot-only paired power planner and its receipt format are documented in that protocol and implemented by `scripts/plan_paired_power.py`. The study remains blocked from confirmatory generation until its authored scenarios, executable environment, methods, independent reviews, and source digests pass their gates.

The [benchmark adequacy audit](evaluation/benchmark-adequacy.md) exposes the frozen core's state-machine ceiling and seed-invariant outcomes. The [event-response audit](evaluation/event-response-audit.md) scores action choice, event invariants and final goal verification separately across six frozen cases; the Benchmark page displays those source-bound counts apart from the core results.

Use [operational tasks](workbench/operations.md) for the default real-file workflows and [the rebuild research](research/06-operational-rebuild.md) for their evidence boundaries.

Start with [architecture](architecture.md) to understand the authority, learned state and asynchronous planning boundaries. [Guides](guides.md) cover local execution and reproduction. [Frameworks](frameworks.md) identifies each distinct scientific method; [cases](cases.md) defines actual effect truth and controlled fault variants.

The [research dossiers](research/README.md) preserve the initial primary-source review and its evidence labels. Their historical research-only status describes that review pass. Current software behavior is documented in the architecture and code, while measured results live in the canonical artifact index with source/model/split hashes. A paper claim, implemented algorithm and reproduced experiment are distinct records.

The interface has an executive Introduction, a dedicated `/app` operations workbench, and direct Methodology, Implementation, Experiments and Benchmark routes. The shared shell lists all six routes. Content is bilingual and supports light/dark themes. It displays execution lane, raw decision evidence, calibration targets, unresolved outcomes, workload limitations and source citations. See the workbench and theory subdirectories for their linked explanations.

The reusable engine's [runtime documentation](https://github.com/fsantibanezleal/reflexmesh/blob/main/docs/runtime.md) is authoritative for registered-tool contracts, native admission and recovery semantics.

The current shell and template baselines, their product-specific adoption, and release verification boundaries are recorded in [release verification](release-verification.md), [the software design](design/SDD.md), and the repository [changelog](../CHANGELOG.md).

The product-template implementation adds a [versioned contract catalog](contracts/catalog.md), generated [readiness report](../data/derived/readiness.json), and a detailed [architecture wiki](architecture/README.md). The [notebook guide](guides/09-reproduce-notebooks.md) explains how to rebuild, validate and run the bilingual source-bound analysis notebooks; the [continuous validation guide](guides/10_continuous-validation.md) explains how hosted and local gates are selected. Each adopted feature records its product-specific gate in its `validation.md` file.
