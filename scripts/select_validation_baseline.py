"""Recompute the preregistered baseline selection from external raw validation evidence."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from pipeline.validation_selection import select_validation_baseline  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("validation_inventory", type=Path)
    parser.add_argument("--records-root", type=Path, required=True)
    parser.add_argument("--scenario-key-file", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        receipt = select_validation_baseline(
            args.validation_inventory,
            records_root=args.records_root,
            scenario_key_path=args.scenario_key_file,
        )
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
        parser.error(f"validation baseline selection failed: {error}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"selection={receipt['selection_status']} baseline={receipt['selected_baseline_condition_id']}")
    print(f"receipt_sha256={receipt['sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
