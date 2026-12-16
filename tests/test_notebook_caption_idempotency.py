"""Regression tests for generated notebook figure interpretations."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "rebuild_notebook_lessons", ROOT / "scripts" / "rebuild_notebook_lessons.py"
)
assert SPEC and SPEC.loader
LESSONS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(LESSONS)


def test_spanish_figure_interpretation_rebuild_is_idempotent(tmp_path: Path) -> None:
    notebook_path = (
        tmp_path / "notebooks" / "es" / "01-fast-event-control"
        / "01-the-problem-and-the-data.ipynb"
    )
    notebook_path.parent.mkdir(parents=True)
    repeated_caption = (
        "El gráfico 1, nivel 1, resume admisión por guardas y finalización verificada "
        "para C01 en el estudio de efectos de archivo registrados y carreras de "
        "revisiones obsoletas. El denominador contiene episodios verificados y conserva "
        "los fallos. Los casos diseñados no estiman incidentes reales ni el rendimiento "
        "en software inédito."
    )
    notebook = {
        "cells": [
            {"cell_type": "code", "source": ["plot_core_success = True\ndisplay(Image(data=image))\n"], "metadata": {}},
            {
                "cell_type": "markdown",
                "source": [f"{repeated_caption}\n\n{repeated_caption}\n"],
                "metadata": {},
            },
            {
                "cell_type": "markdown",
                "source": [f"{repeated_caption}\n"],
                "metadata": {},
            },
        ],
        "metadata": {"caos": {"topic": "01-fast-event-control", "level": 1}},
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    notebook_path.write_text(json.dumps(notebook, ensure_ascii=False), encoding="utf-8")

    LESSONS.enrich_figure_explanations(tmp_path)
    first = json.loads(notebook_path.read_text(encoding="utf-8"))
    first_markdown = [
        "".join(cell.get("source", []))
        for cell in first["cells"]
        if cell["cell_type"] == "markdown"
    ]
    assert not any("gráfico 1" in text.lower() for text in first_markdown)
    assert len(first_markdown) == 2
    assert "éxito por familia" in first_markdown[0]
    assert "Medida nueva:" in first_markdown[0]
    assert "La finalización de C01" in first_markdown[1]
    assert "En el nivel 1" not in first_markdown[0]
    assert [cell["cell_type"] for cell in first["cells"]] == ["markdown", "code", "markdown"]

    LESSONS.enrich_figure_explanations(tmp_path)
    second = json.loads(notebook_path.read_text(encoding="utf-8"))
    second_markdown = [
        "".join(cell.get("source", []))
        for cell in second["cells"]
        if cell["cell_type"] == "markdown"
    ]
    assert second_markdown == first_markdown


def test_notebook_figures_have_no_level_and_code_step_boilerplate() -> None:
    forbidden = (
        "panel calculates the declared",
        "the code step is",
        "plot executes the step",
        "remains descriptive evidence from the declared task family",
        "el paso de código es",
        "ejecuta el paso comparar",
        "es evidencia descriptiva de la familia declarada",
    )
    for path in (ROOT / "notebooks").glob("*/*/*.ipynb"):
        notebook = json.loads(path.read_text(encoding="utf-8"))
        markdown = "\n".join(
            "".join(cell.get("source", []))
            for cell in notebook["cells"]
            if cell.get("cell_type") == "markdown"
        ).casefold()
        assert not any(phrase in markdown for phrase in forbidden), path


def test_matched_xgboost_run_follows_policy_aggregate_in_both_languages() -> None:
    for topic in ("02-learned-action-policies", "03-sequential-control"):
        for language in ("en", "es"):
            path = ROOT / "notebooks" / language / topic / "03-prior-methods-comparison.ipynb"
            notebook = json.loads(path.read_text(encoding="utf-8"))
            sources = [
                "".join(cell.get("source", []))
                for cell in notebook["cells"]
                if cell["cell_type"] == "code"
            ]
            aggregate = next(i for i, source in enumerate(sources) if "fresh_runs = {primary_id: primary_result" in source)
            comparator = next(i for i, source in enumerate(sources) if 'state_art_policy = make_policy("M04"' in source)
            assert aggregate < comparator, f"M04 must follow the matched aggregate in {language}/{topic}"


def test_level3_method_crosswalk_matches_frozen_evidence_and_fresh_run() -> None:
    for language in ("en", "es"):
        for topic, methods in LESSONS.LEVEL3_EVIDENCE_METHODS.items():
            path = ROOT / "notebooks" / language / topic / "03-prior-methods-comparison.ipynb"
            notebook = json.loads(path.read_text(encoding="utf-8"))
            assert notebook["metadata"]["caos"]["methods"] == list(methods)
            code = "\n".join(
                "".join(cell.get("source", []))
                for cell in notebook["cells"]
                if cell["cell_type"] == "code"
            )
            assert f"selected_methods = trace_methods = {list(methods)!r}" in code
            expected_primary, expected_secondary = LESSONS.CASE_METHODS[topic]
            assert f"primary_id = {expected_primary!r}" in code
            assert f"secondary_id = {expected_secondary!r}" in code
            if topic == "04-deliberation-allocation":
                markdown = " ".join(
                    "".join(cell.get("source", []))
                    for cell in notebook["cells"]
                    if cell["cell_type"] == "markdown"
                )
                assert "M12 is not a published method" in markdown or "M12 no es un método publicado" in markdown
