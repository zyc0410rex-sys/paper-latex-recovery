import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(r"E:\Project\Matlab\Distributed_Netwok_Simulation_matlab\thesis\reference")
SKIP_FOLDERS = {"A_Kullback-Leibler_Approach"}


def run(args, cwd=None):
    proc = subprocess.run(
        args,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return proc.returncode, proc.stdout


def tex_escape(text):
    replacements = {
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
    out = []
    for ch in text:
        code = ord(ch)
        if 0xE000 <= code <= 0xF8FF:
            out.append("?")
        else:
            out.append(replacements.get(ch, ch))
    return "".join(out)


def sanitize_text(text):
    text = text.replace("\x00", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\f", "\n\n---- PDF PAGE BREAK ----\n\n")
    clean = []
    for ch in text:
        code = ord(ch)
        if ch in "\n\t":
            clean.append(ch)
        elif code < 32:
            clean.append(" ")
        else:
            clean.append(ch)
    return "".join(clean).strip() + "\n"


def normalize_for_verbatim(text):
    replacements = {
        "\u2113": "ell",
        "\u2212": "-",
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "--",
        "\u2014": "---",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u00a0": " ",
    }
    return "".join(replacements.get(ch, ch) for ch in text)


def parse_pdfinfo(output):
    info = {}
    for line in output.splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            info[key.strip()] = value.strip()
    return info


def first_nonempty_lines(text, count=6):
    lines = []
    for raw in text.splitlines():
        line = raw.strip()
        if line and not line.startswith("---- PDF PAGE BREAK"):
            lines.append(line)
        if len(lines) >= count:
            break
    return lines


def write_recovery_notes(clone_dir, pdf_name, compile_engine, embedded_count, page_count):
    notes = f"""# Recovery Notes

This folder is a LaTeX reconstruction package generated from `{pdf_name}`.

Important limits:

- A compiled PDF cannot recover the original author `.tex` source byte-for-byte.
- The recovered paper text is stored in `source_extracted/recovered_text.txt`.
- Embedded raster images were extracted into `figures/extracted_images/`.
- Full page PNG renders were written to `figures/page_renders/` so vector-only figures and page layouts remain inspectable.
- `clone.tex` is a facsimile wrapper around `source_extracted/original.pdf`, so the compiled PDF closely matches the source PDF.

Build:

```powershell
latexmk -{compile_engine} -interaction=nonstopmode -halt-on-error clone.tex
```

Extraction summary:

- PDF pages: {page_count}
- Extracted embedded image files: {embedded_count}
"""
    (clone_dir / "RECOVERY_NOTES.md").write_text(notes, encoding="utf-8")


def write_figures_readme(figures_dir):
    readme = """# Figures

`extracted_images/` contains raster images extracted directly from the PDF with `pdfimages`.

`page_renders/` contains PNG renders of full PDF pages. These are included as visual references because many academic PDFs store plots and diagrams as vector drawing commands rather than embedded image objects, so there may be no standalone figure image to extract.
"""
    (figures_dir / "README.md").write_text(readme, encoding="utf-8")


def write_clone_tex(clone_dir, title, pdf_name, pdfinfo, image_files):
    clone = rf"""\documentclass[a4paper]{{article}}
\usepackage[margin=0pt]{{geometry}}
\usepackage{{pdfpages}}
\usepackage{{hyperref}}
\pagestyle{{empty}}
\begin{{document}}
\includepdf[pages=-,pagecommand={{}},fitpaper=true]{{source_extracted/original.pdf}}
\end{{document}}
"""
    (clone_dir / "clone.tex").write_text(clone, encoding="utf-8")


def recover_folder(folder, force=False):
    folder = Path(folder)
    if folder.name in SKIP_FOLDERS:
        print(f"SKIP hand clone: {folder.name}")
        return 0

    pdfs = sorted(folder.glob("*.pdf"))
    if not pdfs:
        print(f"SKIP no pdf: {folder.name}")
        return 0
    pdf = pdfs[0]

    clone_dir = folder / "latex_clone"
    if clone_dir.exists() and not force:
        print(f"SKIP existing clone: {folder.name}")
        return 0
    if clone_dir.exists() and force:
        shutil.rmtree(clone_dir)

    figures_dir = clone_dir / "figures"
    extracted_dir = figures_dir / "extracted_images"
    pages_dir = figures_dir / "page_renders"
    source_dir = clone_dir / "source_extracted"
    for path in (extracted_dir, pages_dir, source_dir):
        path.mkdir(parents=True, exist_ok=True)

    print(f"START {folder.name}")
    print(f"PDF {pdf.name}")

    code, info_out = run(["pdfinfo", str(pdf)])
    pdfinfo = parse_pdfinfo(info_out)
    page_count = pdfinfo.get("Pages", "?")
    (source_dir / "pdfinfo.txt").write_text(info_out, encoding="utf-8")

    raw_path = source_dir / "extracted.raw.txt"
    layout_path = source_dir / "extracted.layout.txt"
    bbox_path = source_dir / "extracted.bbox.html"
    recovered_path = source_dir / "recovered_text.txt"

    for mode_args, out_path, log_name in (
        (["-raw"], raw_path, "pdftotext.raw.log"),
        (["-layout"], layout_path, "pdftotext.layout.log"),
        (["-bbox-layout"], bbox_path, "pdftotext.bbox.log"),
    ):
        code, out = run(["pdftotext", *mode_args, "-enc", "UTF-8", str(pdf), str(out_path)])
        (source_dir / log_name).write_text(out, encoding="utf-8")
    if not raw_path.exists():
        raise RuntimeError(f"pdftotext did not create {raw_path}")

    raw_text = raw_path.read_text(encoding="utf-8", errors="replace")
    recovered_text = normalize_for_verbatim(sanitize_text(raw_text))
    recovered_path.write_text(recovered_text, encoding="utf-8")

    title_lines = first_nonempty_lines(recovered_text, 4)
    title = title_lines[0] if title_lines else pdf.stem

    shutil.copy2(pdf, source_dir / "original.pdf")

    image_prefix = extracted_dir / "image"
    code, image_out = run(["pdfimages", "-png", str(pdf), str(image_prefix)])
    (source_dir / "pdfimages.log").write_text(image_out, encoding="utf-8")

    page_prefix = pages_dir / "page"
    code, render_out = run(["pdftoppm", "-png", "-r", "100", str(pdf), str(page_prefix)])
    (source_dir / "pdftoppm.log").write_text(render_out, encoding="utf-8")

    image_files = sorted(
        [p for p in extracted_dir.iterdir() if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".pdf"}]
    )
    page_files = sorted([p for p in pages_dir.iterdir() if p.suffix.lower() == ".png"])
    write_figures_readme(figures_dir)
    write_recovery_notes(clone_dir, pdf.name, "xelatex", len(image_files), page_count)
    write_clone_tex(clone_dir, title, pdf.name, pdfinfo, image_files)

    code, build_out = run(
        ["latexmk", "-xelatex", "-interaction=nonstopmode", "-halt-on-error", "clone.tex"],
        cwd=clone_dir,
    )
    (clone_dir / "build.log").write_text(build_out, encoding="utf-8")
    if code != 0:
        print(f"BUILD FAILED {folder.name}")
        tail = build_out[-4000:].encode("utf-8", errors="replace").decode("utf-8", errors="replace")
        try:
            print(tail)
        except UnicodeEncodeError:
            print(tail.encode(sys.stdout.encoding or "utf-8", errors="replace").decode(sys.stdout.encoding or "utf-8", errors="replace"))
        return code

    print(
        f"DONE {folder.name} pages={page_count} embedded_images={len(image_files)} "
        f"page_renders={len(page_files)}"
    )
    return 0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", nargs="?", help="Folder to recover. If omitted, recovers all eligible folders.")
    parser.add_argument("--force", action="store_true", help="Overwrite an existing latex_clone folder.")
    args = parser.parse_args()

    if args.folder:
        folders = [Path(args.folder)]
    else:
        folders = [p for p in sorted(ROOT.iterdir()) if p.is_dir()]

    status = 0
    for folder in folders:
        code = recover_folder(folder, force=args.force)
        if code != 0:
            status = code
            break
    return status


if __name__ == "__main__":
    sys.exit(main())
