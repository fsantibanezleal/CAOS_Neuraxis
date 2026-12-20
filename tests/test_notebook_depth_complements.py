"""The content-bar supplement must add prose without rebuilding notebook evidence."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "notebook_lessons", ROOT / "scripts" / "complete_notebook_lessons.py"
)
assert SPEC and SPEC.loader
LESSONS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(LESSONS)


def test_depth_complements_are_idempotent_and_preserve_saved_outputs(tmp_path: Path) -> None:
    original_code = {
        "cell_type": "code",
        "execution_count": 1,
        "metadata": {},
        "source": ["print('kept')\n"],
        "outputs": [{"output_type": "stream", "name": "stdout", "text": ["kept\n"]}],
    }
    topics = list(LESSONS.DEPTH_INTERPRETATION)
    paths = []
    for topic in topics:
        for language in ("en", "es"):
            levels = (1, 2, 3) if (topic, language) in {
                ("04-deliberation-allocation", "es")
            } else (2, 3)
            for level in levels:
                name = {
                    1: "01-the-problem-and-the-data.ipynb",
                    2: "02-the-method-in-practice.ipynb",
                    3: "03-prior-methods-comparison.ipynb",
                }[level]
                path = tmp_path / "notebooks" / language / topic / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps({
                    "cells": [
                        {"cell_type": "markdown", "metadata": {},
                         "source": ["## Results\n"] if language == "en" else ["## Resultados\n"]},
                        original_code,
                    ],
                    "metadata": {},
                    "nbformat": 4,
                    "nbformat_minor": 5,
                }), encoding="utf-8")
                paths.append(path)

    expected = len(topics) * 2 * 2 + 1
    assert LESSONS.append_depth_complements(tmp_path) == expected
    first = {path: json.loads(path.read_text(encoding="utf-8")) for path in paths}
    assert LESSONS.append_depth_complements(tmp_path) == 0

    for path in paths:
        notebook = json.loads(path.read_text(encoding="utf-8"))
        assert original_code in notebook["cells"]
        assert sum(cell["cell_type"] == "code" for cell in notebook["cells"]) == 1
        assert len(notebook["cells"]) == len(first[path]["cells"])
        assert any("neuraxis-content-bar-" in " ".join(cell.get("metadata", {}).get("tags", []))
                   for cell in notebook["cells"])


def test_comparison_additions_are_distinct_from_methods_lessons() -> None:
    for topic, languages in LESSONS.DEPTH_COMPARISON_LESSON.items():
        for language, prose in languages.items():
            assert prose not in LESSONS.DEPTH_INTERPRETATION[topic][language]
            assert len(prose.split()) >= 80


def test_cli_defaults_to_the_non_rebuilding_additive_path(monkeypatch, tmp_path: Path) -> None:
    calls = []
    monkeypatch.setattr(LESSONS, "append_depth_complements", lambda root: calls.append(("add", root)) or 0)
    monkeypatch.setattr(LESSONS, "complete", lambda root: calls.append(("rebuild", root)) or 0)

    assert LESSONS.main([str(tmp_path)]) == 0
    assert calls == [("add", tmp_path.resolve())]


def test_spanish_c01_extension_uses_specific_resource_version_language() -> None:
    prose = LESSONS.DEPTH_INTERPRETATION["01-fast-event-control"]["es"]
    assert "una versión del recurso" in prose
    assert "fixture" not in prose.casefold()
