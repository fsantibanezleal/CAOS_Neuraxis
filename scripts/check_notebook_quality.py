"""Reject notebook artifacts that are mismatched, templated, or unrendered."""

from __future__ import annotations

import json
import re
from pathlib import Path

from rebuild_notebook_lessons import CASE_METHODS, LEVEL3_EVIDENCE_METHODS

ROOT = Path(__file__).resolve().parents[1]
BAD_PROSE = re.compile(
    r"(?:^|\n)\s*(?:Chart \d+, lesson level|For chart \d+|Read chart \d+|"
    r"El gr[aá]fico \d+, nivel|Para el gr[aá]fico \d+|Lee el gr[aá]fico \d+|"
    r"Evidence analysis \d+)\b",
    re.IGNORECASE,
)
BAD_RENDER = ("<Figure ", "threshold 1; 01", "scripts/run_notebooks; py")


def _source(cell: dict) -> str:
    value = cell.get("source", "")
    return "".join(value) if isinstance(value, list) else value


def _images(cell: dict) -> bool:
    return any(
        isinstance(output.get("data"), dict)
        and ("image/png" in output["data"] or "image/svg+xml" in output["data"])
        for output in cell.get("outputs", [])
    )


def validate(root: Path = ROOT) -> list[str]:
    problems: list[str] = []
    notebooks = sorted(
        path
        for language in ("en", "es")
        for path in (root / "notebooks" / language).glob("*/*.ipynb")
    )
    if len(notebooks) != 38:
        problems.append(f"expected 38 bilingual notebooks, found {len(notebooks)}")
    for path in notebooks:
        relative = path.relative_to(root).as_posix()
        try:
            raw = path.read_bytes()
            document = json.loads(raw.decode("utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            problems.append(f"{relative}: invalid UTF-8 notebook JSON ({error})")
            continue
        language, topic, _ = path.relative_to(root / "notebooks").parts
        if language == "es" and "\ufffd" in raw.decode("utf-8"):
            problems.append(f"{relative}: replacement character indicates damaged Spanish text")
        cells = document.get("cells", [])
        text = "\n".join(_source(cell) for cell in cells)
        if BAD_PROSE.search(text):
            problems.append(f"{relative}: stale generated chart/analysis boilerplate remains")
        for marker in BAD_RENDER:
            if marker in text:
                problems.append(f"{relative}: malformed notebook text {marker!r}")

        level = int(path.name[:2])
        selected = None
        for cell in cells:
            match = re.search(r"(?m)^selected_methods\s*=\s*trace_methods\s*=\s*(\[[^\n]+\])", _source(cell))
            if match:
                selected = json.loads(match.group(1).replace("'", '"'))
                break
        expected = (
            list(LEVEL3_EVIDENCE_METHODS[topic])
            if level == 3
            else list(CASE_METHODS[topic])
        )
        if level == 4:
            expected = ["M11", "M12"]
        if selected != expected:
            problems.append(f"{relative}: evidence methods {selected!r} do not match topic mapping {expected!r}")
        if not any(method in text for method in CASE_METHODS[topic]):
            problems.append(f"{relative}: topic's actual methods are absent from lesson text")

        for index, cell in enumerate(cells):
            if cell.get("cell_type") != "code":
                continue
            source = _source(cell)
            renders_figure = "display(Image(data=" in source or ".savefig(" in source
            if renders_figure and not _images(cell):
                problems.append(f"{relative}: figure code cell {index} has no saved PNG/SVG output")
            if any(marker in "".join(str(output.get("data", {}).get("text/plain", "")) for output in cell.get("outputs", []))
                   for marker in BAD_RENDER[:1]):
                problems.append(f"{relative}: figure output is an unrendered repr")
    return problems


def main() -> int:
    problems = validate()
    if problems:
        print("notebook quality: FAIL")
        for problem in problems:
            print(f" - {problem}")
        return 1
    print("notebook quality: PASS (38 bilingual notebooks; topic mappings, UTF-8, prose and figures checked)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
