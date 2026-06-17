# Rough/Full PDF-to-LaTeX Recovery Workflow

## Mode Contract

Use exactly one of these modes for each user request.

`rough`

- Default mode when the user does not specify.
- Output files: `clone_rough.tex`, `clone_rough.pdf`, `RECOVERY_NOTES_ROUGH.md`.
- Include: complete readable paper text, equations, inline formulas, references, captions, and important editable tables.
- Exclude: figure insertion and visual matching.
- Hard checks: zero `\includegraphics`; important tables are editable `tabular`, `tabularx`, or `longtable`.

`full`

- Use when the user asks for images, figures, full version, 1:1/one-to-one reproduction, or visual reproduction.
- Output files: `clone_full.tex`, `clone_full.pdf`, `RECOVERY_NOTES_FULL.md`.
- Include: everything in `rough`, plus every expected figure/table panel cropped into `figures/` and inserted near its source location.
- Captions and prose must remain editable/searchable.
- Do not use full-page screenshots unless the user explicitly requests a page-image wrapper.

## Inventory Before Reconstruction

Record these before long editing:

- Source PDF path and page count.
- Mode: `rough` or `full`.
- Expected output filenames.
- Section list and appendix/supplement presence.
- Reference count.
- Numbered displayed equation count and meaningful unnumbered displayed equations.
- Exact numbered equation tags/range as shown in the source, for example `(1)--(17)` or `{1a,1b,2,...}`. These source-derived tags/counts must be used as audit expectations.
- Inline math-heavy paragraphs and notation definitions.
- Source-specific notation that extraction is likely to corrupt, to be used later as raw-fragment search terms. Examples: `xhat`, `rhoess`, `Qbar`, `R-1`, `AT R`, plain `alpha1`, missing Greek letters, missing hats, and malformed set membership such as `in R`.
- Tables: source page, caption, whether values matter, editable requirement.
- Figures: source page, caption, subpanels, expected asset filename.
- Required TeX engine.

## Reconstruction Rules

- Rebuild article flow, not raw extraction order.
- Preserve source-level prose; do not summarize paragraphs or references.
- Normalize hyphenation, ligatures, page headers/footers, and extraction artifacts.
- Keep equations semantic LaTeX where possible.
- Keep numbered references in source order.
- Keep captions and figure/table mentions editable.
- Do not paste `original_plain.txt`, `original_layout.txt`, XML dumps, or extraction logs into final TeX.

## Formula QA

Check formulas at three levels:

- Displayed equations: numbering, order, tags, duplicated/missing equations, equation references.
- Meaningful unnumbered displays: definitions, recursions, objectives, matrices, update rules.
- Inline math: variables, Greek symbols, hats/bolds, subscripts/superscripts, sets, operators, dimensions, metric parameters, ranges, and notation definitions.
- Raw-fragment search: run a source-specific search over the final TeX for corrupted notation found during inventory. Each hit must be fixed or explicitly recorded as a false positive in recovery notes.

Common missed inline patterns include `x_k`, `z_{i,k}`, `P_D`, `\lambda_c`, `\mathbb{X}`, `\Pr`, `\mathbb{E}`, `\arg\min`, `\operatorname{diag}`, `\mathbb{R}^d`, `{1,\ldots,N}`, and parameters such as `p=2`, `c=10`, `\alpha=2`.

Do not mark a clone complete if dense inline notation remains plain, corrupted, or replaced by empty math such as `$[]$`.

Do not mark a clone complete if notes contain language such as:

- formulas are "partially normalized";
- dense formulas are represented by selected/central equations;
- the original PDF is needed for ordinary formula transcription;
- theorem/proposition statements are summarized instead of reconstructed.

Those are incomplete-recovery conditions unless the user explicitly requested a summary-only artifact.

## Table QA

Tables are scientific content.

For every table, check:

- Caption and label.
- Row/column headers.
- Units, numeric values, confidence intervals, bold/italic emphasis, notes, and references.
- Text cross-references.

In `rough`, numeric/scientific tables must be editable. In `full`, editable tables are preferred when values matter; cropped table panels are acceptable for visual fidelity only if captions/prose remain editable and notes state the policy.

## Figure QA For Full

Create a figure manifest with item, source page, asset path, caption status, insertion status, and notes.

Rules:

- Crop panel regions, not whole pages.
- Name assets predictably, for example `fig1_pipeline.png`, `fig2_timeline.png`, `table1_results.png`.
- Preserve multi-panel ordering.
- Insert every expected asset.
- Use a contact sheet or page previews for manual visual QA when many figures exist.

## Build And Audit

Compile from inside `latex_clone/`:

```powershell
latexmk -xelatex -interaction=nonstopmode -halt-on-error clone_rough.tex
latexmk -xelatex -interaction=nonstopmode -halt-on-error clone_full.tex
```

Audit examples:

```powershell
python C:\Users\X1\.codex\skills\paper-latex-recovery\scripts\audit_latex_clone.py clone_rough.tex --mode rough --expected-equations 87 --expected-refs 40 --expected-graphics 0 --min-tables 2 --log clone_rough.log
python C:\Users\X1\.codex\skills\paper-latex-recovery\scripts\audit_latex_clone.py clone_full.tex --mode full --expected-equations 87 --expected-refs 40 --expected-graphics 14 --log clone_full.log
```

The script checks mechanical gates only. Still inspect the PDF visually and compare formulas/tables against the source.

The `--expected-equations`, `--expected-refs`, and `--expected-graphics` values must come from the pre-reconstruction source inventory. Never set them by counting the generated TeX and then auditing against that count.

After the script passes, run the manual formula QA and raw-fragment search. Treat a mechanical PASS as insufficient without this manual pass.

## Recovery Notes

Write one notes file per completed mode:

- `RECOVERY_NOTES_ROUGH.md`
- `RECOVERY_NOTES_FULL.md`

Include source PDF path, mode, output files, compile command, source inventory counts, final equation/reference/table/figure counts, formula recovery inventory, raw-fragment QA terms and result, table policy, figure policy, known warnings, and limitations.
