"""Create a power receipt from external, hash-audited matched pilot episode records."""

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
from pipeline.pilot_power import validate_pilot_inventory  # noqa: E402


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
    parser.add_argument("pilot_inventory", type=Path, help="external hash-bound NXR-DYN-001 pilot inventory")
    parser.add_argument("--records-root", type=Path, required=True, help="external directory containing the referenced episode receipts")
    parser.add_argument("--scenario-key-file", type=Path, required=True, help="external 256-bit pilot scenario key")
    parser.add_argument("--validation-inventory", type=Path, required=True, help="external raw validation factorial inventory")
    parser.add_argument("--validation-records-root", type=Path, required=True, help="external raw validation episode and audit records")
    parser.add_argument("--validation-scenario-key-file", type=Path, required=True, help="external 256-bit validation scenario key")
    parser.add_argument("--heldout-families", type=int)
    parser.add_argument("--gpu-hours-per-condition-episode", type=float)
    parser.add_argument("--gpu-hour-cap", type=float)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    try:
        pilot = validate_pilot_inventory(
            args.pilot_inventory,
            records_root=args.records_root,
            scenario_key_path=args.scenario_key_file,
            validation_inventory_path=args.validation_inventory,
            validation_records_root=args.validation_records_root,
            validation_scenario_key_path=args.validation_scenario_key_file,
        )
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        parser.error(f"pilot evidence validation failed: {error}")
    if not pilot.rows:
        parser.error("pilot inventory has no matched outcomes")
    discordant = sum(row["baseline_success"] != row["candidate_success"] for row in pilot.rows)

    try:
        protocol_parameters = protocol_power_parameters()
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        parser.error(f"cannot load the committed NXR-DYN-001 power parameters: {error}")
    heldout_families = (
        int(protocol_parameters["heldout_families"])
        if args.heldout_families is None
        else args.heldout_families
    )
    plan = paired_binary_power_plan(
        pilot_pairs=len(pilot.rows),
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
        "schema": "neuraxis.paired-power-receipt.v1",
        "pilot_evidence_sha256": pilot.evidence_sha256,
        "baseline_condition_id": pilot.baseline_condition_id,
        "candidate_condition_id": pilot.candidate_condition_id,
        "validation_selection_sha256": pilot.validation_selection_sha256,
        "pilot_families": pilot.families,
        "plan": json.loads(plan.canonical_json()),
        "plan_sha256": plan.sha256(),
    }
    receipt_bytes = json.dumps(receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
    receipt["sha256"] = hashlib.sha256(receipt_bytes).hexdigest()
    rendered = json.dumps(receipt, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
