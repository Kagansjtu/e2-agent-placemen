# Manuscript — *Where May an Agent Sit? Latency-Bounded Placement of Learning Agents in Real-Time IIoT Control Loops*

Target: **IWACCE 2027** (double-column, 7–8 pages, full paper due 2027-04-25).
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
3. **Template**: if IWACCE 2027 distributes its own `.sty`/Word template, keep the
   section structure and port the text; check the page limit on the compiled PDF
   (the static estimate is 7.9 pages; wide floats sit at the top of pages).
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
