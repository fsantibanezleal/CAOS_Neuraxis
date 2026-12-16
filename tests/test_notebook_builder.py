from __future__ import annotations

import runpy
from pathlib import Path


def test_notebook_authoring_uses_the_environment_requirement_pins():
    root = Path(__file__).resolve().parents[1]
    requirements = [
        line.strip()
        for line in (root / "notebooks" / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    namespace = runpy.run_path(str(root / "scripts" / "build_notebooks.py"))
    assert namespace["PACKAGES"] == requirements
