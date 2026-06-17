#!/usr/bin/env python3
"""Batch-create compliant rough LaTeX clones for raw reference PDFs.

This script is intentionally conservative:
- it never overwrites existing clone.tex/main.tex files;
- it writes clone_rough.tex/pdf/log and RECOVERY_NOTES_ROUGH.md;
- it removes all \\includegraphics commands from rough outputs;
- it falls back to a text-only pdftotext reconstruction when an existing clone
  cannot compile or pass the rough mechanical audit.
"""

from __future__ import annotations

import argparse
import csv
import re
import shutil
import subprocess
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parent
AUDIT_SCRIPT = SCRIPT_DIR / "audit_latex_clone.py"


@dataclass
class PdfJob:
    folder: Path
    pdf: Path


@dataclass
class BuildResult:
    method: str
    compile_code: int
    audit_code: int
    equations: int
    refs: int
    tables: int
    graphics: int
    page_count: str
    notes: str


def run(args: list[str], cwd: Path | None = None, timeout: int | None = None) -> tuple[int, str]:
    proc = subprocess.run(
        args,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return proc.returncode, proc.stdout


def parse_pdfinfo(output: str) -> dict[str, str]:
    info: dict[str, str] = {}
    for line in output.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            info[key.strip()] = value.strip()
    return info


def count_tex(pattern: str, text: str) -> int:
    return len(re.findall(pattern, text, flags=re.MULTILINE))


def find_jobs(reference_root: Path) -> list[PdfJob]:
    jobs: list[PdfJob] = []
    for folder in sorted(p for p in reference_root.iterdir() if p.is_dir()):
        pdfs = sorted(p for p in folder.glob("*.pdf") if p.is_file())
        for pdf in pdfs:
            jobs.append(PdfJob(folder=folder, pdf=pdf))
    return jobs


def normalize_for_text(text: str) -> str:
    replacements = {
        "\x00": "",
        "\u00a0": " ",
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "--",
        "\u2014": "---",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2212": "-",
        "\ufb00": "ff",
        "\ufb01": "fi",
        "\ufb02": "fl",
        "\ufb03": "ffi",
        "\ufb04": "ffl",
    }
    return "".join(replacements.get(ch, ch) for ch in text)


MATH_CHAR_MAP = {
    "α": r"\ensuremath{\alpha}",
    "β": r"\ensuremath{\beta}",
    "γ": r"\ensuremath{\gamma}",
    "δ": r"\ensuremath{\delta}",
    "ε": r"\ensuremath{\epsilon}",
    "ζ": r"\ensuremath{\zeta}",
    "η": r"\ensuremath{\eta}",
    "θ": r"\ensuremath{\theta}",
    "ϑ": r"\ensuremath{\vartheta}",
    "ι": r"\ensuremath{\iota}",
    "κ": r"\ensuremath{\kappa}",
    "λ": r"\ensuremath{\lambda}",
    "μ": r"\ensuremath{\mu}",
    "ν": r"\ensuremath{\nu}",
    "ξ": r"\ensuremath{\xi}",
    "π": r"\ensuremath{\pi}",
    "ρ": r"\ensuremath{\rho}",
    "σ": r"\ensuremath{\sigma}",
    "τ": r"\ensuremath{\tau}",
    "υ": r"\ensuremath{\upsilon}",
    "φ": r"\ensuremath{\phi}",
    "χ": r"\ensuremath{\chi}",
    "ψ": r"\ensuremath{\psi}",
    "ω": r"\ensuremath{\omega}",
    "Γ": r"\ensuremath{\Gamma}",
    "Δ": r"\ensuremath{\Delta}",
    "Θ": r"\ensuremath{\Theta}",
    "Λ": r"\ensuremath{\Lambda}",
    "Ξ": r"\ensuremath{\Xi}",
    "Π": r"\ensuremath{\Pi}",
    "Σ": r"\ensuremath{\Sigma}",
    "Φ": r"\ensuremath{\Phi}",
    "Ψ": r"\ensuremath{\Psi}",
    "Ω": r"\ensuremath{\Omega}",
    "≤": r"\ensuremath{\leq}",
    "≥": r"\ensuremath{\geq}",
    "≠": r"\ensuremath{\neq}",
    "≈": r"\ensuremath{\approx}",
    "≃": r"\ensuremath{\simeq}",
    "≜": r"\ensuremath{\triangleq}",
    "∈": r"\ensuremath{\in}",
    "∉": r"\ensuremath{\notin}",
    "∅": r"\ensuremath{\emptyset}",
    "⊂": r"\ensuremath{\subset}",
    "⊆": r"\ensuremath{\subseteq}",
    "⊃": r"\ensuremath{\supset}",
    "⊇": r"\ensuremath{\supseteq}",
    "∪": r"\ensuremath{\cup}",
    "∩": r"\ensuremath{\cap}",
    "∑": r"\ensuremath{\sum}",
    "∏": r"\ensuremath{\prod}",
    "∫": r"\ensuremath{\int}",
    "∞": r"\ensuremath{\infty}",
    "∂": r"\ensuremath{\partial}",
    "∇": r"\ensuremath{\nabla}",
    "∀": r"\ensuremath{\forall}",
    "∃": r"\ensuremath{\exists}",
    "∝": r"\ensuremath{\propto}",
    "∼": r"\ensuremath{\sim}",
    "⊗": r"\ensuremath{\otimes}",
    "⊕": r"\ensuremath{\oplus}",
    "⊤": r"\ensuremath{\top}",
    "×": r"\ensuremath{\times}",
    "±": r"\ensuremath{\pm}",
    "°": r"\ensuremath{^\circ}",
}


TEX_SPECIAL_MAP = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def tex_escape_text(text: str) -> str:
    text = normalize_for_text(text)
    out: list[str] = []
    for ch in text:
        if ch in MATH_CHAR_MAP:
            out.append(MATH_CHAR_MAP[ch])
            continue
        if ch in TEX_SPECIAL_MAP:
            out.append(TEX_SPECIAL_MAP[ch])
            continue
        code = ord(ch)
        if ch in "\n\t":
            out.append(ch)
            continue
        if code < 32 or code == 0x7F or 0xE000 <= code <= 0xF8FF:
            out.append("?")
            continue
        category = unicodedata.category(ch)
        if category.startswith("M"):
            continue
        if code < 128:
            out.append(ch)
            continue
        normalized = unicodedata.normalize("NFKD", ch)
        ascii_fallback = normalized.encode("ascii", "ignore").decode("ascii")
        if ascii_fallback:
            out.append(tex_escape_text(ascii_fallback))
        else:
            out.append("?")
    return "".join(out)


def first_title_lines(text: str, limit: int = 4) -> list[str]:
    lines: list[str] = []
    for line in text.splitlines():
        cleaned = re.sub(r"\s+", " ", line).strip()
        if not cleaned:
            continue
        if len(cleaned) < 4:
            continue
        lines.append(cleaned)
        if len(lines) >= limit:
            break
    return lines


def paragraph_blocks(page_text: str) -> list[str]:
    blocks: list[str] = []
    current: list[str] = []
    for raw in page_text.splitlines():
        line = raw.rstrip()
        if not line.strip():
            if current:
                blocks.append("\n".join(current).strip())
                current = []
            continue
        current.append(line)
    if current:
        blocks.append("\n".join(current).strip())
    return blocks


def looks_like_heading(block: str) -> bool:
    one_line = " ".join(block.splitlines()).strip()
    if len(one_line) > 100 or len(one_line) < 3:
        return False
    letters = [ch for ch in one_line if ch.isalpha()]
    if not letters:
        return False
    upper = sum(1 for ch in letters if ch.isupper())
    return upper / max(len(letters), 1) > 0.72


def build_text_only_tex(pdf: Path, clone_dir: Path, raw_text: str, page_count: str) -> str:
    title_candidates = first_title_lines(raw_text)
    title = title_candidates[0] if title_candidates else pdf.stem
    pages = raw_text.replace("\r\n", "\n").replace("\r", "\n").split("\f")

    lines: list[str] = [
        "% !TeX program = xelatex",
        r"\documentclass[11pt]{article}",
        r"\usepackage[margin=0.9in]{geometry}",
        r"\usepackage{fontspec}",
        r"\IfFontExistsTF{DejaVu Serif}{\setmainfont{DejaVu Serif}}{\setmainfont{TeX Gyre Termes}}",
        r"\IfFontExistsTF{DejaVu Sans Mono}{\setmonofont{DejaVu Sans Mono}}{\setmonofont{Latin Modern Mono}}",
        r"\usepackage{amsmath,amssymb,mathtools,bm}",
        r"\usepackage{booktabs,array,longtable}",
        r"\usepackage{xurl}",
        r"\usepackage[colorlinks=true,linkcolor=blue,citecolor=blue,urlcolor=blue]{hyperref}",
        r"\setlength{\parindent}{1.2em}",
        r"\setlength{\parskip}{0.35em}",
        r"\sloppy",
        r"\emergencystretch=3em",
        rf"\title{{{tex_escape_text(title)}}}",
        r"\author{}",
        rf"\date{{Machine rough recovery from `{tex_escape_text(pdf.name)}`}}",
        r"\begin{document}",
        r"\maketitle",
        r"\noindent\textit{Recovery note: this is an automated rough reconstruction from PDF text extraction. Figures are omitted, and dense equations/tables may require manual semantic cleanup before citation-grade use.}",
        "",
    ]

    for idx, page in enumerate(pages, start=1):
        blocks = paragraph_blocks(page)
        if not blocks:
            continue
        lines.append(rf"\section*{{Page {idx}}}")
        for block in blocks:
            flat = re.sub(r"\s+", " ", block).strip()
            if not flat:
                continue
            escaped = tex_escape_text(flat)
            if looks_like_heading(block):
                lines.append(rf"\subsection*{{{escaped}}}")
            elif len(flat) > 2200:
                chunks = re.findall(r".{1,1800}(?:\s+|$)", flat)
                for chunk in chunks:
                    chunk = chunk.strip()
                    if chunk:
                        lines.append(tex_escape_text(chunk) + r"\par")
            else:
                lines.append(escaped + r"\par")
        if idx != len(pages):
            lines.append(r"\clearpage")

    lines.extend([r"\end{document}", ""])
    return "\n".join(lines)


INCLUDEGRAPHICS_RE = re.compile(
    r"\\includegraphics(?:\s*\[[^\]]*\])?\s*\{([^{}]+)\}",
    flags=re.MULTILINE,
)


def sanitize_existing_clone(existing_tex: Path) -> tuple[str, int]:
    text = existing_tex.read_text(encoding="utf-8", errors="replace")
    replaced = 0

    def repl(match: re.Match[str]) -> str:
        nonlocal replaced
        replaced += 1
        path = match.group(1)
        return rf"\RoughOmittedGraphic{{{path}}}"

    text = INCLUDEGRAPHICS_RE.sub(repl, text)

    if r"\begin{document}" in text and r"\RoughOmittedGraphic" not in text.split(r"\begin{document}", 1)[0]:
        macro = (
            "\n"
            r"\providecommand{\RoughOmittedGraphic}[1]{%"
            "\n"
            r"  \par\smallskip\noindent\textit{[Graphic omitted in rough recovery: \detokenize{#1}.]}\par\smallskip"
            "\n"
            r"}"
            "\n"
        )
        text = text.replace(r"\begin{document}", macro + r"\begin{document}", 1)
    if "% !TeX program" not in text[:200]:
        text = "% !TeX program = xelatex\n" + text
    return text, replaced


def write_source_extraction(pdf: Path, clone_dir: Path) -> tuple[str, str]:
    source_dir = clone_dir / "source_extracted"
    figures_dir = clone_dir / "figures"
    source_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)

    code, info_out = run(["pdfinfo", str(pdf)])
    (source_dir / "pdfinfo.txt").write_text(info_out, encoding="utf-8")
    page_count = parse_pdfinfo(info_out).get("Pages", "?")

    raw_path = source_dir / "extracted.raw.txt"
    layout_path = source_dir / "extracted.layout.txt"
    bbox_path = source_dir / "extracted.bbox.html"
    for mode_args, out_path, log_name in (
        (["-raw"], raw_path, "pdftotext.raw.log"),
        (["-layout"], layout_path, "pdftotext.layout.log"),
        (["-bbox-layout"], bbox_path, "pdftotext.bbox.log"),
    ):
        code, out = run(["pdftotext", *mode_args, "-enc", "UTF-8", str(pdf), str(out_path)])
        (source_dir / log_name).write_text(out, encoding="utf-8")

    shutil.copy2(pdf, source_dir / "original.pdf")
    raw_text = layout_path.read_text(encoding="utf-8", errors="replace") if layout_path.exists() else ""
    if not raw_text and raw_path.exists():
        raw_text = raw_path.read_text(encoding="utf-8", errors="replace")
    return page_count, raw_text


def compile_clone(clone_dir: Path) -> tuple[int, str]:
    code, out = run(
        ["latexmk", "-xelatex", "-interaction=nonstopmode", "-halt-on-error", "clone_rough.tex"],
        cwd=clone_dir,
        timeout=180,
    )
    (clone_dir / "clone_rough.build.stdout.log").write_text(out, encoding="utf-8")
    return code, out


def audit_clone(clone_dir: Path) -> tuple[int, str]:
    code, out = run(
        [
            sys.executable,
            str(AUDIT_SCRIPT),
            "clone_rough.tex",
            "--mode",
            "rough",
            "--expected-graphics",
            "0",
            "--log",
            "clone_rough.log",
        ],
        cwd=clone_dir,
        timeout=60,
    )
    (clone_dir / "clone_rough.audit.log").write_text(out, encoding="utf-8")
    return code, out


def tex_counts(clone_dir: Path) -> tuple[int, int, int, int]:
    tex = clone_dir / "clone_rough.tex"
    if not tex.exists():
        return 0, 0, 0, 0
    text = tex.read_text(encoding="utf-8", errors="replace")
    graphics = count_tex(r"\\includegraphics(?:\[[^\]]*\])?\{", text)
    equations = count_tex(r"\\begin\{equation\*?\}", text)
    refs = count_tex(r"\\bibitem(?:\[[^\]]*\])?\{", text)
    tables = count_tex(r"\\begin\{(?:tabular|tabularx|longtable)\}", text)
    return equations, refs, tables, graphics


def write_notes(
    clone_dir: Path,
    pdf: Path,
    result: BuildResult,
    source_clone: Path | None,
) -> None:
    notes = f"""# Recovery Notes Rough

Source PDF: `{pdf}`

Mode: `rough`

Output files:

- `clone_rough.tex`
- `clone_rough.pdf`
- `clone_rough.log`
- `RECOVERY_NOTES_ROUGH.md`

Build command:

```bash
latexmk -xelatex -interaction=nonstopmode -halt-on-error clone_rough.tex
```

Recovery method: {result.method}

Source clone used: `{source_clone}` if applicable.

Counts:

- PDF pages: {result.page_count}
- `\\includegraphics`: {result.graphics}
- equation environments: {result.equations}
- `\\bibitem` references: {result.refs}
- editable table environments: {result.tables}

Verification:

- Compile exit code: {result.compile_code}
- Audit exit code: {result.audit_code}

Rough-mode policy:

- Figures and image assets are omitted.
- Existing recovered text/equations were reused when an editable `clone.tex` was available and passed rough checks.
- If the existing clone did not compile or did not pass rough audit, this file was regenerated from `pdftotext` extraction.
- The PDF-derived clone is a reconstruction, not the original author source.

Known limitations:

- Automated rough recovery cannot guarantee citation-grade semantic reconstruction of every inline formula, displayed equation, or table.
- Dense mathematical regions and numeric tables should be manually checked before being used as authoritative source text.

Notes:

{result.notes}
"""
    (clone_dir / "RECOVERY_NOTES_ROUGH.md").write_text(notes, encoding="utf-8")


def process_job(job: PdfJob, force: bool = False) -> BuildResult:
    clone_dir = job.folder / "latex_clone"
    clone_dir.mkdir(parents=True, exist_ok=True)
    page_count, raw_text = write_source_extraction(job.pdf, clone_dir)
    source_clone = clone_dir / "clone.tex"

    attempts: list[str] = []

    if source_clone.exists():
        existing_text = source_clone.read_text(encoding="utf-8", errors="replace")
        if not re.search(r"\\usepackage(?:\[[^\]]*\])?\{pdfpages\}|\\includepdf", existing_text):
            tex, replaced = sanitize_existing_clone(source_clone)
            (clone_dir / "clone_rough.tex").write_text(tex, encoding="utf-8")
            compile_code, _ = compile_clone(clone_dir)
            audit_code, audit_out = audit_clone(clone_dir)
            attempts.append(
                f"existing clone sanitized: replaced {replaced} includegraphics command(s), "
                f"compile={compile_code}, audit={audit_code}"
            )
            if compile_code == 0 and audit_code == 0:
                equations, refs, tables, graphics = tex_counts(clone_dir)
                result = BuildResult(
                    method="existing `clone.tex` sanitized for rough mode",
                    compile_code=compile_code,
                    audit_code=audit_code,
                    equations=equations,
                    refs=refs,
                    tables=tables,
                    graphics=graphics,
                    page_count=page_count,
                    notes="\n".join(f"- {item}" for item in attempts),
                )
                write_notes(clone_dir, job.pdf, result, source_clone)
                return result
        else:
            attempts.append("existing clone skipped because it uses pdfpages/includepdf")

    tex = build_text_only_tex(job.pdf, clone_dir, raw_text, page_count)
    (clone_dir / "clone_rough.tex").write_text(tex, encoding="utf-8")
    compile_code, _ = compile_clone(clone_dir)
    audit_code, audit_out = audit_clone(clone_dir)
    attempts.append(f"pdftotext fallback: compile={compile_code}, audit={audit_code}")
    equations, refs, tables, graphics = tex_counts(clone_dir)
    result = BuildResult(
        method="pdftotext text-only rough reconstruction",
        compile_code=compile_code,
        audit_code=audit_code,
        equations=equations,
        refs=refs,
        tables=tables,
        graphics=graphics,
        page_count=page_count,
        notes="\n".join(f"- {item}" for item in attempts),
    )
    write_notes(clone_dir, job.pdf, result, source_clone if source_clone.exists() else None)
    return result


def write_summary(reference_root: Path, rows: list[dict[str, str]]) -> None:
    csv_path = reference_root / "BATCH_ROUGH_RECOVERY_SUMMARY.csv"
    md_path = reference_root / "BATCH_ROUGH_RECOVERY_SUMMARY.md"
    fieldnames = [
        "folder",
        "pdf",
        "method",
        "compile_code",
        "audit_code",
        "pages",
        "equations",
        "refs",
        "tables",
        "graphics",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    passed = sum(1 for row in rows if row["compile_code"] == "0" and row["audit_code"] == "0")
    failed = len(rows) - passed
    lines = [
        "# Batch Rough Recovery Summary",
        "",
        f"Reference root: `{reference_root}`",
        "",
        f"Processed raw PDFs: {len(rows)}",
        f"Passed compile + rough audit: {passed}",
        f"Failed compile or audit: {failed}",
        "",
        "| Folder | Method | Compile | Audit | Pages | Eq | Refs | Tables | Graphics |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            "| {folder} | {method} | {compile_code} | {audit_code} | {pages} | {equations} | {refs} | {tables} | {graphics} |".format(
                **{key: row[key].replace("|", "\\|") for key in row}
            )
        )
    lines.append("")
    md_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference_root", type=Path)
    parser.add_argument("--limit", type=int, help="Process only the first N raw PDFs")
    parser.add_argument("--force", action="store_true", help="Regenerate clone_rough outputs if they already exist")
    args = parser.parse_args()

    reference_root = args.reference_root.resolve()
    if not reference_root.exists():
        print(f"Reference root does not exist: {reference_root}", file=sys.stderr)
        return 2

    jobs = find_jobs(reference_root)
    if args.limit:
        jobs = jobs[: args.limit]

    rows: list[dict[str, str]] = []
    status = 0
    for index, job in enumerate(jobs, start=1):
        clone_rough = job.folder / "latex_clone" / "clone_rough.tex"
        if clone_rough.exists() and not args.force:
            print(f"[{index}/{len(jobs)}] SKIP existing rough: {job.folder.name}")
            continue
        print(f"[{index}/{len(jobs)}] START {job.folder.name}: {job.pdf.name}")
        try:
            result = process_job(job, force=args.force)
        except Exception as exc:  # noqa: BLE001 - batch tool should continue and report
            status = 1
            print(f"[{index}/{len(jobs)}] ERROR {job.folder.name}: {exc}")
            rows.append(
                {
                    "folder": job.folder.name,
                    "pdf": job.pdf.name,
                    "method": "error",
                    "compile_code": "999",
                    "audit_code": "999",
                    "pages": "?",
                    "equations": "0",
                    "refs": "0",
                    "tables": "0",
                    "graphics": "0",
                }
            )
            continue

        if result.compile_code != 0 or result.audit_code != 0:
            status = 1
        print(
            f"[{index}/{len(jobs)}] DONE {job.folder.name}: "
            f"compile={result.compile_code} audit={result.audit_code} method={result.method}"
        )
        rows.append(
            {
                "folder": job.folder.name,
                "pdf": job.pdf.name,
                "method": result.method,
                "compile_code": str(result.compile_code),
                "audit_code": str(result.audit_code),
                "pages": result.page_count,
                "equations": str(result.equations),
                "refs": str(result.refs),
                "tables": str(result.tables),
                "graphics": str(result.graphics),
            }
        )

    if rows:
        write_summary(reference_root, rows)
    return status


if __name__ == "__main__":
    raise SystemExit(main())

