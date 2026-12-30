"""Patch README.md with the latest benchmark results from benchmarks/latest.json.

Usage:
    python scripts/update_readme.py

Replaces the benchmark table in README.md.
Safe to run multiple times — only the section between the sentinel comments is modified.
"""
from __future__ import annotations

import json
import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).parent.parent
README    = REPO_ROOT / "README.md"
DATA_FILE = REPO_ROOT / "benchmarks" / "latest.json"

SECTION_START = "<!-- BENCHMARK_START -->"
SECTION_END   = "<!-- BENCHMARK_END -->"

DESCRIPTIONS = {
    1: "Recall contains the facts that the question needs",
    2: "A new fact replaces the old one, and the history stays",
    3: "Questions that connect two memories, for example a pet and a city",
    4: "Off-topic questions do not produce invented facts",
    5: "Memories are typed rows, not raw message text",
    6: "Memories stay after a container restart",
    7: "Sessions of one user share memories, different users do not",
    8: "Bad input gives a 4xx response, and the service continues to work",
    9: "Data is available immediately after `POST /turns`",
    10: "Status codes and response shapes of the endpoints",
}


def _load_data() -> dict:
    if not DATA_FILE.exists():
        print(f"ERROR: {DATA_FILE} not found. Run pytest tests/integration/test_benchmark.py first.")
        sys.exit(1)
    with open(DATA_FILE) as f:
        return json.load(f)


def _build_section(data: dict) -> str:
    run_at   = data["run_at"][:19].replace("T", " ") + " UTC"
    overall  = data["overall"]
    cats     = data["categories"]

    lines = [
        SECTION_START,
        "",
        f"Last run: {run_at}. Overall: **{overall['passed']}/{overall['total']} ({overall['pct']})**.",
        "",
        "| Category | Passed | What it checks |",
        "|---|---|---|",
    ]
    lines += [f"| {c['name']} | {c['passed']}/{c['total']} | {DESCRIPTIONS.get(c['number'], '')} |" for c in cats]
    lines += ["", SECTION_END]
    return "\n".join(lines)


def _patch_readme(section: str) -> None:
    text = README.read_text(encoding="utf-8") if README.exists() else ""

    if SECTION_START in text and SECTION_END in text:
        # Replace existing section
        before = text[: text.index(SECTION_START)]
        after  = text[text.index(SECTION_END) + len(SECTION_END):]
        new_text = before + section + after
    else:
        # Append at end
        new_text = text.rstrip("\n") + "\n\n" + section + "\n"

    README.write_text(new_text, encoding="utf-8")
    print(f"✓ README.md updated ({len(new_text):,} chars)")


def main() -> None:
    data    = _load_data()
    section = _build_section(data)
    _patch_readme(section)

    overall = data["overall"]
    print(f"  Overall: {overall['passed']}/{overall['total']} ({overall['pct']})")


if __name__ == "__main__":
    main()
