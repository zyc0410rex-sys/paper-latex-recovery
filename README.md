# Paper LaTeX Recovery

Codex skill for recovering academic paper PDFs into editable LaTeX clones.

The skill supports two modes:

- `rough`: reconstructs readable LaTeX text, equations, inline formulas, references, captions, and important editable tables without figures.
- `full`: includes the rough reconstruction plus figure/table assets for near one-to-one visual reproduction.

## Contents

- `SKILL.md`: Codex skill definition and execution contract.
- `references/workflow.md`: detailed recovery workflow and QA checklist.
- `scripts/audit_latex_clone.py`: mechanical audit for recovered LaTeX clones.
- `scripts/recover_pdf_latex_clone.py`: recovery helper script.
- `scripts/batch_rough_recover.py`: batch rough-mode helper.
- `scripts/generate_positioned_latex_clone.py`: positioned clone generation helper.
- `agents/openai.yaml`: agent metadata.

## Basic Use

Install this folder under your Codex skills directory:

```bash
~/.codex/skills/paper-latex-recovery
```

Then ask Codex to use `$paper-latex-recovery` on a paper PDF.

By default, the skill creates a rough clone in `latex_clone/`. Request a full clone when figures and visual reproduction are needed.

## Notes

Recovered LaTeX is a reconstruction from a PDF, not the original author source. The workflow requires compile checks, mechanical audit, formula QA, and honest recovery notes before a clone is considered complete.

