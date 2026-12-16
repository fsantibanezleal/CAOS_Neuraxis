# Manuscript content review, 2026-12-15

## Scope and inputs

Reviewed the complete technical report and the M12 manuscript against the current manuscript content bar, scientific-voice rules, manuscript coverage maps, and the committed Neuraxis result artifacts. This review reads the existing manuscript sources and a fresh local LaTeX build; it does not treat a word-count or build gate as evidence that a scientific claim is correct.

Primary result inputs: `data/derived/index.json`, `data/derived/benchmark-adequacy.json`, `docs/evaluation/corrected-results.json`, and the separately indexed transfer and event-response artifacts named by the aggregate. The core index contains 14,400 hash-verified episodes. The result aggregate reports seven perfect methods (M01–M05 and M10–M11), 71 seed-variable cells among 1,440 method/case/variant cells, M01 at 1,200/1,200, and M12 at 1,160/1,200. M12's 40 core failures remain localized to four C07 cancellation variants. The four ablations retain M12's 1,160 successes, and the fitted deferral gate chooses never-defer. Structural transfer remains 288 episodes overall, with M04 at 24/24 and M12 at 21/24; semantic transfer remains a separate 1,536-episode lane, with M09 at 38/128, M12 at 18/128, and M04 at 2/128. The event-response result is post-hoc and exploratory, not a confirmatory method comparison.

## Technical report

- The measured depth gate passes: 19,635 words, 25 display equations, 11 figures, 30 tables, 35 references, and three algorithms. Coverage maps all 12 methods and the contract catalog.
- The report names methods by their own identifiers and implementation names. The abstract, result tables, and discussion keep the negative M12 result and the distinct evidence lanes separate. The title makes no claim of superiority.
- A source audit found that the contract appendix said five methods solved every core case, while the artifact and the main results section identify seven. The appendix and its generator are corrected to name M01–M05 and M10–M11.
- The fresh build is 58 pages, has no unresolved citations/references, and has no overfull box above 10 pt. The full-page contact sheets show the header, equations, tables, figures, and references are present without clipped content or placeholder figure representations.

## M12 manuscript

- The measured depth gate passes: 7,298 words, 12 display equations, six figures, four tables, 25 references, and one algorithm. Its claim coverage maps the proposed method section.
- It reports 1,160/1,200 against M01 at 1,200/1,200, the 18.13 ms versus 0.0219 ms median decision latencies, unchanged ablations, the never-defer gate, and the transfer results with their denominators. It does not recast the implementation as a measured success or efficiency improvement.
- The fresh build is 21 pages, has no unresolved citations/references, and has no overfull box above 10 pt. The full-page contact sheets show the figures and tables render as actual content.

## Shared findings and verdict

The automated manuscript depth, coverage, scientific-voice, and internal-name gates pass. Fresh notebook execution is separately recorded by its run gate. These checks and this author-led source-to-artifact audit are not an independent reader review; no independent reader acceptance is recorded. One manuscript fact discrepancy and matching EN/ES notebook wording were corrected without changing the raw episodes or derived outcomes. Both titles remain supported by their result figures and tables. **The internal source-to-artifact audit passes after the count correction; publication review remains open.** The M12 negative result remains valid for the published benchmark; these manuscripts do not establish a metacontrol advantage, open-world performance, or biological equivalence.

This verdict supports preparing new versions of the existing Zenodo records after the corrected source and its PDF are built with their reserved version DOI. It does not certify the proposed method as effective or close the separate held-out evaluation and method-development work.
