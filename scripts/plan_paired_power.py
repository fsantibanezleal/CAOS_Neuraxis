"""Create a planning receipt from an explicitly labeled, pilot-only paired JSON file."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from pipeline.power import paired_binary_power_plan  # noqa: E402
from pipeline.dynamic_control import CONFIG_PATH, CONDITIONS  # noqa: E402


def protocol_power_parameters() -> dict[str, int | float]:
    """Read sample size and condition counts from the committed protocol lock."""
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    primary = config.get("primary")
    registered = config.get("conditions")
    if (
        not isinstance(primary, dict)
        or not isinstance(registered, list)
        or {row.get("id") for row in registered if isinstance(row, dict)} != CONDITIONS
        or len(registered) != len(CONDITIONS)
    ):
        raise ValueError("committed study configuration does not match the registered condition set")
    return {
        "heldout_families": config["minimum_confirmatory_workflow_families"],
        "conditions": len(registered),
        "target_difference": primary["minimum_absolute_improvement"],
        "alpha": primary["one_sided_alpha"],
        "power": primary["power"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pilot_json", type=Path, help="JSON array of paired pilot outcome records")
    parser.add_argument("--heldout-families", type=int)
    parser.add_argument("--gpu-hours-per-condition-episode", type=float)
    parser.add_argument("--gpu-hour-cap", type=float)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    rows = json.loads(args.pilot_json.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or not rows:
        parser.error("pilot input must be a nonempty JSON array")
    seen = set()
    discordant = 0
    for row in rows:
        if (
            not isinstance(row, dict)
            or set(row) != {"split", "family_id", "composition_id", "baseline_success", "candidate_success"}
            or row["split"] != "pilot"
            or not isinstance(row["family_id"], str)
            or not isinstance(row["composition_id"], str)
            or type(row["baseline_success"]) is not bool
            or type(row["candidate_success"]) is not bool
        ):
            parser.error("each row must contain the exact pilot-only paired outcome schema")
        identity = (row["family_id"], row["composition_id"])
        if identity in seen:
            parser.error("pilot family/composition pairs must be unique")
        seen.add(identity)
        discordant += row["baseline_success"] != row["candidate_success"]

    try:
        protocol_parameters = protocol_power_parameters()
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        parser.error(f"cannot load the committed NXR-DYN-001 power parameters: {error}")
    heldout_families = args.heldout_families or int(protocol_parameters["heldout_families"])
    plan = paired_binary_power_plan(
        pilot_pairs=len(rows),
        pilot_discordant=discordant,
        heldout_families=heldout_families,
        conditions=int(protocol_parameters["conditions"]),
        target_difference=float(protocol_parameters["target_difference"]),
        alpha=float(protocol_parameters["alpha"]),
        power=float(protocol_parameters["power"]),
        gpu_hours_per_condition_episode=args.gpu_hours_per_condition_episode,
        gpu_hour_cap=args.gpu_hour_cap,
    )
    receipt = {
        "pilot_evidence_sha256": hashlib.sha256(args.pilot_json.read_bytes()).hexdigest(),
        "plan": json.loads(plan.canonical_json()),
        "sha256": plan.sha256(),
    }
    rendered = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
