---
name: paper-latex-recovery
description: "Recover academic paper PDFs into editable, non-PDF-embedded LaTeX clones with exactly two delivery modes: rough and full. Use when Codex needs to convert a paper PDF to LaTeX, create or update a latex_clone folder, recover formulas including inline math, add editable tables, add all figures for a full clone, compile the result, audit counts/logs, or process a rough/no-image versus full/figure-including paper clone. If the user does not specify rough or full, default to rough."
---

# Paper LaTeX Recovery

Recover academic PDFs into editable LaTeX clones. There are only two output modes:

- `rough`: default. Recover text, references, displayed equations, inline formulas, captions, and important numeric/scientific tables as editable LaTeX. Do not insert figures or image assets.
- `full`: recover the same scholarly content as `rough`, and also insert every figure/table panel needed for near one-to-one visual reproduction using cropped assets.

Do not stop at extraction, partial formula cleanup, or a compile attempt. A single user instruction must be executed through file generation, compilation, audit, and recovery notes unless a hard blocker prevents progress.

## Hard Rules

- Default to `rough` when the user does not explicitly request `full`, images, all figures, 1:1 reproduction, or visual reproduction.
- Write outputs in `latex_clone/` as `clone_rough.tex/pdf` or `clone_full.tex/pdf`. If a generic `clone.tex/pdf` is useful, keep it only as a current alias, not the only deliverable.
- Use XeLaTeX or LuaLaTeX when `fontspec` is present. Do not compile `fontspec` documents with pdfLaTeX.
- Never hide recovery gaps by embedding the original PDF with `pdfpages`, `\includepdf`, full-page screenshots, or raw extraction dumps.
- Treat inline formulas as required content. Do not mark the clone complete if only displayed equations were recovered.
- Treat formula recovery as a source-audited task, not a TeX-count task. The expected displayed-equation count must come from the source PDF/text inventory made before reconstruction, never from the generated clone.
- Do not mark a clone complete if recovery notes say formulas, theorem statements, matrix expressions, or dense mathematical paragraphs are only partially normalized, represented by selected central equations, or require the original PDF for ordinary reading. That is a blocker or incomplete recovery, not a successful full/rough clone.
- Before completion, run a raw-fragment search over the final TeX for common extraction remnants from the paper's notation, such as plain `xhat`, `rhoess`, `Qbar`, `R-1`, malformed `in R`, missing hats, missing subscripts/superscripts, and source-specific symbols discovered during inventory. Fix the hits or document each as a false positive.
- In `rough`, important tables must be editable LaTeX tables and `\includegraphics` count must be zero.
- In `full`, insert all expected figure/table assets and keep captions/surrounding text editable/searchable.
- Record limitations honestly: PDF-derived LaTeX is a reconstruction, not the original author source.

## Required Execution

1. Locate the source PDF and create/update `latex_clone/`, `latex_clone/source_extracted/`, and `latex_clone/figures/`.
2. Determine mode: explicit `full` if requested; otherwise `rough`.
3. Inventory page count, section order, reference count, displayed equation count, inline math-heavy areas, tables, figures, and captions.
   - For mathematical papers, record the numbered equation tags/range and the important unnumbered displayed equations before editing.
   - Record source-specific raw-fragment search terms during inventory, especially notation likely to be mangled by extraction.
4. Extract text/layout/figures as needed. Use extraction evidence only as input; do not paste raw dumps into final TeX.
5. Reconstruct normal LaTeX sections, paragraphs, displayed equations, inline math, citations, references, captions, and tables.
6. For `full`, crop and insert every expected figure/table panel into `figures/`.
7. Compile the target with `latexmk -xelatex -interaction=nonstopmode -halt-on-error`.
8. Run `scripts/audit_latex_clone.py` with source-inventory expected counts, not clone-derived counts.
9. Fix compile/audit failures and repeat until gates pass or a real blocker is documented.
10. Run manual formula QA: compare the source equation inventory with final TeX tags/order, inspect inline math-heavy paragraphs, and run the raw-fragment search terms recorded in step 3.
11. Write `RECOVERY_NOTES_ROUGH.md` or `RECOVERY_NOTES_FULL.md` with mode, files, source inventory counts, final counts, compile command, raw-fragment QA result, asset/table policy, and limitations.

## Verification Gates

Every completed mode must satisfy:

- `.tex`, `.pdf`, `.log`, and recovery notes exist and are current.
- Compile succeeds with no fatal errors or undefined control sequences.
- No missing graphics assets.
- No `pdfpages`, `\includepdf`, original-PDF wrapper, full-page screenshot substitute, or raw extraction dump in final TeX.
- Displayed equation count and reference count match the inventory or unresolved differences are explicitly recorded.
- Inline formula pass is completed for notation definitions, Greek letters, subscripts/superscripts, probability/operators, dimensions, and metric parameters.
- Recovery notes include a Formula Recovery Inventory listing numbered equation tags/range, meaningful unnumbered displays, source-specific inline notation, and raw-fragment search result.
- Any unresolved equation/inline-math gap is reported as incomplete or blocked unless the user explicitly requested a lighter summary clone.

Mode-specific gates:

- `rough`: `\includegraphics == 0`; important numeric/scientific tables are editable LaTeX.
- `full`: all expected figure/table panels are inserted as assets; captions and surrounding prose remain editable/searchable.

## Bundled Resources

- Read `references/workflow.md` for detailed rough/full recovery procedure and QA checklists.
- Use `scripts/audit_latex_clone.py` after each compile for mechanical gates.
- Legacy extraction/scaffolding scripts in `scripts/` may be used as inputs, but their output is not final until it satisfies the two-mode contract above.
