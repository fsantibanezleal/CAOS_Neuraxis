# Release and reproduction verification

Public app: https://neuraxis.ml.fasl-work.com/

Current release baseline: Neuraxis 0.02.031 adopts `CAOS_PRODUCT_TEMPLATE` 0.15.017 and the exact `@fasl-work/caos-app-shell` 0.26.4 pin recorded in `.template-version` and `frontend/package-lock.json`. The [0.02.031 release receipt](validation/0.02.031/release.json) records the promoted source, hosted checks, archive digest, and live verification. The previous full qualification receipts are [0.02.030](validation/0.02.030/release.json) and [0.02.028](validation/0.02.028/release.json). Historical sections below retain the package and template versions that applied at each release. The GitHub repository is public and the app identifies its Apache-2.0 license.

Reusable package: https://pypi.org/project/reflexmesh/0.1.5/

## Hosted CI versus release qualification

The hosted `Neuraxis CI` workflow runs on pushes to `develop` and `main` (or manual dispatch), with a ten-minute job timeout. It checks the CI budget, version coherence, base integrity, template residue, static notebook structure, and README areas. On `develop`, it installs frontend dependencies and runs formatting and the production build only when frontend files changed. Hosted CI does not execute notebooks, fit models, bake or benchmark episodes, run product test suites, or perform browser and release qualification. The main branch has a separate audited static-release build.

Before promoting a task branch, run `python scripts/check_product_gates.py --scope source` for repository, artifact, research, notebook, and Python evidence; run `python scripts/check_product_gates.py --scope frontend` when the frontend changes. Before a deployment-ready `develop` to `main` promotion, run the complete `release` scope against the intended QA origin, inspect its receipts, then use the audited main release workflow and verify the exact deployed manifest and live app. Scientific checks are local pre-promotion evidence. The static release workflow only builds and packages the already-qualified frontend; it does not repeat manuscript, notebook, research, or Python test suites in CI/CD.

The package's [0.1.1 release](https://github.com/fsantibanezleal/reflexmesh/releases/tag/v0.01.001) adds audited benchmark adequacy and a separate semantic-transfer/routing study. The historical model checkpoints remain versioned with [0.1.0](https://github.com/fsantibanezleal/reflexmesh/releases/tag/v0.01.000). The app's /release.json records the deployed commit and file digests. /data/index.json contains all 14,400 canonical core references; /data/research.json reports the frozen structural transfer, ablations, routing and upstream subsets. /data/semantic-transfer/ contains the separate 1,536-trace study.

For a base installation:

```sh
python -m pip install reflexmesh==0.1.5
```

For the full local learned workbench, use this repository's setup script and requirements-api.txt. Actual tools remain local and require a session token and explicit workspace registration. No token is needed for public canonical replay, and the public /api path is disabled.

Run browser checks from frontend after building. `npm run gate` runs the installed shell gate against the built nginx-style SPA; it verifies the named Neuraxis app and writes captures outside the repo (override the location with `NEURAXIS_GATE_OUTPUT`). `verify-browser.mjs`, `verify-content.mjs` and `verify-evidence.mjs` accept `NEURAXIS_QA_URL`; set it to the intended live HTTPS origin and retain the returned report's target. Native checks use the disposable loopback qa-server.py and its generated qa/.native-token. Run verify-workspace.mjs before verify-recovery.mjs on a fresh disposable workspace. Set NEURAXIS_QA_MOBILE=1 for a narrow-screen actual recovery flow; verify-mobile.mjs also checks all control tabs, focus return and field access in both languages/themes. QA tokens and temporary user effects must stay outside version control.

For 0.02.006, hosted develop CI [36383755892](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/36383755892), main CI [36383873143](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/36383873143), and the audited static build [36383873065](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/36383873065) succeeded. The deployed static and native commit is `8fd4c3f1a95632f56f9c0940f94541930a8513dd`; the [release receipt](validation/0.02.006/release.json) records HTTPS checks and the explicit limits of those checks. Historical billing failures do not describe this release.


Layout regression checks: `node verify-layout.mjs` performs actual route navigation,
wheel scrolling, Ctrl+End, touch swipes and final-source focus at six screen sizes,
in EN/ES and light/dark themes. `node verify-content.mjs` checks all scientific sections
at desktop and phone widths, including pointer hit testing on visible fragments of
wrapped source links. Reading-page height must grow with its content; document-height
equality is only appropriate for the desktop workbench. The public live checks use
`NEURAXIS_QA_URL=https://neuraxis.ml.fasl-work.com` and run against the promoted archive.

## 0.02.013 candidate

Candidate release adopts CAOS App Shell 0.19.5 and CAOS Product Template 0.12.000. It rebuilds all 36 bilingual notebooks against the measured method, prose, figure and computed-answer bar; adds executable Reflexmesh entrypoint declarations and schema validation; and records exact Python and frontend dependencies in the SDD technology matrix. Deployment and user design acceptance remain separate evidence in the release receipt.


## 0.02.014 candidate

Adopts CAOS App Shell 0.19.6 and CAOS Product Template 0.13.001. Adds the mandatory three-tier method map, bilingual level-4 BS-1 lessons, manuscript declaration and CI validation, contract metadata version 1.1.0, and a compiled and published technical report, version DOI 10.5281/zenodo.23765414 and concept DOI 10.5281/zenodo.23765413. The complete source and notebook gates pass; static/native deployment and live verification remain separate release evidence.

## 0.02.015 deployed baseline

Corrected the task workbench readiness contract by declaring and displaying its registered fixture load until verified task inputs and graph nodes arrived.

## 0.02.016 deployed release

Corrects notebook curriculum quality and reproducibility: English and Spanish indexes now agree with the level-4 BS-1 lesson and its falsifiable proposal status; Spanish lesson code comments and user-visible output are localized; repeated generated scope prose is removed; and transfer notebook rebuilding preserves its complete hash-bound analysis without duplicate cells. All 38 notebooks were fresh-kernel executed and reviewed against the ten-point notebook bar. The [source-bound release receipt](validation/0.02.016/release.json) records the exact `v0.02.016` source `83b696400c12e286e0e7115e303e72637aadb813`, matching static/native deployments, CI, notebook review, and live verification. Static and native services both report version 0.02.016; the static manifest covers 16,067 files, 19 live hashes and five routes. Live browser checks passed 975 shared-shell states and 296 scientific content checks; two bounded native runs verified receipts, exports, isolation and cleanup. Scientific methods, data, and results are unchanged, so the technical report remains at 0.02.014.
## 0.02.018 deployed release

This release adopts CAOS App Shell 0.19.9 and CAOS Product Template 0.14.000. It completes the bilingual notebook rebuild and validates the app, action workbench, evidence catalog, and manuscripts. The [release receipt](validation/0.02.018/release.json) records the source commit, CI, artifact hashes, live checks, manuscript versions, and deployment evidence. The published [GitHub release](https://github.com/fsantibanezleal/CAOS_Neuraxis/releases/tag/v0.02.018) and deployed site are both tied to commit `4a3c79f7e16b82c9712fc0f2581a274bf8639aa3`.

All 38 bilingual notebooks executed in fresh kernels; Python tests passed (4 skipped), frontend tests passed (34), formatting, production build, and source/research gates passed. Hosted main CI and the audited static release build passed. Live verification passed 975 shell states (157 captures, zero failures or waivers), 296 scientific content checks, 84 route/theme/language/viewport combinations, and 240 canonical evidence-view states. The live release manifest reports 16,067 files; 19 file digests and five direct routes were verified. Two production workbench runs verified native receipts, exports, cross-session isolation, and cleanup. The public API remains disabled.

The measured findings are unchanged: M12 solved 1,160/1,200 core episodes; M01 solved 1,200/1,200; on the 24-episode transfer comparison M04 solved 24/24 and M12 solved 21/24; all four ablations matched M12's success count; and the fitted gate selected never-defer. The evidence does not support a learned-superiority claim.

At the 0.02.018 source release, the latest Zenodo records were the technical report, version 0.02.018 ([10.5281/zenodo.23821075](https://doi.org/10.5281/zenodo.23821075)), and the research manuscript, version 0.02 ([10.5281/zenodo.23821087](https://doi.org/10.5281/zenodo.23821087)).

## 0.02.019 deployed release

This release adopts CAOS Product Template 0.14.001 and corrects clipped labels in the architecture maps. Its browser gate now measures only rendered SVG text, avoiding false failures from hidden zero-sized diagrams. The [source-bound release receipt](validation/0.02.019/release.json) records the exact deployed source commit `c80071ff1dfa7e661ff0655aa1e1162a885f71ad`, CI, archive digests, live checks, and manuscript versions. The [GitHub release](https://github.com/fsantibanezleal/CAOS_Neuraxis/releases/tag/v0.02.019) and the static site and bounded operations service are tied to that commit.

Hosted [Neuraxis CI](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/41217901058) and the [audited static build](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/41217901057) passed. The deployed static manifest contains 16,067 files; 19 file hashes and five routes were verified. The live shell gate passed 975 states with 157 captures, zero failures, and zero waivers. Live checks also passed 296 scientific-content checks, 84 route/theme/language combinations, 240 canonical evidence states, and 40 architecture combinations. Two live operations runs verified nine native receipts each, exports, cross-session isolation, deletion, and the disabled public `/api` route.

The Zenodo technical report was subsequently updated to version 0.02.019 ([10.5281/zenodo.23843751](https://doi.org/10.5281/zenodo.23843751)) to add the operational workbench implementation and cite the current M12 paper. The M12 manuscript remains version 0.02 ([10.5281/zenodo.23821087](https://doi.org/10.5281/zenodo.23821087)). No research method, data source, benchmark outcome, or conclusion changed. The separate post-publication receipt records the live file checksum and independent record verification.\n
## 0.02.020 deployed release

This citation-only software release points the app to the published technical report version 0.02.019. The [GitHub release](https://github.com/fsantibanezleal/CAOS_Neuraxis/releases/tag/v0.02.020) is tagged at source commit `bdaea9480110fbc1d8309d9eb526b905408a26b5`. The [release receipt](validation/0.02.020/release.json) and its live reports record the exact build, both deployments, and the checks below.

Hosted [Neuraxis CI](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/41238823473) and the [audited static release build](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/41238823511) passed on the deployed commit. The static archive contains 16,067 files; 19 live file hashes and all five direct routes were verified. The bounded operations service reports the same commit and `reflexmesh 0.1.2`. Its two live runs each produced nine native receipts; exports, cross-session isolation, deletion, and the disabled public `/api` route were verified.

Live user-interface validation passed 975 shared-shell states with 157 captures, 296 scientific content checks, 84 route/theme/language/viewport combinations, 40 architecture interactions, and 240 canonical evidence selections plus four Findings-view combinations. All reported zero failures or page errors. An initial shell-gate observation returned an empty response for one semantic-routing JSON request; direct HTTP and release-manifest hashes confirmed the artifact, and the full shell gate passed on retry with zero failures or waivers.

The latest Zenodo technical report is version 0.02.019 ([10.5281/zenodo.23843751](https://doi.org/10.5281/zenodo.23843751)); the M12 manuscript is version 0.02 ([10.5281/zenodo.23821087](https://doi.org/10.5281/zenodo.23821087)). Both records were read and verified with zero issues. This release changes no research method, data, benchmark result, or conclusion.

## 0.02.021 deployed release

PR [#117](https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/117) merged to `main` at source commit `672d2cde9ac30a45b35423aeb0943407065f3a6d`. Main CI [41438567376](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/41438567376) and audited static build [41438567561](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/41438567561) passed. Tag [v0.02.021](https://github.com/fsantibanezleal/CAOS_Neuraxis/releases/tag/v0.02.021) points to that commit. The installed static release is `672d2cd9ac3-4c9b868876e1`, archive SHA-256 `4c9b868876e123929a3f61fc4a397e059dc2ce6f011130dba23c1eab71d24ef3`, with 16,069 files. The public manifest reports the same source and version. The event-response report hash matches the frozen source; `/`, `/introduction`, `/methodology`, `/implementation`, `/experiments`, and `/benchmark` returned HTTP 200. The bounded operations service remains active on source `bdaea9480110fbc1d8309d9eb526b905408a26b5` with reflexmesh 0.1.2; `/api/config` remains 404. See the [release receipt](validation/0.02.021/release.json).

The technical report v0.02.021 was published through the CAOS Zenodo release tooling at [10.5281/zenodo.23875344](https://doi.org/10.5281/zenodo.23875344), concept DOI [10.5281/zenodo.23765413](https://doi.org/10.5281/zenodo.23765413). All 33 publication and public-file checks passed; the single public PDF matches the frozen SHA-256. The separate M12 preprint remains v0.02 at [10.5281/zenodo.23821087](https://doi.org/10.5281/zenodo.23821087). M12 still solves 1,160/1,200 core episodes versus M01 at 1,200/1,200. The additional event-response audit is post-hoc exploratory evidence and does not change the core conclusion.

## 0.02.022 citation correction release

PR [#118](https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/118) merged to `main` at source commit `a892c59d8f708e1223c3f0a6a4d66af5c0d1aa45`. Main CI [41440754855](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/41440754855) and audited static build [41440754712](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/41440754712) passed. Tag [v0.02.022](https://github.com/fsantibanezleal/CAOS_Neuraxis/releases/tag/v0.02.022) points to this commit. The static release `a892c59d8f70-60fd6e4a1929` was deployed with SHA-256 `60fd6e4a1929997d5a3d12cd51c6423ee2bf144c45398d369edeeb0fec70de5e`; its 16,069-file manifest identifies the same commit and version. The deployed JavaScript contains the stable report concept DOI and not the stale v0.02.019 version DOI. Six direct routes returned HTTP 200, and the public `/api/config` remains 404. See the [release receipt](validation/0.02.022/release.json).

This is a citation-only correction. The technical report remains version 0.02.021 at [10.5281/zenodo.23875344](https://doi.org/10.5281/zenodo.23875344), resolving under concept DOI [10.5281/zenodo.23765413](https://doi.org/10.5281/zenodo.23765413). Research methods, data, results, and conclusions are unchanged.

## 0.02.023 deployed production baseline

Verified on 2026-12-05 before the 0.02.024 candidate promotion. The live [release manifest](https://neuraxis.ml.fasl-work.com/release.json) reports version `0.02.023`, source commit `5c8f624bc42e24c3d98e984e740649d9ad71bacd`, and 16,069 files. Main CI [45015415902](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/45015415902) and the audited static build [45015415872](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/45015415872) succeeded on that commit. HTTPS `HEAD` checks returned 200 for `/`, `/introduction`, `/methodology`, `/implementation`, `/experiments`, and `/benchmark`. The product domain is `https://neuraxis.ml.fasl-work.com`.

## 0.02.024 release candidate

PR [#127](https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/127) added the bilingual six-step ADR-0082 evidence story, direct story routes, shared scene and panel selection, and the evidence cursor. Its implementation commit `9a882be` passed the complete shared-shell browser gate with 1,789 measured states and zero failures, and the full product source gate passed, including 38 fresh-kernel notebook executions and the complete Python suite. PR #127 was merged to `develop` at `6e5eee7327913f11ee50ff8ee7d3325a81ed734c`; hosted develop CI [47594283173](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/47594283173) passed. The release candidate bumps the app version to `0.02.024`. Research methods, datasets, denominators, results, and conclusions are unchanged. The live release manifest remains authoritative for the exact source and file hashes installed after promotion.

## 0.02.026 deployed release

PR [#133](https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/133) promoted the release to `main` at deployed app source commit `fe1b9263d9674cb77f1b3ee69e3b9e98aac5702a`; its implementation task PR was [#132](https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/132). Main CI [47646107406](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/47646107406) and audited static build [47646107407](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/47646107407) passed. The deployed static release is `fe1b9263d967-e4f3ad3f08fe`, archive SHA-256 `e4f3ad3f08fedc2538dee726265536c052bdf7b61121b31cfdcbf8bca335fe72`, with 16,072 files.

The public HTTPS manifest reports version 0.02.026 and the deployed app source commit. DNS resolved to `89.167.4.175`; all thirteen app and evidence-story routes returned HTTP 200; `/api/config` returned 404 as expected. The full production shell gate passed 1,789 measured states with zero failures and zero waivers. The source-bound [release receipt](validation/0.02.026/release.json) records the exact archive, CI, local checks, live routes, and shell-gate evidence.

This release fixes a loading-state omission discovered by the v0.02.025 production gate on the initial Benchmark evidence-index request. Version 0.02.026 declares the panel's loading and busy states. The UI fix does not change methods, data, results, or conclusions: M12 remains 1,160/1,200 core episodes versus M01 at 1,200/1,200. The technical report remains v0.02.021 at [10.5281/zenodo.23875344](https://doi.org/10.5281/zenodo.23875344); the M12 preprint remains v0.02 at [10.5281/zenodo.23821087](https://doi.org/10.5281/zenodo.23821087).

## 0.02.028 deployed release

PR [#202](https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/202) adopted Reflexmesh 0.1.5 and refreshed all 38 bilingual notebooks; PR [#203](https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/203) promoted the validated release to main at 0f80c4edf67cf644e58efb6aeb28bc3a9eb43cb0. Develop CI [49686671405](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/49686671405), main CI [49688084243](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/49688084243), and the audited static release build [49688127271](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/49688127271) passed.

The static release 0f80c4edf67c-ae81fde4bcf5 has SHA-256 ae81fde4bcf5fc3b58ce4b924797fa1ca61823604db93d51c006bb193d05b957 and covers 16,072 files. The separate bounded operations service is installed from the same commit with Reflexmesh 0.1.5. Live verification at [neuraxis.ml.fasl-work.com](https://neuraxis.ml.fasl-work.com) confirmed the HTTPS release manifest, 22 file digests, and five primary routes. The DNS A record resolves to 89.167.4.175.

The live shell gate passed 805 measured states with zero failures or waivers over mobile and desktop layouts, English and Spanish, light and dark themes, Focus, the six-step evidence story, and wide-font checks. The live content/tab audit passed 304 checks with zero errors. Hosted operations checks passed for a compound task and an uploaded-file task; both verified native receipts, exports, cross-session isolation and cleanup. The source release gate passed for all 38 fresh-kernel notebooks, notebook depth and quality checks, research artifacts, the full Python suite (three skipped), frontend formatting, 42 frontend tests, and the production build. Detailed source-bound evidence is in [the 0.02.028 release receipt](validation/0.02.028/release.json).

This is a runtime and reproducibility release. It changes no research method, data, result, manuscript, or scientific conclusion. M12 remains at 1,160/1,200 core episodes against M01 at 1,200/1,200. Zenodo was not updated because no manuscript content changed.

## 0.02.030 deployed release

PR [#209](https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/209) corrects the English and Spanish benchmark source note to derive its cited release from product version metadata and adds a regression test. PR [#210](https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/210) fixes selective CI classification so content and version metadata changes trigger the frontend build. PR [#211](https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/211) promoted the validated develop head to main commit `9d6026490481badf7f653f3f4fe07b9af269805b`. Release tag [`v0.02.030`](https://github.com/fsantibanezleal/CAOS_Neuraxis/tree/v0.02.030) points to that deployed app commit.

Hosted main CI [49873613090](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/49873613090) and audited static build [49873689927](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/49873689927) succeeded. The source-qualified baseline on develop passed all 38 fresh-kernel bilingual notebooks, manuscript and notebook checks, the full Python suite, and frontend checks before these focused content and CI changes. For this release delta, the English/Spanish citation test passed (2 tests), the CI classifier tests passed (8 tests), formatting and version-coherence checks passed, and hosted develop/main builds passed.

The live [release manifest](https://neuraxis.ml.fasl-work.com/release.json) reports version 0.02.030, source commit `9d6026490481badf7f653f3f4fe07b9af269805b`, and 16,072 files. Static release `9d6026490481-2d957a784c94` has archive SHA-256 `2d957a784c94c7a093b9620cc189fef383d46248b74b75617810d5fd0de99c9f`. HTTPS checks for `/`, `/introduction`, and `/release.json` returned HTTP 200. The loaded introduction bundle contains `Neuraxis release 0.02.030` and no longer contains `release 0.02.011`. The bounded `/operations-api/config` endpoint reports Reflexmesh 0.1.5. The public general `/api/` remains disabled.

This is a content-integrity correction and CI-input fix. It changes no methods, data, results, or scientific conclusions. M12 remains at 1,160/1,200 core episodes against M01 at 1,200/1,200. The report and proposed-method manuscript have not been updated on Zenodo. Independent reader review and the prospective held-out evaluation remain open. The 0.02.030 static deployment does not close issues #120, #121, #137, or #138.

## 0.02.031 deployed release

Task PRs [#219](https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/219), [#220](https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/220), [#222](https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/222), and [#224](https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/224) were promoted by [#225](https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/225) to main commit `c0e8ad0f97b30f80ed47b4aa6675ec5247e17cec`. Tag [`v0.02.031`](https://github.com/fsantibanezleal/CAOS_Neuraxis/releases/tag/v0.02.031) points to that commit. Main CI [50691974237](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/50691974237) and audited static build [50692042494](https://github.com/fsantibanezleal/CAOS_Neuraxis/actions/runs/50692042494) passed.

The live [release manifest](https://neuraxis.ml.fasl-work.com/release.json) reports version 0.02.031 and the same source commit. Static release `c0e8ad0f97b3-db70616dfa97` has archive SHA-256 `db70616dfa9717d0833f776975e9ae4053c880f3ba9046c7952a6553b6a37b3c`, covering 16,072 files. The manifest SHA-256 is `d333bebacfe334a7dad11cfcf7e099dd50a464eefde6377871222346626ec526`. HTTPS verification checked 22 file digests and the root plus all five scientific routes. The live shell gate passed 1,789 measured states; the scientific-content gate passed 304 checks with zero errors.

The source release gate passed SDD, manuscript depth, all 23 contract declarations, research and static-artifact validators, the complete Python suite with three existing skips, and all 38 bilingual notebooks in fresh kernels followed by a check-only freshness pass. Frontend formatting passed, all 43 frontend tests passed, and the production build succeeded. Readiness metadata now matches 0.02.031. The English and Spanish executive benchmark-source notes cite 0.02.031.

The GitHub release integration published software version [v0.02.031](https://doi.org/10.5281/zenodo.25466423) in the existing Neuraxis Zenodo software concept [10.5281/zenodo.23884011](https://doi.org/10.5281/zenodo.23884011). The technical report remains at [10.5281/zenodo.25292225](https://doi.org/10.5281/zenodo.25292225) and the proposed-method manuscript at [10.5281/zenodo.25292027](https://doi.org/10.5281/zenodo.25292027); neither manuscript changed in this release. The scientific methods, data, outcomes, and conclusions did not change. M12 remains 1,160/1,200 against M01 at 1,200/1,200. Issues #121 and #138 remain scientific gates, and #137 remains in the dedicated diffusion workflow.
