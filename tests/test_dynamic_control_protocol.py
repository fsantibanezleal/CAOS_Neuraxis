from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from pipeline import dynamic_control as dynamic  # noqa: E402


def family_registry():
    return [
        {
            "split": split,
            "family_id": f"{split[:2]}-family-{index:02d}",
            "tool_schema_lineage": f"{split[:2]}-schema-{index:02d}",
        }
        for split in dynamic.SPLITS
        for index in range(8)
    ]


def valid_freeze(registry, salt, config):
    methods = {key: hashlib.sha256(key.encode()).hexdigest() for key in dynamic.CONDITIONS}
    protocol_hash = dynamic.protocol_digest()
    family_hash = dynamic._canonical_digest(dynamic._validate_registry(registry))
    methods_hash = dynamic._canonical_digest(methods)
    power_hash = hashlib.sha256(b"paired-binomial-power-calculation-v1").hexdigest()
    reviewers = [
        {
            "reviewer_id": reviewer,
            "approved": True,
            "protocol_sha256": protocol_hash,
            "family_registry_sha256": family_hash,
            "method_registry_sha256": methods_hash,
            "power_calculation_sha256": power_hash,
            "evidence_url": f"https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/{index}#review",
        }
        for index, reviewer in enumerate(("reviewer-a", "reviewer-b"), start=1)
    ]
    return {
        "author_id": "author",
        "protocol_sha256": protocol_hash,
        "family_registry_sha256": family_hash,
        "generator_sha256": hashlib.sha256(Path(dynamic.__file__).read_bytes()).hexdigest(),
        "salt_commitment_sha256": hashlib.sha256(salt).hexdigest(),
        "method_sha256": methods,
        "method_registry_sha256": methods_hash,
        "power_calculation_sha256": power_hash,
        "compositions_per_family": 54,
        "power_calculated_compositions_per_family": 54,
        "policy_fit_split": "train",
        "policy_tuning_split": "validation",
        "sealed_split": "confirmatory_test",
        "estimated_gpu_hours": 12.0,
        "estimated_external_cache_gb": 10.0,
        "reviewers": reviewers,
    }


def test_adversarial_confirmatory_generation_is_locked_in_current_protocol():
    config = json.loads(dynamic.CONFIG_PATH.read_text(encoding="utf-8"))
    with pytest.raises(ValueError, match="locked"):
        dynamic.generate_confirmatory_specs(config, family_registry(), {}, test_salt=b"x" * 32, compositions_per_family=54)


def test_generation_requires_disjoint_family_and_tool_schema_lineages():
    registry = family_registry()
    registry[-1]["family_id"] = registry[0]["family_id"]
    with pytest.raises(ValueError, match="unique across splits"):
        dynamic._validate_registry(registry)
    registry = family_registry()
    registry[-1]["tool_schema_lineage"] = registry[0]["tool_schema_lineage"]
    with pytest.raises(ValueError, match="lineage must be disjoint"):
        dynamic._validate_registry(registry)


def test_frozen_generation_covers_all_54_factorial_cells_and_repeats_exactly(tmp_path, monkeypatch):
    config = json.loads(dynamic.CONFIG_PATH.read_text(encoding="utf-8"))
    config["confirmatory_generation_authorized"] = True
    config_path = tmp_path / "dynamic-control.json"
    protocol_path = tmp_path / "protocol.md"
    config_path.write_text(json.dumps(config, sort_keys=True), encoding="utf-8")
    protocol_path.write_text("independently reviewed protocol", encoding="utf-8")
    monkeypatch.setattr(dynamic, "CONFIG_PATH", config_path)
    monkeypatch.setattr(dynamic, "PROTOCOL_PATH", protocol_path)

    registry = family_registry()
    salt = bytes(range(32))
    freeze = valid_freeze(registry, salt, config)
    generated = dynamic.generate_confirmatory_specs(config, registry, freeze, test_salt=salt, compositions_per_family=54)
    regenerated = dynamic.generate_confirmatory_specs(config, registry, freeze, test_salt=salt, compositions_per_family=54)

    assert len(generated) == 8 * 54
    assert generated == regenerated
    assert len({item.seed for item in generated}) == len(generated)
    assert all(set(item.method_order) == dynamic.CONDITIONS for item in generated)
    assert len({item.method_order for item in generated}) > 1
    for family in (row["family_id"] for row in registry if row["split"] == "confirmatory_test"):
        cells = {
            (item.event_timing, item.outcome_type, item.dependency_relation)
            for item in generated
            if item.family_id == family
        }
        assert len(cells) == 54


def test_freeze_rejects_salt_and_reviewer_drift(tmp_path, monkeypatch):
    config = json.loads(dynamic.CONFIG_PATH.read_text(encoding="utf-8"))
    config["confirmatory_generation_authorized"] = True
    config_path = tmp_path / "dynamic-control.json"
    protocol_path = tmp_path / "protocol.md"
    config_path.write_text(json.dumps(config, sort_keys=True), encoding="utf-8")
    protocol_path.write_text("independently reviewed protocol", encoding="utf-8")
    monkeypatch.setattr(dynamic, "CONFIG_PATH", config_path)
    monkeypatch.setattr(dynamic, "PROTOCOL_PATH", protocol_path)
    registry = family_registry()
    salt = bytes(range(32))
    freeze = valid_freeze(registry, salt, config)
    with pytest.raises(ValueError, match="salt"):
        dynamic.generate_confirmatory_specs(config, registry, freeze, test_salt=b"y" * 32, compositions_per_family=54)
    freeze["reviewers"] = freeze["reviewers"][:1]
    with pytest.raises(ValueError, match="two independent"):
        dynamic.generate_confirmatory_specs(config, registry, freeze, test_salt=salt, compositions_per_family=54)


def test_freeze_rejects_sample_size_split_or_resource_cap_drift(tmp_path, monkeypatch):
    config = json.loads(dynamic.CONFIG_PATH.read_text(encoding="utf-8"))
    config["confirmatory_generation_authorized"] = True
    config_path = tmp_path / "dynamic-control.json"
    protocol_path = tmp_path / "protocol.md"
    config_path.write_text(json.dumps(config, sort_keys=True), encoding="utf-8")
    protocol_path.write_text("independently reviewed protocol", encoding="utf-8")
    monkeypatch.setattr(dynamic, "CONFIG_PATH", config_path)
    monkeypatch.setattr(dynamic, "PROTOCOL_PATH", protocol_path)
    registry = family_registry()
    salt = bytes(range(32))
    freeze = valid_freeze(registry, salt, config)
    freeze["estimated_gpu_hours"] = 25
    with pytest.raises(ValueError, match="preregistered cap"):
        dynamic.generate_confirmatory_specs(config, registry, freeze, test_salt=salt, compositions_per_family=54)
    freeze["estimated_gpu_hours"] = 12
    freeze["policy_fit_split"] = "confirmatory_test"
    with pytest.raises(ValueError, match="split assignments"):
        dynamic.generate_confirmatory_specs(config, registry, freeze, test_salt=salt, compositions_per_family=54)
