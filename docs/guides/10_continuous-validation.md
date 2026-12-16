# Guide: continuous validation

Neuraxis keeps the complete product checks close to changes that need them. Hosted gates validate persisted content and research evidence, source/runtime behavior, and the frontend. A change does not require unrelated dependencies or builds, but an uncertain change always receives the complete develop gate set.

## Hosted lanes

The develop workflow classifies the files in the push against its previous commit. The path map is implemented in `scripts/ci_scope.py` and the corresponding checks are in `.github/workflows/ci.yml`.

| Change | Hosted checks | Skipped work |
| --- | --- | --- |
| `docs/`, `manuscripts/`, `notebooks/`, or root README/contributor/changelog files | Manuscript and notebook structure/depth, contracts, readiness, product documentation, canonical artifact integrity, research summaries, and changed-file content/residue scans | Node installation/build and runtime-operation checks |
| `frontend/` only | Shell/web and SVG baselines, changed-file content/residue scans, frontend formatting, and production build | Python operation-runtime and research gates |
| Application/data/source code, workflows, dependency files, design/SDD files, or any unclassified path | The complete develop set, including repository guards and the frontend build | Training, data bakes, and product test suites |
| Manual run or a missing, empty, malformed, or unavailable base diff | The complete develop set | Training, data bakes, and product test suites |

The path classifier is fail-closed. A new path is full-scope until it is explicitly mapped and covered. Design and SDD edits use the full lane because the SDD gate also validates the installed shared-shell schema. The web and SVG baselines read installed shell files, so they run in the full and frontend lanes; SVG changes outside the frontend use the full lane. A content lane installs the pinned `jsonschema` validator; it does not install the application runtime or Node toolchain.

Changed-file scans still check the repository-wide template sentinel, minimum tree size, and every content allow-list entry. They scan every changed current file for forbidden template material and characters. Full or manual runs with no trustworthy path list scan all tracked content.

## Local validation and release

Run the source gate locally before promoting a task branch:

```sh
python scripts/check_product_gates.py --scope source
```

When notebook source or a release changes, rebuild and execute the notebooks in fresh kernels, then inspect the rendered outputs:

```sh
python scripts/build_notebooks.py
python scripts/check_notebooks.py
python scripts/run_notebooks.py
```

The develop workflow does not run the product test suite, model fitting, dataset collection, or artifact bakes. Those checks and experiments stay in the local release gate, where their environment, duration, and generated data can be controlled. Main remains the release boundary: the full audited static release workflow builds and hashes the product archive after a release-ready promotion.

## Reading a CI result

Check the `Select change-relevant gates` step first. It prints the selected lane and the number of paths classified. The job steps then show which dependencies and gates ran. A full lane on a content-only change usually means the push also changed a workflow, script, dependency, design/SDD file, or an unclassified path. Do not change the map just to make the run smaller; first identify and add an accurate input-to-gate mapping, a fail-closed classifier test, and a local validation for the narrower lane.

To inspect a known local commit range before pushing, run `python scripts/ci_scope.py --base <previous-develop-sha> --head HEAD`. This reports the selected gates and scan scope without running them. If the base commit is missing or the range is empty, the classifier reports full validation.
