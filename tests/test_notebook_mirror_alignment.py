import json
from pathlib import Path

from scripts.align_notebook_mirrors import align_pair


def _notebook(*cells):
    return {"cells": list(cells)}


def _markdown(text):
    return {"cell_type": "markdown", "source": [text]}


def _code(text):
    return {"cell_type": "code", "source": [text], "outputs": []}


def test_mirror_alignment_preserves_asymmetric_authored_captions(tmp_path: Path):
    en = tmp_path / "en.ipynb"
    es = tmp_path / "es.ipynb"
    en_doc = _notebook(_code("x = 1"), _markdown("The verified C01 outcome is shown above."), _code("print(x)"))
    es_doc = _notebook(_code("x = 1"), _code("print(x)"))
    en.write_text(json.dumps(en_doc), encoding="utf-8")
    es.write_text(json.dumps(es_doc), encoding="utf-8")

    align_pair(en, es)

    aligned_en = json.loads(en.read_text(encoding="utf-8"))
    aligned_es = json.loads(es.read_text(encoding="utf-8"))
    assert [cell["cell_type"] for cell in aligned_en["cells"] if cell["cell_type"] == "code"] == ["code", "code"]
    assert [cell["cell_type"] for cell in aligned_es["cells"] if cell["cell_type"] == "code"] == ["code", "code"]
    assert any("verified C01 outcome" in "".join(cell.get("source", [])) for cell in aligned_en["cells"])


def test_mirror_alignment_merges_surplus_prose_only_when_both_sides_have_it(tmp_path: Path):
    en = tmp_path / "en.ipynb"
    es = tmp_path / "es.ipynb"
    en_doc = _notebook(_markdown("EN one"), _markdown("EN two"), _code("x = 1"))
    es_doc = _notebook(_markdown("ES one"), _code("x = 1"))
    en.write_text(json.dumps(en_doc), encoding="utf-8")
    es.write_text(json.dumps(es_doc), encoding="utf-8")

    align_pair(en, es)

    aligned_en = json.loads(en.read_text(encoding="utf-8"))
    assert "EN one\n\nEN two" in "\n".join("".join(cell.get("source", [])) for cell in aligned_en["cells"])
