"""Validate the dynamic runner contract and every persisted runner record."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from jsonschema import Draft202012Validator  # noqa: E402
from pipeline.dynamic_runner import DynamicEpisodeRunner, SCHEMA_VERSION  # noqa: E402


def main() -> int:
    schema_path = ROOT / "docs/contracts/schemas/dynamic-episode-evidence.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    config = json.loads((ROOT / "docs/evaluation/preregistration/dynamic-control-v1.json").read_text(encoding="utf-8"))
    if config.get("confirmatory_generation_authorized") is not False:
        raise ValueError("runner infrastructure cannot unlock confirmatory generation")
    if SCHEMA_VERSION != schema["properties"]["schema"]["const"]:
        raise ValueError("runner implementation and evidence schema versions differ")
    validator = Draft202012Validator(schema)
    evidence_dir = ROOT / "data/derived/dynamic-control-v1/episodes"
    records = sorted(evidence_dir.glob("*.json")) if evidence_dir.exists() else []
    for path in records:
        record = json.loads(path.read_text(encoding="utf-8"))
        validator.validate(record)
        if not DynamicEpisodeRunner.verify_record(record):
            raise ValueError(f"invalid content hash: {path.relative_to(ROOT)}")
        if record["record_kind"] != "engineering_run":
            raise ValueError(f"unreviewed record cannot be treated as an engineering run: {path.name}")
    print(f"check_dynamic_runner: schema valid; {len(records)} hash-checked records; confirmatory generation remains locked")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
