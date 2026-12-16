from __future__ import annotations

import json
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


def test_exposure_lesson_describes_the_installed_reflexmesh_release():
    root = Path(__file__).resolve().parents[1]
    requirement = next(
        item for item in (root / "notebooks" / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if item.startswith("reflexmesh==")
    )
    installed_version = requirement.partition("==")[2]
    expected = f"Reflexmesh {installed_version}"
    for language, phrase in (("en", "environment uses"), ("es", "entorno usa")):
        path = root / "notebooks" / language / "04-deliberation-allocation" / "04-resource-versioned-metacontrol.ipynb"
        notebook = json.loads(path.read_text(encoding="utf-8"))
        markdown = "\n".join(
            "".join(cell.get("source", []))
            for cell in notebook["cells"]
            if cell.get("cell_type") == "markdown"
        )
        exposure = next(line for line in markdown.splitlines() if "synthetic-exposure-capture/1.0.0" in line)
        assert expected in exposure
        assert phrase in exposure
        assert "0.1.4" not in exposure
