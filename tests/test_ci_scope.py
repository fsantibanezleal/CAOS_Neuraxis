from __future__ import annotations

import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("ci_scope", ROOT / "scripts" / "ci_scope.py")
assert SPEC and SPEC.loader
ci_scope = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ci_scope)


def test_content_changes_select_documentation_gates_only():
    assert ci_scope.classify(["docs/introduction.md", "notebooks/en/topic/lesson.ipynb"]) == {
        "full": False,
        "content": True,
        "frontend": False,
        "release": False,
        "scan_all": False,
    }


def test_root_project_documentation_selects_content_gates():
    assert ci_scope.classify(["CONTRIBUTING.md", "README.md"]) == {
        "full": False,
        "content": True,
        "frontend": False,
        "release": False,
        "scan_all": False,
    }


def test_frontend_changes_select_frontend_gates_only():
    assert ci_scope.classify(["frontend/src/app.tsx", "frontend/package-lock.json"]) == {
        "full": False,
        "content": False,
        "frontend": True,
        "release": True,
        "scan_all": False,
    }


def test_frontend_svg_uses_frontend_lane_but_other_svgs_use_full_lane():
    assert ci_scope.classify(["frontend/public/diagram.svg"]) == {
        "full": False,
        "content": False,
        "frontend": True,
        "release": True,
        "scan_all": False,
    }
    assert ci_scope.classify(["docs/architecture/system.svg"]) == {
        "full": True,
        "content": False,
        "frontend": False,
        "release": False,
        "scan_all": False,
    }


def test_frontend_build_inputs_select_the_frontend_lane():
    for path in ("content/executive.json", "VERSION", "product.json", "scripts/ci_scope.py"):
        assert ci_scope.classify([path])["frontend"] is True
    assert ci_scope.classify(["content/executive.json"]) == {
        "full": False,
        "content": True,
        "frontend": True,
        "release": True,
        "scan_all": False,
    }
    assert ci_scope.classify(["scripts/ci_scope.py", "tests/test_ci_scope.py"]) == {
        "full": True,
        "content": False,
        "frontend": True,
        "release": True,
        "scan_all": False,
    }


def test_mixed_content_and_frontend_changes_select_both_lanes():
    assert ci_scope.classify(["docs/architecture.md", "frontend/src/app.tsx"]) == {
        "full": False,
        "content": True,
        "frontend": True,
        "release": True,
        "scan_all": False,
    }
    assert ci_scope.classify(["docs/design/SDD.md", "frontend/src/app.tsx"]) == {
        "full": True,
        "content": False,
        "frontend": True,
        "release": True,
        "scan_all": False,
    }


def test_unknown_or_empty_change_set_fails_closed():
    expected = {"full": True, "content": False, "frontend": False, "release": True, "scan_all": False}
    assert ci_scope.classify(["unknown/new-file.txt"]) == expected
    assert ci_scope.classify(["product.json"]) == {
        "full": False,
        "content": False,
        "frontend": True,
        "release": True,
        "scan_all": False,
    }
    assert ci_scope.classify(["docs/design/SDD.md"]) == {
        "full": True,
        "content": False,
        "frontend": False,
        "release": False,
        "scan_all": False,
    }
    assert ci_scope.classify(["docs/design/features/static-release/requirements.md"]) == {
        "full": True,
        "content": False,
        "frontend": False,
        "release": False,
        "scan_all": False,
    }
    assert ci_scope.classify([]) == {**expected, "scan_all": True}
    assert ci_scope.classify(["\nmalformed-path"], force_full=False) == {
        "full": True,
        "content": False,
        "frontend": False,
        "release": True,
        "scan_all": True,
    }
    assert ci_scope.classify(["frontend/src/app.tsx"], force_full=True) == {
        "full": True,
        "content": False,
        "frontend": False,
        "release": True,
        "scan_all": True,
    }


def test_missing_or_unreachable_base_fails_closed():
    assert ci_scope.changed_paths("", "HEAD", ROOT) is None
    assert ci_scope.changed_paths("f" * 40, "HEAD", ROOT) is None
