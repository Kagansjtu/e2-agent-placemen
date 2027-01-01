# Manuscript — *Where May an Agent Sit? Latency-Bounded Placement of Learning Agents in Real-Time IIoT Control Loops*

Target: **IWACCE 2027** (full paper due 2027-04-25). Two manuscripts live side by
side and are built from the same `figures/` and the same numbers:

| | source | rendering | size |
|---|---|---|---|
| **Conference cut** (submission) | `conf/` (`main.tex` + `conf/sections/`) | `word/IWACCE2027_agent_placement.docx` (SPIE A4, single column) | **7 pages**, 3.5k words, 2 figs, 2 tables |
| **SCI full text** (kept for a journal) | `main.tex` + `sections/` | `word/IWACCE2027_agent_placement_full.docx` | 13–14 pages, 6.1k words, 5 figs, 4 tables |

The full text is also frozen at git tag **`sci-full-v1`**. Nothing in `sections/`,
`tables/` (top level) was edited for the cut; the conference text is a separate set
of files under `conf/`.

Every number in text, figures and tables comes from `../results/*/summary.json`
and `../results/*/raw.csv` via `../scripts/make_artifacts.py`; the per-point
mapping to run identifiers is `PROVENANCE.txt`.

## Build — conference cut (what is submitted)

```bash
# Word (SPIE A4 template), 7 pages:
/usr/bin/python3 scripts/build_docx.py conf          # -> paper/word/IWACCE2027_agent_placement.docx
# HTML proof for page-count / layout checks (Chromium, same fonts and margins):
/usr/bin/python3 scripts/proof_docx.py IWACCE2027_agent_placement.docx
node scripts/proof_render.js paper/word/IWACCE2027_agent_placement_proof.html /tmp/conf.pdf
# static LaTeX checks of the same text (refs, cites, figures, words):
.venv/bin/python scripts/check_tex.py conf
```

`build_docx.py <dir>` takes the manuscript directory under `paper/` as an optional
argument (`conf`; default `paper` = SCI full). Output names follow the source: the
conference cut keeps `IWACCE2027_agent_placement.docx`, the SCI full text is
`..._full.docx`. `check_tex.py <dir>` works the same way.

## Build — SCI full text (kept aside)

```bash
/usr/bin/python3 scripts/build_docx.py               # -> paper/word/IWACCE2027_agent_placement_full.docx
.venv/bin/python scripts/check_tex.py                # IEEEtran source, static check (7.9 pages est.)
```

Overleaf: upload `main.tex`, `sections/`, `figures/`, `tables/`, compile pdfLaTeX ×2.
No TeX toolchain is installed on the measurement host.

## What the cut changed relative to the full text

- **Dropped exhibits**: Fig. 2 (latency CDF + leg decomposition), Fig. 3 (output-length
  ramp), Fig. 5 (factor contrast), Table 3 (factor block), Table 4 (X4 tier audit).
  All values survive in the prose (`5.1`–`5.5`, `6`).
- **Table 1** is set as two three-row panels (L1–L3 | L4–L6) with the loop roles in
  the caption; the caption carries the role labels now.
- **Fig. 4 → Fig. 2** (stability sweep); it is placed at the end of Sec. 5 so the
  page breaks stay clean, and is referred to as `Fig. 2` in Sec. 5.4.
- **Compliance** is one paragraph (ethics, anonymisation, COI, AI use).
- **Propositions P1–P4** are one compact paragraph at the end of Sec. 3.
- The abstract is 209 words; the full text keeps the longer version.
- Float widths in the Word build for the cut: Fig. 1 at 13.6 cm, Fig. 2 at 7.9 cm
  (`FIG_WIDTH_CM` override in `build_docx.py` applies only when `SRC != paper/`).
- References are byte-identical to the full text (14 entries, first-citation order).

## Word (SPIE A4) layout facts — valid for both builds

- `word/spie_a4_shell.docx` is the empty SPIE A4 shell taken from the first paper:
  A4, margins 2.54 / 1.925 / 4.94 / 1.925 cm, Normal = Times New Roman 10 pt,
  16 pt bold title, 12 pt authors, 9 pt captions, 8 pt table text.
- Formulas are native Word equations (OMML), round-tripped through Word's own
  `omml2mathml.xsl`; display equations are numbered on a right tab stop.
- Table rows carry `keepNext`; figures and captions carry `keepNext`/`keepLines`, so
  neither splits across a page. Consequence: a large float bumps to the next page and
  leaves a gap — float order is chosen so pages fill (Fig. 1 sits after the first
  paragraph of Sec. 3, Table 2 before Sec. 5.2, Fig. 2 after Sec. 5.5).
- Author block in the docx is a placeholder (`First A. Author`, `Second B. Author`,
  `[University]`, `[name@institution.edu.cn]`) and is hard-coded in `build_docx.py`
  (`author()` block); the LaTeX twin keeps its own `% TODO(authors)`.

## Layout

```
conf/                        CONFERENCE CUT (this is what gets submitted)
  main.tex                   title/abstract/keywords + \input of conf/sections
  sections/01_introduction.tex   1 Introduction (C1–C5), Table 1
  sections/02_related.tex        2 Related work (2 paragraphs)
  sections/03_criterion.tex      3 Criterion, Eqs (1)–(6), Fig. 1, P1–P4 in one paragraph
  sections/04_method.tex         4 Testbed, agents, blocks, factors, X3, provenance
  sections/05_results.tex        5 Results, Table 2, Fig. 2 (placed after 5.5)
  sections/06_audit.tex          6 Anonymised X4 audit (prose only)
  sections/07_discussion.tex     7 Findings, three rules, threats
  sections/08_conclusion.tex     8 Conclusion
  sections/09_compliance.tex     Compliance and Disclosure (one paragraph)
  sections/10_references.tex     thebibliography (14 entries, identical to full)
  tables/table1_loop_classes.tex  six-row → 3×2 panel table
  tables/table2_placement.tex     placement matrix (10 rows)
main.tex + sections/ + tables/  SCI FULL TEXT (frozen; tag sci-full-v1)
figures/fig1..fig5.(pdf|png)     generated; shared by both manuscripts
CAPTIONS.md, PROVENANCE.txt      caption drafts; every plotted point → run_id
word/                            docx outputs, template shell, local proofs (git-ignored)
```

## Decisions already taken (do not reopen without a reason)

- **Conference version is a separate directory, not an edited full text.** The SCI
  text must keep its figures, tables and 6.1k words untouched.
- **Table 2 keeps one row per run (10 rows)** in both versions: traceability is the
  point, and the run-level drift in `97b0ac54-s2` stays visible.
- **Conference version drops Figs. 2/3/5 and Tables 3/4** rather than compressing
  them into one panel: the prose carries every number.
- **The audit is prose only in the cut** (no Table 4), with the two run ids named.
- **No number from the ICCTWC 2026 paper is reused**; cited as related work only.

## Before submission — TODO (conference cut)

1. **Author block**: replace `First A. Author` / `Second B. Author` in
   `build_docx.py` (docx) and `conf/main.tex` (LaTeX twin); add the conference's
   footnote/corresponding-author line if the call specifies one.
2. **Compliance wording**: `conf/sections/09_compliance.tex` still has a
   `% TODO(authors)` on the competing-interests sentence.
3. **Page limit**: the cut is exactly 7 pages in the HTML proof with ~5 lines of
   slack on page 7; confirm the call's limit (the first paper was 7 pages) and that
   Word paginates the same. If Word overflows, trim in Secs. 6–7 or narrow Fig. 1.
4. **Order of floats in the docx is fixed by the HTML flow**: Fig. 1 after Eq. (2),
   Table 2 after Sec. 5.1, Fig. 2 after Sec. 5.5. Re-check these three breaks if any
   text is edited later.
5. **Artifact archive** (if the call asks for one): zip `protocol.md`, `scripts/`,
   `results/*/manifest.json`, `results/*/summary.json`, `PROVENANCE.txt`.
   `results/` is git-ignored on purpose (tracking it would dirty the tree and break
   the `git_dirty` evidence rule, see `AGENTS.md`).
6. **Anonymity check**: no enterprise name, no identifying production figure
   (the X4 case is "a machine-tool builder" throughout).

## What is *not* in the paper (and where it is explained)

- **A1 (on-host small model)**: removed from scope in protocol v1.3; stated as a
  limitation in Sec. 4 and 7.
- **N2 (300 s disconnect)**: removed from scope; not mentioned as a result.
- **Superseded runs** (first cloud block with `git_dirty`, the `--max-tokens 64` pilot,
  the n=100 rule pilot): kept on disk and in `RESULTS.md`; the pilot numbers are
  quoted only as motivation (`n=100` vs `n=1000` in Sec. 5.1, cap-64 in Sec. 5.3).
