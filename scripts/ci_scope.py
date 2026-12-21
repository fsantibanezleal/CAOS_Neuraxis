#!/usr/bin/env python3
"""Select the frontend and static-release build and text-scan scope for hosted CI.

Product suites, notebook execution and scientific qualification run locally.
The main release packager validates the committed artifact matrix once. Unknown
paths or an unavailable diff make the text guard scan every tracked file.
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

CONTENT_FILES = {"README.md", "CONTRIBUTING.md", "CHANGELOG.md"}
FRONTEND_INPUTS = {"VERSION", "product.json"}


def classify(paths: list[str], force_full: bool = False) -> dict[str, bool]:
    if force_full or not paths:
        return {"full": True, "content": False, "frontend": False, "release": True, "scan_all": True}
    content = False
    frontend = False
    full = False
    release = False
    for raw in paths:
        if "\n" in raw or "\r" in raw:
            return {"full": True, "content": False, "frontend": False, "release": True, "scan_all": True}
        path = raw.replace("\\", "/")
        if path.startswith("./"):
            path = path[2:]
        if path.startswith("docs/design/"):
            full = True
            continue
        if path.lower().endswith(".svg") and not path.startswith("frontend/"):
            full = True
            continue
        if path in CONTENT_FILES or path.startswith(("docs/", "manuscripts/", "notebooks/")):
            content = True
        elif path.startswith("frontend/"):
            frontend = True
        elif path.startswith("content/"):
            content = True
            frontend = True
        elif path in FRONTEND_INPUTS:
            frontend = True
        elif path == "scripts/ci_scope.py":
            frontend = True
        else:
            full = True
            release = True
    return {
        "full": full,
        "content": content,
        "frontend": frontend,
        "release": release or frontend,
        "scan_all": False,
    }


def changed_paths(base: str, head: str, root: Path) -> list[str] | None:
    if not base or not head or set(base) == {"0"} or set(head) == {"0"}:
        return None
    try:
        result = subprocess.run(
            ["git", "diff", "--name-only", "-z", f"{base}...{head}"],
            cwd=root,
            capture_output=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError, UnicodeDecodeError):
        return None
    return [p for p in result.stdout.decode("utf-8", errors="strict").split("\0") if p]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="")
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--manual", action="store_true")
    parser.add_argument("--github-output")
    args = parser.parse_args()
    paths = None if args.manual else changed_paths(args.base, args.head, Path.cwd())
    scope = classify(paths or [], force_full=paths is None)
    if args.manual:
        scope["frontend"] = True
    if args.github_output:
        with Path(args.github_output).open("a", encoding="utf-8", newline="\n") as output:
            for key, value in scope.items():
                output.write(f"{key}={'true' if value else 'false'}\n")
    print("CI scope: " + ("full" if scope["full"] else ", ".join(k for k in ("content", "frontend") if scope[k])))
    print("Repository-wide text scans: " + ("all tracked files" if scope["scan_all"] else "changed files"))
    print("Static release build: " + ("required" if scope["release"] else "skipped"))
    if paths is None:
        print("Base/head diff unavailable or manual dispatch; selecting full validation.")
    else:
        print(f"Classified {len(paths)} changed path(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
