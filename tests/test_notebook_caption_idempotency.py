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
        "revisiones obsoletas. Para el gráfico 1 de nivel 1, el denominador de efectos "
        "de archivo registrados y carreras de revisiones obsoletas contiene los episodios "
        "C01 cargados arriba y verificados con hashes del manifiesto; conserva los fallos. "
        "Los casos diseñados C01 del gráfico 1 de nivel 1 no estiman incidentes reales "
        "ni rendimiento en software inédito. Lee el gráfico junto con la traza y la "
        "poscondición verificada antes de atribuir una mejora al controlador."
    )
    notebook = {
        "cells": [
            {"cell_type": "code", "source": ["display(Image(data=image))\n"], "metadata": {}},
            {
                "cell_type": "markdown",
                "source": [f"{repeated_caption}\n\n{repeated_caption}\n"],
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
    first_markdown = "".join(first["cells"][1]["source"])
    assert first_markdown.count("El gráfico 1, nivel 1, resume") == 1

    LESSONS.enrich_figure_explanations(tmp_path)
    second = json.loads(notebook_path.read_text(encoding="utf-8"))
    second_markdown = "".join(second["cells"][1]["source"])
    assert second_markdown == first_markdown
