"""The repository gate must enforce both content bars and keep scopes separate."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("neuraxis_product_gates", ROOT / "scripts" / "check_product_gates.py")
assert SPEC is not None and SPEC.loader is not None
GATES = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GATES)


def test_source_scope_requires_both_depth_and_coverage_checks(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(GATES, "run", lambda label, command, cwd=ROOT, env=None: calls.append((label, command)))
    monkeypatch.setattr(sys, "argv", ["check_product_gates.py", "--scope", "source"])
    monkeypatch.setenv("CAOS_TEMP_ROOT", str(tmp_path))

    assert GATES.main() == 0

    checks = {label: command for label, command in calls}
    assert checks["manuscript content depth and coverage"] == [sys.executable, "scripts/check_manuscript_depth.py", "."]
    assert checks["notebook content depth and coverage"] == [sys.executable, "scripts/check_notebook_depth.py", "."]


def test_frontend_scope_does_not_run_source_or_notebook_gates(monkeypatch):
    calls = []
    monkeypatch.setattr(GATES, "run", lambda label, command, cwd=ROOT, env=None: calls.append((label, command)))
    monkeypatch.setattr(sys, "argv", ["check_product_gates.py", "--scope", "frontend"])
    monkeypatch.delenv("CAOS_TEMP_ROOT", raising=False)

    assert GATES.main() == 0
    assert [label for label, _ in calls] == ["frontend formatting", "frontend tests", "frontend production build"]


def test_content_depth_is_local_and_not_repeated_in_ci_or_release_workflows():
    expected = {
        "python scripts/check_manuscript_depth.py .",
        "python scripts/check_notebook_depth.py .",
    }
    ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    release = (ROOT / ".github/workflows/build-release.yml").read_text(encoding="utf-8")
    assert all(command not in ci for command in expected)
    assert all(command not in release for command in expected)
    assert "python scripts/package_static.py" in release


def test_release_verification_documents_local_content_qualification():
    source = (ROOT / "docs/release-verification.md").read_text(encoding="utf-8")
    assert "Scientific checks are local pre-promotion evidence" in source
    assert "static release workflow only builds and packages" in source
