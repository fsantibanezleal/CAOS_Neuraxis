"""Conservative paired-binary sample-size planning for NXR-DYN-001.

This is a planning approximation, not evidence that the registered scenario
population or its independence assumptions are valid. Pilot inputs must be
recorded before any confirmatory assignments are generated.
"""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import asdict, dataclass

NORMAL_QUANTILES = {
    # One-sided quantiles used by the frozen protocol. Constants avoid a runtime
    # dependency on SciPy and keep calculations byte-for-byte reproducible.
    (0.05, 0.80): (1.6448536269514722, 0.8416212335729143),
    (0.05, 0.90): (1.6448536269514722, 1.2815515655446004),
    (0.025, 0.80): (1.959963984540054, 0.8416212335729143),
    (0.025, 0.90): (1.959963984540054, 1.2815515655446004),
}


@dataclass(frozen=True)
class PowerPlan:
    pilot_pairs: int
    pilot_discordant: int
    pilot_discordance_rate: float
    discordance_upper_bound: float
    target_difference: float
    alpha: float
    power: float
    minimum_pairs_before_factorial_rounding: int
    compositions_per_family: int
    heldout_families: int
    conditions: int
    estimated_gpu_hours: float | None
    resource_cap_gpu_hours: float | None
    within_resource_cap: bool | None
    method: str = "paired-normal-bound-plus-one-sided-Wilson-discordance"

    def canonical_json(self) -> str:
        return json.dumps(asdict(self), sort_keys=True, separators=(",", ":"))

    def sha256(self) -> str:
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()


def _wilson_upper(successes: int, trials: int, z: float) -> float:
    rate = successes / trials
    z2 = z * z
    denominator = 1 + z2 / trials
    center = rate + z2 / (2 * trials)
    radius = z * math.sqrt(rate * (1 - rate) / trials + z2 / (4 * trials * trials))
    return min(1.0, (center + radius) / denominator)


def paired_binary_power_plan(
    *,
    pilot_pairs: int,
    pilot_discordant: int,
    heldout_families: int,
    conditions: int = 6,
    target_difference: float = 0.05,
    alpha: float = 0.05,
    power: float = 0.80,
    factorial_cells: int = 54,
    minimum_pairs_per_family: int = 54,
    gpu_hours_per_condition_episode: float | None = None,
    gpu_hour_cap: float | None = None,
) -> PowerPlan:
    """Plan paired episodes from pilot discordance and round to factorial blocks.

    The Wilson bound is one-sided 80% at the protocol's default power. The
    normal planning formula conservatively uses the upper discordance bound for
    both null and alternative variance terms. It does not model family-level
    heterogeneity; the final study still needs the preregistered family-cluster
    uncertainty analysis and at least eight held-out lineages.
    """
    if type(pilot_pairs) is not int or pilot_pairs < 1:
        raise ValueError("pilot_pairs must be a positive integer")
    if type(pilot_discordant) is not int or not 0 <= pilot_discordant <= pilot_pairs:
        raise ValueError("pilot_discordant must be an integer between zero and pilot_pairs")
    if type(heldout_families) is not int or heldout_families < 8:
        raise ValueError("at least eight heldout workflow families are required")
    if type(conditions) is not int or conditions < 2:
        raise ValueError("conditions must include at least two paired methods")
    if type(factorial_cells) is not int or factorial_cells < 1:
        raise ValueError("factorial_cells must be positive")
    if type(minimum_pairs_per_family) is not int or minimum_pairs_per_family < factorial_cells:
        raise ValueError("minimum per-family sample must cover the factorial")
    if not 0 < target_difference < 1:
        raise ValueError("target_difference must be strictly between zero and one")
    quantiles = NORMAL_QUANTILES.get((alpha, power))
    if quantiles is None:
        raise ValueError("alpha/power pair lacks a frozen normal quantile")
    z_alpha, z_power = quantiles
    z_wilson = 0.8416212335729143  # one-sided 80% pilot-discordance bound

    discordance = pilot_discordant / pilot_pairs
    upper = _wilson_upper(pilot_discordant, pilot_pairs, z_wilson)
    # A paired binary difference cannot exceed its discordance probability.
    # An upper bound below the prespecified effect is incompatible with planning
    # the target from these pilot data; fail instead of silently clipping it.
    if upper < target_difference:
        raise ValueError("pilot discordance bound is below the target paired difference")

    numerator = z_alpha * math.sqrt(upper) + z_power * math.sqrt(
        max(0.0, upper - target_difference * target_difference)
    )
    minimum_pairs = max(1, math.ceil((numerator / target_difference) ** 2))
    balanced_per_family = math.ceil(minimum_pairs / heldout_families)
    per_family = max(minimum_pairs_per_family, balanced_per_family)
    compositions = math.ceil(per_family / factorial_cells) * factorial_cells

    estimated_gpu = None
    within_cap = None
    if gpu_hours_per_condition_episode is not None:
        if not math.isfinite(gpu_hours_per_condition_episode) or gpu_hours_per_condition_episode < 0:
            raise ValueError("GPU cost per condition episode must be finite and nonnegative")
        estimated_gpu = (
            heldout_families * compositions * conditions * gpu_hours_per_condition_episode
        )
    if gpu_hour_cap is not None:
        if not math.isfinite(gpu_hour_cap) or gpu_hour_cap < 0:
            raise ValueError("GPU resource cap must be finite and nonnegative")
        if estimated_gpu is None:
            raise ValueError("GPU cap requires an estimated per-condition episode cost")
        within_cap = estimated_gpu <= gpu_hour_cap

    return PowerPlan(
        pilot_pairs=pilot_pairs,
        pilot_discordant=pilot_discordant,
        pilot_discordance_rate=discordance,
        discordance_upper_bound=upper,
        target_difference=target_difference,
        alpha=alpha,
        power=power,
        minimum_pairs_before_factorial_rounding=minimum_pairs,
        compositions_per_family=compositions,
        heldout_families=heldout_families,
        conditions=conditions,
        estimated_gpu_hours=estimated_gpu,
        resource_cap_gpu_hours=gpu_hour_cap,
        within_resource_cap=within_cap,
    )
