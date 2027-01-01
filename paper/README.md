# Manuscript — *Where May an Agent Sit? Latency-Bounded Placement of Learning Agents in Real-Time IIoT Control Loops*

Target: **IWACCE 2027** (full paper due 2027-04-25). Two renderings of the same
text are kept in step by the scripts below: the **Word submission** in the SPIE
A4 template (`word/IWACCE2027_agent_placement.docx`, single column) and the
LaTeX source (`main.tex`, IEEEtran two-column) kept as the working control copy.
Every number in the text, figures and tables is produced from `../results/*/summary.json`
and `../results/*/raw.csv` by `../scripts/make_artifacts.py`; the per-point mapping to
run identifiers is `PROVENANCE.txt`.

## Build

No LaTeX toolchain is installed on the measurement host, so the PDF has not been
compiled locally; the source passes a static check instead (`scripts/check_tex.py`:
all `\input` present, environments balanced, every `\ref`/`\eqref` resolved, every
`\cite` matched to a `\bibitem`, figures present, estimated length 7.9 pages).

**Overleaf (recommended).** New project → upload this whole `paper/` folder
(`main.tex`, `sections/`, `figures/`, `tables/`) → set `main.tex` as the root →
pdfLaTeX ×2. `figures/*.pdf` are vector; `tables/*.tex` are `\input` by the sections.

**Local (if a TeX distribution is installed).**

```bash
cd paper && pdflatex main && pdflatex main
```

**After any data/table change, regenerate — do not edit tables by hand:**

```bash
cd .. && PYTHONPATH=src /usr/bin/python3 scripts/make_artifacts.py
.venv/bin/python scripts/check_tex.py
```

## Word build (SPIE A4 template)

The conference template is the SPIE A4 Word template; the submission is built
from the same `sections/`, `tables/`, `figures/` as `main.tex`:

```bash
/usr/bin/python3 scripts/build_docx.py      # -> paper/word/IWACCE2027_agent_placement.docx
/usr/bin/python3 scripts/proof_docx.py      # -> paper/word/proof.html (verification aid)
node scripts/proof_render.js paper/word/proof.html /tmp/proof.pdf   # Chromium print, page count
```

- `word/spie_a4_shell.docx` is the empty SPIE A4 shell (A4, margins 2.54 /
  1.925 / 4.94 / 1.925 cm, Normal = Times New Roman 10 pt, 16 pt bold title,
  12 pt authors, 9 pt captions, 8 pt table text).
- All 546 inline and display formulas are native Word equations (OMML). Every
  one was round-tripped back to MathML with Word's own `omml2mathml.xsl` and
  parsed without error.
- Two display equations are rewritten for OMML: Eq. (4) carries the
  `ω_cT_c = 0.3` condition in parentheses instead of under the arrow, and
  Eq. (6) is not boxed. Everything else is one-to-one with the LaTeX.
- Figures are placed at 15.2 cm (Fig. 4 at 9.6 cm) from the 300 dpi PNGs;
  table rows carry `keepNext` so a table is never split across pages.
- References are numbered in order of first citation; `10_references.tex` was
  reordered accordingly (`brown2020` is now [5]).
- The HTML proof (Chromium, same margins and fonts) paginates to **13–14 pages**,
  last page a quarter full; Word may differ by about one page. The 7-page
  figure of the first paper was ~2.4k words; this text is ~6.8k words, so at the
  single-column SPIE settings it cannot fit 8 pages without cuts.

## Layout

```
main.tex                 IEEEtran conference class, title/abstract, \input of the sections
sections/01_introduction.tex    I   Introduction (C1–C5), Table 1
sections/02_related.tex         II  Related work (14 references, all cited)
sections/03_criterion.tex       III Criterion: timestamps, PM derivation, zones, P1–P4, Fig. 1
sections/04_method.tex          IV  Testbed, agents, factors, X3 simulation, provenance
sections/05_results.tex         V   Results: baselines, tokens, X3, C/D factors; Figs. 2–5, Tables 2–3
sections/06_audit.tex           VI  Anonymised X4 audit, Table 4
sections/07_discussion.tex      VII What the numbers say, design rules, threats
sections/08_conclusion.tex      VIII Conclusion
sections/09_compliance.tex      Compliance and Disclosure (ethics, anonymisation, COI, AI tools, artifacts)
sections/10_references.tex      thebibliography (14 entries)
figures/fig1..fig5.(pdf|png)    generated; fig1/2/3/5 span both columns, fig4 is one column
tables/table1..4.(tex|md)       generated; table2/3/4 are table*, table1 is single-column
CAPTIONS.md                     full caption drafts (longer than the ones in the paper)
PROVENANCE.txt                  every plotted point → run_id
```

## Decisions already taken (do not reopen without a reason)

- **Table 2 keeps one row per run (10 rows).** Traceability is the point; a compressed
  six-row version would lose the run-level drift visible in `97b0ac54-s2`.
- **X4 is both a table (Table 4) and a paragraph (Sec. VI).** The table carries the
  six-tier verdict split; the paragraph carries the P4 claim and its three limits.
- **Table 1 was reduced to five columns** (class, $T_c$, rate, role, $\alpha T_c$) so it
  fits one column; "example decision" text lives in the prose instead.
- **The audit uses the representative runs** `892acda0-s0` (cloud, $T_{c,\min}=1985$ ms)
  and `537eb793-s0` (rule, $10.6$ ms); the text names them.
- **No number from the ICCTWC 2026 paper is reused**; it is cited as related work only.

## Before submission — TODO

1. **Author block** (`main.tex`, marked `% TODO(authors)`): names, affiliations, e-mail;
   add the conference's required footnote/identity block if the call specifies one.
2. **Compliance wording** (`sections/09_compliance.tex`, marked `% TODO(authors)`):
   confirm the competing-interests and funding sentences.
3. **Template**: the Word build already uses the SPIE A4 template. Confirm the
   call's page limit: the Word proof is 13–14 pages single-column, the IEEEtran
   version 7.9 pages. If the limit is 8 pages, decide between trimming ~2.5k
   words (Secs. IV–V carry most of the redundancy) or submitting the two-column
   rendering.
4. **Compile and eyeball**: no overfull boxes in Tables 2–4, figure text legible at
   100 %, `\ref` numbers in caption prose still match (e.g. "Fig. 2b", "Sec. V").
5. **Artifact archive** (if the call asks for one): zip `protocol.md`, `scripts/`,
   `results/*/manifest.json`, `results/*/summary.json` and `PROVENANCE.txt`.
   `results/` is deliberately git-ignored (tracking it would dirty the tree and break
   the `git_dirty` evidence rule, see `AGENTS.md`).
6. **Anonymity check**: no enterprise name, no identifying production figure anywhere
   (the X4 case is "a machine-tool builder" throughout).

## What is *not* in the paper (and where it is explained)

- **A1 (on-host small model)**: removed from scope in protocol v1.3; stated as a
  limitation in Sec. VII and in the compliance section.
- **N2 (300 s disconnect)**: removed from scope; not mentioned as a result.
- **Superseded runs** (first cloud block with `git_dirty`, the `--max-tokens 64` pilot,
  the n=100 rule pilot): kept on disk and in `RESULTS.md`; the pilot numbers are quoted
  only as motivation (`n=100` vs `n=1000` in Sec. V-A, cap-64 in Sec. V-C).
