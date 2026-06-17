import argparse
import html
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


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
    text = normalize_text(text)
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
    return "".join(replacements.get(ch, ch) for ch in text)


def glyph_safe(text):
    glyphs = {
        "⎡": r"{\SymbolaFont ⎡}",
        "⎢": r"{\SymbolaFont ⎢}",
        "⎣": r"{\SymbolaFont ⎣}",
        "⎤": r"{\SymbolaFont ⎤}",
        "⎥": r"{\SymbolaFont ⎥}",
        "⎦": r"{\SymbolaFont ⎦}",
        "⎧": r"{\SymbolaFont ⎧}",
        "⎨": r"{\SymbolaFont ⎨}",
        "⎩": r"{\SymbolaFont ⎩}",
        "⎪": r"{\SymbolaFont ⎪}",
        "⩽": r"$\leq$",
        "⩾": r"$\geq$",
        "∼": r"$\sim$",
        "∝": r"$\propto$",
        "∞": r"$\infty$",
        "≤": r"$\leq$",
        "≥": r"$\geq$",
        "≠": r"$\neq$",
        "≈": r"$\approx$",
        "∗": r"$\ast$",
        "∇": r"$\nabla$",
        "∈": r"$\in$",
        "∅": r"$\emptyset$",
        "∥": r"$\Vert$",
        "⊂": r"$\subset$",
        "⊗": r"$\otimes$",
        "⊤": r"$\top$",
        "≃": r"$\simeq$",
        "≜": r"$\triangleq$",
        "↦": r"$\mapsto$",
        "⟨": r"$\langle$",
        "⟩": r"$\rangle$",
        "〈": r"$\langle$",
        "〉": r"$\rangle$",
        "⎷": r"$\surd$",
        "⃓": "",
        "︁": "",
        "︂": "",
        "︃": "",
        "︄": "",
    }
    out = []
    for ch in text:
        out.append(glyphs.get(ch, tex_escape(ch)))
    return "".join(out)


def normalize_text(text):
    replacements = {
        "\u00a0": " ",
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
        "\u2113": "ell",
        "鈥檚": "'s",
        "鈥檃": "'a",
        "鈥檝": "'v",
        "鈥檙": "'r",
        "鈥檛": "'t",
        "鈥檒": "'l",
        "鈥揅": "--C",
        "鈥揜": "--R",
        "鈥揜": "--R",
        "鈥揝": "--S",
        "鈥揃": "--B",
        "鈥揊": "--F",
        "鈥揗": "--M",
        "鈥揟": "--T",
        "鈥揳": "--a",
        "鈥揻": "--f",
        "鈥?": "'",
        "漏": r"\copyright{}",
        "茅": "e",
    }
    out = []
    i = 0
    keys = sorted(replacements, key=len, reverse=True)
    while i < len(text):
        matched = False
        for key in keys:
            if text.startswith(key, i):
                out.append(replacements[key])
                i += len(key)
                matched = True
                break
        if matched:
            continue
        ch = text[i]
        code = ord(ch)
        if 0xE000 <= code <= 0xF8FF or code < 32 and ch not in "\n\t" or code == 0x7F:
            out.append("?")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def parse_pdf_page_size(pdf_path):
    code, out = run(["pdfinfo", str(pdf_path)])
    m = re.search(r"Page size:\s+([0-9.]+)\s+x\s+([0-9.]+)\s+pts", out)
    if not m:
        return None
    return float(m.group(1)), float(m.group(2)), out


def text_content(elem):
    return "".join(elem.itertext()).strip()


def has_tag(elem, tag):
    return elem.tag.lower() == tag or any(child.tag.lower() == tag for child in elem.iter())


def font_command(font_family, bold, italic):
    family = (font_family or "").lower()
    if "helvetica" in family or "arial" in family or "zapf" in family:
        cmd = r"\sffamily"
    else:
        cmd = r"\rmfamily"
    if bold:
        cmd += r"\bfseries"
    if italic:
        cmd += r"\itshape"
    return cmd


def color_command(color):
    color = (color or "#000000").strip()
    if re.fullmatch(r"#[0-9A-Fa-f]{6}", color):
        return r"\color[HTML]{" + color[1:].upper() + "}"
    return r"\color{black}"


def ensure_pdftohtml_xml(pdf_path, clone_dir, force=False):
    xml_dir = clone_dir / "source_extracted" / "positioned_xml"
    image_dir = clone_dir / "figures" / "positioned_images"
    xml_dir.mkdir(parents=True, exist_ok=True)
    image_dir.mkdir(parents=True, exist_ok=True)
    xml_path = xml_dir / "layout.xml"
    if force:
        for child in xml_dir.iterdir():
            if child.is_file():
                child.unlink()
        for child in image_dir.iterdir():
            if child.is_file():
                child.unlink()
    if not xml_path.exists():
        out_base = xml_dir / "layout"
        code, out = run(["pdftohtml", "-xml", "-c", "-hidden", "-noframes", str(pdf_path), str(out_base)])
        (xml_dir / "pdftohtml.log").write_text(out, encoding="utf-8")
        if code != 0 or not xml_path.exists():
            raise RuntimeError(f"pdftohtml failed for {pdf_path}\n{out}")

    # Copy extracted images to a path without spaces and update references during generation.
    image_map = {}
    for img in xml_dir.glob("layout-*.jpg"):
        dest = image_dir / img.name
        shutil.copy2(img, dest)
        image_map[str(img)] = dest
        image_map[img.as_posix()] = dest
    for img in xml_dir.glob("layout-*.png"):
        dest = image_dir / img.name
        shutil.copy2(img, dest)
        image_map[str(img)] = dest
        image_map[img.as_posix()] = dest
    return xml_path, image_map


def generate(pdf_path, clone_dir, force=False):
    pdf_path = Path(pdf_path)
    clone_dir = Path(clone_dir)
    xml_path, image_map = ensure_pdftohtml_xml(pdf_path, clone_dir, force=force)
    page_size = parse_pdf_page_size(pdf_path)
    if not page_size:
        raise RuntimeError("Could not read PDF page size")
    pdf_w, pdf_h, pdfinfo = page_size
    (clone_dir / "source_extracted" / "pdfinfo_positioned.txt").write_text(pdfinfo, encoding="utf-8")

    tree = ET.parse(xml_path)
    root = tree.getroot()
    pages = root.findall("page")
    if not pages:
        raise RuntimeError("No pages found in pdftohtml XML")

    first_xml_w = float(pages[0].attrib["width"])
    first_xml_h = float(pages[0].attrib["height"])
    scale_x = first_xml_w / pdf_w
    scale_y = first_xml_h / pdf_h

    fontspecs = {}
    for page in pages:
        for fs in page.findall("fontspec"):
            fontspecs[fs.attrib.get("id", "")] = fs.attrib

    lines = []
    lines.append(r"\documentclass{article}")
    lines.append(rf"\usepackage[papersize={{{pdf_w:.3f}bp,{pdf_h:.3f}bp}},margin=0pt]{{geometry}}")
    lines.append(r"\usepackage{fontspec}")
    lines.append(r"\IfFontExistsTF{Times New Roman}{\setmainfont{Times New Roman}}{\setmainfont{TeX Gyre Termes}}")
    lines.append(r"\IfFontExistsTF{Arial}{\setsansfont{Arial}}{\setsansfont{TeX Gyre Heros}}")
    lines.append(r"\IfFontExistsTF{DejaVu Sans}{\newfontfamily\SymbolaFont{DejaVu Sans}}{\newfontfamily\SymbolaFont{Arial Unicode MS}}")
    lines.append(r"\usepackage{amsmath,amssymb}")
    lines.append(r"\usepackage{graphicx}")
    lines.append(r"\usepackage{xcolor}")
    lines.append(r"\pagestyle{empty}")
    lines.append(r"\setlength{\parindent}{0pt}")
    lines.append(r"\setlength{\unitlength}{1bp}")
    lines.append(r"\begin{document}")

    for page_index, page in enumerate(pages, start=1):
        xml_w = float(page.attrib["width"])
        xml_h = float(page.attrib["height"])
        sx = xml_w / pdf_w
        sy = xml_h / pdf_h
        lines.append(r"\noindent%")
        lines.append(rf"\begin{{picture}}({pdf_w:.3f},{pdf_h:.3f})(0,0)")

        # Images first so text/captions can sit on top where needed.
        for img in page.findall("image"):
            src = html.unescape(img.attrib.get("src", ""))
            src_path = Path(src)
            mapped = image_map.get(str(src_path)) or image_map.get(src_path.as_posix())
            if not mapped and src_path.exists():
                mapped = src_path
            if not mapped:
                continue
            rel = mapped.relative_to(clone_dir).as_posix()
            left = float(img.attrib.get("left", "0")) / sx
            top = float(img.attrib.get("top", "0")) / sy
            width = float(img.attrib.get("width", "0")) / sx
            height = float(img.attrib.get("height", "0")) / sy
            y = pdf_h - top - height
            lines.append(
                rf"\put({left:.3f},{y:.3f}){{\includegraphics[width={width:.3f}bp,height={height:.3f}bp]{{{rel}}}}}"
            )

        for txt in page.findall("text"):
            content = text_content(txt)
            if not content:
                continue
            left = float(txt.attrib.get("left", "0")) / sx
            top = float(txt.attrib.get("top", "0")) / sy
            height = float(txt.attrib.get("height", "0")) / sy
            y = pdf_h - top - height
            font_id = txt.attrib.get("font", "")
            fs = fontspecs.get(font_id, {})
            size = float(fs.get("size", txt.attrib.get("height", "12"))) / sx
            if size < 2:
                size = 2
            leading = size * 1.08
            cmd = font_command(fs.get("family", ""), has_tag(txt, "b"), has_tag(txt, "i"))
            color = color_command(fs.get("color", "#000000"))
            escaped = glyph_safe(content)
            lines.append(
                rf"\put({left:.3f},{y:.3f}){{\makebox(0,0)[lb]{{\fontsize{{{size:.3f}bp}}{{{leading:.3f}bp}}\selectfont {cmd}{color} {escaped}}}}}"
            )

        lines.append(r"\end{picture}%")
        if page_index != len(pages):
            lines.append(r"\clearpage")

    lines.append(r"\end{document}")
    (clone_dir / "clone.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    notes = clone_dir / "RECOVERY_NOTES.md"
    notes.write_text(
        f"""# Recovery Notes

This folder is a text-based LaTeX reconstruction generated from `{pdf_path.name}`.

Important limits:

- A compiled PDF cannot recover the original author `.tex` source byte-for-byte.
- `clone.tex` was regenerated from Poppler XML text/image boxes and compiles from LaTeX text plus image assets.
- `clone.tex` does not use `pdfpages`, `\\includepdf`, or `source_extracted/original.pdf`.
- `source_extracted/original.pdf` remains only as recovery evidence for comparison.
- The recovered raw/layout text is preserved under `source_extracted/`.
- Positioned image assets used by `clone.tex` are under `figures/positioned_images/`.

Build:

```powershell
latexmk -xelatex -interaction=nonstopmode -halt-on-error clone.tex
```
""",
        encoding="utf-8",
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf")
    parser.add_argument("clone_dir")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    generate(args.pdf, args.clone_dir, force=args.force)


if __name__ == "__main__":
    sys.exit(main())
