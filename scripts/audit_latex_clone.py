#!/usr/bin/env python3
"""Audit basic gates for a recovered paper LaTeX clone."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


LOG_BAD_PATTERNS = {
    "fatal error": re.compile(r"Fatal error|Fatal Package|Emergency stop", re.IGNORECASE),
    "undefined control sequence": re.compile(r"Undefined control sequence", re.IGNORECASE),
    "undefined refs/cites": re.compile(r"(undefined references|undefined citations|Citation .* undefined|Reference .* undefined)", re.IGNORECASE),
    "missing glyph": re.compile(r"Missing character: There is no", re.IGNORECASE),
}

WRAPPER_PATTERNS = {
    "pdfpages package": re.compile(r"\\usepackage(?:\[[^\]]*\])?\{pdfpages\}"),
    "includepdf command": re.compile(r"\\includepdf(?:\[[^\]]*\])?\{"),
    "raw extraction dump": re.compile(r"Source Plain Text Extraction|Source Layout Text Extraction|RecoveredText|original_layout|original_plain|\\begin\{Verbatim\}", re.IGNORECASE),
}


def count(pattern: str, text: str) -> int:
    return len(re.findall(pattern, text, flags=re.MULTILINE))


def fail_if_mismatch(name: str, actual: int, expected: int | None, failures: list[str]) -> None:
    if expected is not None and actual != expected:
        failures.append(f"{name}: expected {expected}, found {actual}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tex", type=Path, help="LaTeX file to audit")
    parser.add_argument("--mode", choices=["rough", "full"], required=True)
    parser.add_argument("--log", type=Path, help="Compile log to audit")
    parser.add_argument("--expected-equations", type=int)
    parser.add_argument("--expected-refs", type=int)
    parser.add_argument("--expected-graphics", type=int)
    parser.add_argument("--min-tables", type=int)
    args = parser.parse_args()

    failures: list[str] = []
    tex_path = args.tex
    if not tex_path.exists():
        print(f"FAIL: missing tex file: {tex_path}", file=sys.stderr)
        return 2

    text = tex_path.read_text(encoding="utf-8", errors="replace")
    graphics = count(r"\\includegraphics(?:\[[^\]]*\])?\{", text)
    equations = count(r"\\begin\{equation\*?\}", text)
    refs = count(r"\\bibitem(?:\[[^\]]*\])?\{", text)
    tables = count(r"\\begin\{(?:tabular|tabularx|longtable)\}", text)

    fail_if_mismatch("equations", equations, args.expected_equations, failures)
    fail_if_mismatch("references", refs, args.expected_refs, failures)
    fail_if_mismatch("graphics", graphics, args.expected_graphics, failures)
    if args.min_tables is not None and tables < args.min_tables:
        failures.append(f"tables: expected at least {args.min_tables}, found {tables}")

    if args.mode == "rough" and graphics != 0:
        failures.append(f"rough mode must have 0 includegraphics, found {graphics}")
    if args.mode == "full" and args.expected_graphics is None:
        failures.append("full mode should set --expected-graphics from the figure/table manifest")

    for label, pattern in WRAPPER_PATTERNS.items():
        if pattern.search(text):
            failures.append(f"wrapper/dump pattern found: {label}")

    missing_assets: list[str] = []
    for match in re.finditer(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}", text):
        asset = match.group(1)
        asset_path = (tex_path.parent / asset).resolve()
        if not asset_path.exists():
            missing_assets.append(asset)
    if missing_assets:
        preview = ", ".join(missing_assets[:10])
        suffix = "" if len(missing_assets) <= 10 else f", ... ({len(missing_assets)} total)"
        failures.append(f"missing graphics assets: {preview}{suffix}")

    if args.log:
        if not args.log.exists():
            failures.append(f"missing log file: {args.log}")
        else:
            log_text = args.log.read_text(encoding="utf-8", errors="replace")
            for label, pattern in LOG_BAD_PATTERNS.items():
                if pattern.search(log_text):
                    failures.append(f"log contains {label}")

    print(f"tex: {tex_path}")
    print(f"mode: {args.mode}")
    print(f"includegraphics: {graphics}")
    print(f"equation environments: {equations}")
    print(f"bibitems: {refs}")
    print(f"editable tables: {tables}")

    if failures:
        print("FAIL")
        for item in failures:
            print(f"- {item}")
        return 1

    print("PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
