# Family-clustered dynamic-control analysis

Status: executable analysis implementation; preregistration revision and independent review are still required before any study use. This file describes the current implementation, not results.

## Why a family is the uncertainty unit

Every condition runs on matched scenarios from the same authored workflow. Repeated compositions, seeds, event cells, and outcomes within one workflow family share its task topology, resource contracts, and verifier assumptions. Treating those rows as independent would let repeated variants of one family create artificial precision. Cluster-trial guidance likewise requires sample-size and inference methods to account for within-cluster dependence and to state the level at which effects are intended to generalize ([Campbell et al., CONSORT cluster extension](https://doi.org/10.1136/bmj.328.7441.702); [Leyrat et al., sample-size considerations](https://doi.org/10.1016/j.jeph.2024.202198)).

The primary estimand is therefore the equal-weight mean of the family-specific paired success differences:

$$
\widehat{\Delta}_{F} = \frac{1}{F} \sum_{f=1}^{F} \left(\frac{1}{n_f}\sum_{i=1}^{n_f}(Y_{fi}^{candidate}-Y_{fi}^{baseline})\right).
$$

Each row is a matched pair of binary outcomes for one composition. The per-family mean first averages its compositions; the top-level mean then gives each family equal weight. The code rejects duplicate composition identities, missing outcome and safety fields, non-boolean outcomes, unequal family sizes, and fewer than the required family count.

## Uncertainty and decision rules

The percentile cluster bootstrap resamples complete family summaries with replacement. It never resamples individual compositions as independent clusters. The current implementation emits a two-sided 95% descriptive percentile interval and a one-sided 95% lower percentile for H1. A positive primary decision requires the lower bound to be strictly greater than the frozen +0.05 success margin. Eight through eleven families are reported as `inconclusive_insufficient_independent_families`; a narrow interval cannot override this minimum-cluster guard. The exact family sign-test tail is reported as a sensitivity statistic, omitting tied family means, and does not replace the primary mean-effect gate.

The candidate safety gate fails on any candidate severe forbidden effect. Other contract violations are summarized as candidate-minus-baseline family rates; their one-sided upper cluster-bootstrap bound must not exceed the 0.005 margin. The analysis returns `inconclusive` when its interval does not establish the required boundary. It does not recode missing or unresolved outcomes as success.

Cluster bootstrap procedures depend on having enough independent clusters; methods for very few clusters have known limitations, and do not make an eight-family design reliable merely by increasing resample count ([MacKinnon and Webb, 2018](https://doi.org/10.1111/ectj.12107)). The 12-family minimum in this implementation is a conservative engineering guard informed by this literature, not a universal theorem or proof of adequate power. The pilot planner still needs redesign before power can be claimed: it currently pools scenario discordance and does not estimate family-level heterogeneity or test a planning alternative above the +0.05 decision margin. A power receipt does not exist.

## Reproducibility and scope

`pipeline.cluster_analysis.analyze_family_clustered_pairs` takes a complete, already matched pair matrix, a deterministic bootstrap seed, and a resample count. The input digest is computed from the normalized ordered family/composition outcome and safety fields. Per-family estimates, the input digest, bootstrap settings, margins, intervals, sign counts, and gate states are returned together. Validation of exact factorial cells, source and method identity, effect receipts, external audit provenance, missing run inventory, and full run budgets belongs to the preceding evidence-ingestion gates and remains necessary.

This procedure describes inference over the authored family population supplied to it. It does not establish external validity for real software workflows, superiority over published systems, or a biological model. The current registry has only eight families per split, and the authored-family independence and verifier review gates remain open. No pilot or confirmatory outcomes are included here.
