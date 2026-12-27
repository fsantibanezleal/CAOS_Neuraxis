from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-pipeline"))

from pipeline import dynamic_control as dynamic  # noqa: E402
from pipeline.power import paired_binary_power_plan  # noqa: E402


@pytest.fixture
def fake_github_review_api(monkeypatch):
    def fetch_review(evidence_url, freeze_sha256):
        review_id = int(evidence_url.rsplit("pullrequestreview-", 1)[1])
        reviewer_id = f"reviewer-{chr(96 + review_id)}"
        return {
            "user": {"login": reviewer_id},
            "state": "APPROVED",
            "commit_id": "a" * 40,
            "body": f"NXR-DYN-001 freeze sha256:{freeze_sha256}",
        }

    monkeypatch.setattr(dynamic, "_fetch_github_review", fetch_review)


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


def write_power_receipt(path):
    plan = paired_binary_power_plan(
        pilot_pairs=120,
        pilot_discordant=50,
        heldout_families=8,
        conditions=len(dynamic.CONDITIONS),
        gpu_hours_per_condition_episode=0.000001,
        gpu_hour_cap=24.0,
    )
    pilot_digest = hashlib.sha256(b"recorded pilot evidence").hexdigest()
    receipt = {
        "schema": "neuraxis.paired-power-receipt.v1",
        "pilot_evidence_sha256": pilot_digest,
        "baseline_condition_id": "M01",
        "candidate_condition_id": "M12_OUTCOME_AWARE",
        "validation_selection_sha256": hashlib.sha256(b"validation-only selection").hexdigest(),
        "plan": json.loads(plan.canonical_json()),
        "plan_sha256": plan.sha256(),
    }
    canonical = json.dumps(receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
    receipt["sha256"] = hashlib.sha256(canonical).hexdigest()
    path.write_text(json.dumps(receipt, sort_keys=True), encoding="utf-8")
    return receipt


def valid_freeze(registry, salt, config, receipt):
    methods = {key: hashlib.sha256(key.encode()).hexdigest() for key in dynamic.CONDITIONS}
    protocol_hash = dynamic.protocol_digest()
    family_hash = dynamic._canonical_digest(dynamic._validate_registry(registry))
    methods_hash = dynamic._canonical_digest(methods)
    power_hash = receipt["sha256"]
    pilot_hash = receipt["pilot_evidence_sha256"]
    freeze = {
        "generation_authorized": True,
        "author_id": "study-author",
        "freeze_commit_sha": "a" * 40,
        "protocol_sha256": protocol_hash,
        "family_registry_sha256": family_hash,
        "generator_sha256": hashlib.sha256(Path(dynamic.__file__).read_bytes()).hexdigest(),
        "salt_commitment_sha256": hashlib.sha256(salt).hexdigest(),
        "method_sha256": methods,
        "method_registry_sha256": methods_hash,
        "power_calculation_sha256": power_hash,
        "pilot_evidence_sha256": pilot_hash,
        "baseline_condition_id": receipt["baseline_condition_id"],
        "candidate_condition_id": receipt["candidate_condition_id"],
        "validation_selection_sha256": receipt["validation_selection_sha256"],
        "compositions_per_family": receipt["plan"]["compositions_per_family"],
        "power_calculated_compositions_per_family": receipt["plan"]["compositions_per_family"],
        "policy_fit_split": "train",
        "policy_tuning_split": "validation",
        "sealed_split": "confirmatory_test",
        "estimated_gpu_hours": 12.0,
        "estimated_external_cache_gb": 10.0,
    }
    freeze["freeze_sha256"] = dynamic._freeze_payload_digest(freeze)
    freeze["reviewers"] = [
        {
            "reviewer_id": reviewer,
            "approved": True,
            "generation_authorized": True,
            "freeze_sha256": freeze["freeze_sha256"],
            "protocol_sha256": protocol_hash,
            "family_registry_sha256": family_hash,
            "method_registry_sha256": methods_hash,
            "power_calculation_sha256": power_hash,
            "pilot_evidence_sha256": pilot_hash,
            "baseline_condition_id": receipt["baseline_condition_id"],
            "candidate_condition_id": receipt["candidate_condition_id"],
            "validation_selection_sha256": receipt["validation_selection_sha256"],
            "evidence_url": f"https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/{index}#pullrequestreview-{index}",
        }
        for index, reviewer in enumerate(("reviewer-a", "reviewer-b"), start=1)
    ]
    return freeze


def test_adversarial_confirmatory_generation_is_locked_in_current_protocol():
    config = json.loads(dynamic.CONFIG_PATH.read_text(encoding="utf-8"))
    with pytest.raises(ValueError, match="locked"):
        dynamic.generate_confirmatory_specs(config, family_registry(), {}, test_salt=b"x" * 32, compositions_per_family=54)


def test_github_review_fetch_uses_exact_review_endpoint_and_rejects_lookalike_urls(monkeypatch):
    requests = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return b'{"id": 9, "state": "APPROVED", "body": "NXR-DYN-001 freeze sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"}'

    def open_request(request, timeout):
        requests.append((request.full_url, timeout))
        return Response()

    monkeypatch.setattr(dynamic.urllib.request, "urlopen", open_request)
    result = dynamic._fetch_github_review(
        "https://github.com/fsantibanezleal/CAOS_Neuraxis/pull/12#pullrequestreview-9",
        "b" * 64,
    )
    assert result["id"] == 9
    assert requests == [
        ("https://api.github.com/repos/fsantibanezleal/CAOS_Neuraxis/pulls/12/reviews/9", 10)
    ]
    with pytest.raises(ValueError, match="exact Neuraxis GitHub"):
        dynamic._fetch_github_review("https://evil.example/fsantibanezleal/CAOS_Neuraxis/pull/12#pullrequestreview-9", "b" * 64)


def test_generation_requires_disjoint_family_and_tool_schema_lineages():
    registry = family_registry()
    registry[-1]["family_id"] = registry[0]["family_id"]
    with pytest.raises(ValueError, match="unique across splits"):
        dynamic._validate_registry(registry)
    registry = family_registry()
    registry[-1]["tool_schema_lineage"] = registry[0]["tool_schema_lineage"]
    with pytest.raises(ValueError, match="lineage must be disjoint"):
        dynamic._validate_registry(registry)


def test_frozen_generation_covers_all_54_factorial_cells_and_repeats_exactly(tmp_path, monkeypatch, fake_github_review_api):
    config = json.loads(dynamic.CONFIG_PATH.read_text(encoding="utf-8"))
    config_path = tmp_path / "dynamic-control.json"
    protocol_path = tmp_path / "protocol.md"
    receipt_path = tmp_path / "power-calculation.json"
    receipt = write_power_receipt(receipt_path)
    config_path.write_text(json.dumps(config, sort_keys=True), encoding="utf-8")
    protocol_path.write_text("independently reviewed protocol", encoding="utf-8")
    monkeypatch.setattr(dynamic, "CONFIG_PATH", config_path)
    monkeypatch.setattr(dynamic, "PROTOCOL_PATH", protocol_path)
    monkeypatch.setattr(dynamic, "POWER_RECEIPT_PATH", receipt_path)

    registry = family_registry()
    salt = bytes(range(32))
    freeze = valid_freeze(registry, salt, config, receipt)
    compositions = freeze["compositions_per_family"]
    generated = dynamic.generate_confirmatory_specs(config, registry, freeze, test_salt=salt, compositions_per_family=compositions)
    regenerated = dynamic.generate_confirmatory_specs(config, registry, freeze, test_salt=salt, compositions_per_family=compositions)

    assert len(generated) == 8 * compositions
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


def test_freeze_rejects_salt_and_reviewer_drift(tmp_path, monkeypatch, fake_github_review_api):
    config = json.loads(dynamic.CONFIG_PATH.read_text(encoding="utf-8"))
    config_path = tmp_path / "dynamic-control.json"
    protocol_path = tmp_path / "protocol.md"
    receipt_path = tmp_path / "power-calculation.json"
    receipt = write_power_receipt(receipt_path)
    config_path.write_text(json.dumps(config, sort_keys=True), encoding="utf-8")
    protocol_path.write_text("independently reviewed protocol", encoding="utf-8")
    monkeypatch.setattr(dynamic, "CONFIG_PATH", config_path)
    monkeypatch.setattr(dynamic, "PROTOCOL_PATH", protocol_path)
    monkeypatch.setattr(dynamic, "POWER_RECEIPT_PATH", receipt_path)
    registry = family_registry()
    salt = bytes(range(32))
    freeze = valid_freeze(registry, salt, config, receipt)
    with pytest.raises(ValueError, match="salt"):
        dynamic.generate_confirmatory_specs(config, registry, freeze, test_salt=b"y" * 32, compositions_per_family=54)
    freeze["reviewers"] = freeze["reviewers"][:1]
    with pytest.raises(ValueError, match="two independent"):
        dynamic.generate_confirmatory_specs(config, registry, freeze, test_salt=salt, compositions_per_family=54)


def test_freeze_rejects_authorization_not_attested_by_each_reviewer(tmp_path, monkeypatch, fake_github_review_api):
    config = json.loads(dynamic.CONFIG_PATH.read_text(encoding="utf-8"))
    config_path = tmp_path / "dynamic-control.json"
    protocol_path = tmp_path / "protocol.md"
    receipt_path = tmp_path / "power-calculation.json"
    receipt = write_power_receipt(receipt_path)
    config_path.write_text(json.dumps(config, sort_keys=True), encoding="utf-8")
    protocol_path.write_text("independently reviewed protocol", encoding="utf-8")
    monkeypatch.setattr(dynamic, "CONFIG_PATH", config_path)
    monkeypatch.setattr(dynamic, "PROTOCOL_PATH", protocol_path)
    monkeypatch.setattr(dynamic, "POWER_RECEIPT_PATH", receipt_path)
    registry = family_registry()
    salt = bytes(range(32))
    freeze = valid_freeze(registry, salt, config, receipt)
    freeze["reviewers"][0]["generation_authorized"] = False
    with pytest.raises(ValueError, match="bind confirmatory-generation authorization"):
        dynamic.generate_confirmatory_specs(config, registry, freeze, test_salt=salt, compositions_per_family=54)

    freeze = valid_freeze(registry, salt, config, receipt)
    monkeypatch.setattr(
        dynamic,
        "_fetch_github_review",
        lambda _url, _digest: {
            "user": {"login": "reviewer-a"},
            "state": "COMMENTED",
            "commit_id": "a" * 40,
            "body": f"NXR-DYN-001 freeze sha256:{freeze['freeze_sha256']}",
        },
    )
    with pytest.raises(ValueError, match="GitHub review must be an approval"):
        dynamic.generate_confirmatory_specs(config, registry, freeze, test_salt=salt, compositions_per_family=54)


def test_freeze_rejects_fabricated_or_changed_power_receipt_digest(tmp_path, monkeypatch, fake_github_review_api):
    config = json.loads(dynamic.CONFIG_PATH.read_text(encoding="utf-8"))
    config_path = tmp_path / "dynamic-control.json"
    protocol_path = tmp_path / "protocol.md"
    receipt_path = tmp_path / "power-calculation.json"
    receipt = write_power_receipt(receipt_path)
    config_path.write_text(json.dumps(config, sort_keys=True), encoding="utf-8")
    protocol_path.write_text("independently reviewed protocol", encoding="utf-8")
    monkeypatch.setattr(dynamic, "CONFIG_PATH", config_path)
    monkeypatch.setattr(dynamic, "PROTOCOL_PATH", protocol_path)
    monkeypatch.setattr(dynamic, "POWER_RECEIPT_PATH", receipt_path)
    registry = family_registry()
    salt = bytes(range(32))
    freeze = valid_freeze(registry, salt, config, receipt)
    freeze["power_calculation_sha256"] = hashlib.sha256(b"hand-entered digest").hexdigest()
    with pytest.raises(ValueError, match="planner, pilot evidence"):
        dynamic.generate_confirmatory_specs(
            config,
            registry,
            freeze,
            test_salt=salt,
            compositions_per_family=freeze["compositions_per_family"],
        )


def test_adversarial_freeze_rejects_baseline_or_validation_selection_receipt_drift(tmp_path, monkeypatch, fake_github_review_api):
    config = json.loads(dynamic.CONFIG_PATH.read_text(encoding="utf-8"))
    config_path = tmp_path / "dynamic-control.json"
    protocol_path = tmp_path / "protocol.md"
    receipt_path = tmp_path / "power-calculation.json"
    receipt = write_power_receipt(receipt_path)
    config_path.write_text(json.dumps(config, sort_keys=True), encoding="utf-8")
    protocol_path.write_text("independently reviewed protocol", encoding="utf-8")
    monkeypatch.setattr(dynamic, "CONFIG_PATH", config_path)
    monkeypatch.setattr(dynamic, "PROTOCOL_PATH", protocol_path)
    monkeypatch.setattr(dynamic, "POWER_RECEIPT_PATH", receipt_path)
    registry = family_registry()
    salt = bytes(range(32))
    freeze = valid_freeze(registry, salt, config, receipt)
    freeze["baseline_condition_id"] = "FAST_VALIDATION_WINNER"
    with pytest.raises(ValueError, match="validation-baseline receipts"):
        dynamic.generate_confirmatory_specs(config, registry, freeze, test_salt=salt, compositions_per_family=54)

    freeze = valid_freeze(registry, salt, config, receipt)
    freeze["validation_selection_sha256"] = hashlib.sha256(b"different validation evidence").hexdigest()
    with pytest.raises(ValueError, match="validation-baseline receipts"):
        dynamic.generate_confirmatory_specs(config, registry, freeze, test_salt=salt, compositions_per_family=54)


def test_adversarial_freeze_rejects_power_receipt_metadata_changed_without_digest_update(tmp_path, monkeypatch, fake_github_review_api):
    config = json.loads(dynamic.CONFIG_PATH.read_text(encoding="utf-8"))
    config_path = tmp_path / "dynamic-control.json"
    protocol_path = tmp_path / "protocol.md"
    receipt_path = tmp_path / "power-calculation.json"
    receipt = write_power_receipt(receipt_path)
    config_path.write_text(json.dumps(config, sort_keys=True), encoding="utf-8")
    protocol_path.write_text("independently reviewed protocol", encoding="utf-8")
    monkeypatch.setattr(dynamic, "CONFIG_PATH", config_path)
    monkeypatch.setattr(dynamic, "PROTOCOL_PATH", protocol_path)
    monkeypatch.setattr(dynamic, "POWER_RECEIPT_PATH", receipt_path)
    registry = family_registry()
    salt = bytes(range(32))
    freeze = valid_freeze(registry, salt, config, receipt)
    receipt["baseline_condition_id"] = "FAST_VALIDATION_WINNER"
    receipt_path.write_text(json.dumps(receipt, sort_keys=True), encoding="utf-8")

    with pytest.raises(ValueError, match="planner, pilot evidence"):
        dynamic.generate_confirmatory_specs(config, registry, freeze, test_salt=salt, compositions_per_family=54)


def test_freeze_rejects_sample_size_split_or_resource_cap_drift(tmp_path, monkeypatch, fake_github_review_api):
    config = json.loads(dynamic.CONFIG_PATH.read_text(encoding="utf-8"))
    config_path = tmp_path / "dynamic-control.json"
    protocol_path = tmp_path / "protocol.md"
    receipt_path = tmp_path / "power-calculation.json"
    receipt = write_power_receipt(receipt_path)
    config_path.write_text(json.dumps(config, sort_keys=True), encoding="utf-8")
    protocol_path.write_text("independently reviewed protocol", encoding="utf-8")
    monkeypatch.setattr(dynamic, "CONFIG_PATH", config_path)
    monkeypatch.setattr(dynamic, "PROTOCOL_PATH", protocol_path)
    monkeypatch.setattr(dynamic, "POWER_RECEIPT_PATH", receipt_path)
    registry = family_registry()
    salt = bytes(range(32))
    freeze = valid_freeze(registry, salt, config, receipt)
    freeze["estimated_gpu_hours"] = 25
    with pytest.raises(ValueError, match="preregistered cap"):
        dynamic.generate_confirmatory_specs(config, registry, freeze, test_salt=salt, compositions_per_family=54)
    freeze["estimated_gpu_hours"] = 12
    freeze["policy_fit_split"] = "confirmatory_test"
    with pytest.raises(ValueError, match="split assignments"):
        dynamic.generate_confirmatory_specs(config, registry, freeze, test_salt=salt, compositions_per_family=54)
