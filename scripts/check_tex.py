#!/usr/bin/env python3
"""Static sanity checks for paper/main.tex (no LaTeX toolchain required).

Checks: every \\input exists; environments balance; every \\ref/\\eqref has a
label, every \\cite has a bibitem; no duplicate labels; figures/tables exist;
then prints a word count and an estimated page count for IEEEtran two-column.
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper"
# Source directory: paper/ by default (SCI full), or a subdirectory given as
# argv[1] (e.g. "conf" for the conference cut).  Figures fall back to paper/figures.
SRC = PAPER / sys.argv[1] if len(sys.argv) > 1 else PAPER
ENTRY = SRC / "main.tex"

ENV_RE = re.compile(r"\\(begin|end)\{([A-Za-z*]+)\}")
INPUT_RE = re.compile(r"\\input\{([^}]+)\}")
LABEL_RE = re.compile(r"\\label\{([^}]+)\}")
REF_RE = re.compile(r"\\(?:eq)?ref\{([^}]+)\}")
CITE_RE = re.compile(r"\\cite\{([^}]+)\}")
GRAPHICS_RE = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}")
BIBITEM_RE = re.compile(r"\\bibitem\{([^}]+)\}")


def expand(path: Path, seen: set[Path] | None = None) -> str:
    """Concatenate a file with all its \\input children, in order."""
    seen = seen or set()
    if path in seen:
        raise SystemExit(f"cyclic input: {path}")
    seen = seen | {path}
    text = path.read_text(encoding="utf-8")
    out = []
    pos = 0
    for m in INPUT_RE.finditer(text):
        out.append(text[pos:m.start()])
        child = resolve(m.group(1), path)
        out.append(expand(child, seen))
        pos = m.end()
    out.append(text[pos:])
    return "".join(out)


def resolve(name: str, origin: Path) -> Path:
    name = name.strip()
    cands = [origin.parent / name]
    # \input{tables/table1_loop_classes} -> relative to paper/, add .tex
    cands.append(SRC / name)
    cands.append(SRC / (name + ".tex"))
    cands.append(PAPER / name)
    cands.append(PAPER / (name + ".tex"))
    for c in cands:
        if c.exists() and c.is_file():
            return c
    raise SystemExit(f"missing \\input target: {name} (from {origin})")


def strip_comments(text: str) -> str:
    return "\n".join(re.sub(r"(?<!\\)%.*", "", line) for line in text.splitlines())


def main() -> int:
    full = strip_comments(expand(ENTRY))
    tex = strip_comments(Path(SRC / "main.tex").read_text(encoding="utf-8"))

    errors: list[str] = []

    # 1. environments balance (over the expanded body, minus the preamble part)
    body = full[full.index("\\begin{document}"):]
    stack: list[tuple[str, int]] = []
    for m in ENV_RE.finditer(body):
        kind, name = m.group(1), m.group(2)
        if kind == "begin":
            stack.append((name, body[:m.start()].count("\n") + 1))
        else:
            if not stack:
                errors.append(f"stray \\end{{{name}}}")
            elif stack[-1][0] != name:
                errors.append(f"\\end{{{name}}} closes \\begin{{{stack[-1][0]}}}")
                stack.pop()
            else:
                stack.pop()
    for name, line in stack:
        errors.append(f"unclosed \\begin{{{name}}} (near body line {line})")

    # 2. labels / refs / cites
    labels = LABEL_RE.findall(body)
    dup = [k for k, v in Counter(labels).items() if v > 1]
    errors += [f"duplicate label {k}" for k in dup]
    refs = set(REF_RE.findall(body))
    missing_ref = sorted(refs - set(labels))
    errors += [f"\\ref to undefined label: {k}" for k in missing_ref]
    unused = sorted(set(labels) - refs)
    bib = set(BIBITEM_RE.findall(body))
    cites = {k.strip() for grp in CITE_RE.findall(body) for k in grp.split(",")}
    errors += [f"\\cite to missing bibitem: {k}" for k in sorted(cites - bib)]
    uncited = sorted(bib - cites)

    # 3. graphics
    for g in GRAPHICS_RE.findall(tex + body):
        cands = [SRC / g, SRC / "figures" / g, PAPER / g, PAPER / "figures" / g]
        if not any(c.exists() for c in cands):
            errors.append(f"missing figure file: {g}")

    # 4. word counts (strip markup)
    plain = re.sub(r"\\[A-Za-z]+\*?(?:\[[^\]]*\])?", " ", body)
    plain = re.sub(r"[{}$\\]", " ", plain)
    words = re.findall(r"[A-Za-z][A-Za-z\-']+", plain)
    body_text = body[body.index("\\begin{abstract}") if "\\begin{abstract}" in body else 0:]
    n_words = len(words)

    # words that live inside floats are accounted for by float area, not by text
    float_text = 0
    for m in re.finditer(r"\\begin\{(figure\*?|table\*?)\}.*?\\end\{\1\}", body, flags=re.S):
        chunk = re.sub(r"\\[A-Za-z]+\*?(?:\[[^\]]*\])?", " ", m.group(0))
        chunk = re.sub(r"[{}$\\]", " ", chunk)
        float_text += len(re.findall(r"[A-Za-z][A-Za-z\-']+", chunk))
    text_words = n_words - float_text

    # rough page estimate: IEEE two-column ~1000 words/page of pure text;
    # figures and tables consume space on top of that.
    figs = Counter()
    for m in ENV_RE.finditer(body):
        pass
    n_wide_fig = len(re.findall(r"\\begin\{figure\*\}", body))
    n_col_fig = len(re.findall(r"\\begin\{figure\}", body))
    n_wide_tab = len(re.findall(r"\\begin\{table\*\}", body))
    n_col_tab = len(re.findall(r"\\begin\{table\}", body))
    float_in = n_wide_fig * 3.1 + n_col_fig * 2.2 + n_wide_tab * 2.1 + n_col_tab * 1.4
    text_pages = (text_words / 1000.0) * 0.92        # 0.92 page per 1000 words
    total_pages = text_pages + float_in / 9.6

    print(f"body words (approx)      : {n_words} (text {text_words}, floats {float_text})")
    print(f"wide figures / 1-col figs: {n_wide_fig} / {n_col_fig}")
    print(f"wide tables / 1-col tabs : {n_wide_tab} / {n_col_tab}")
    print(f"refs cited / bib entries : {len(cites)} / {len(bib)}")
    print(f"unused labels            : {unused or 'none'}")
    print(f"uncited bib entries      : {uncited or 'none'}")
    print(f"estimated pages          : {total_pages:.1f}")
    if errors:
        print("\nERRORS:")
        for e in errors:
            print("  -", e)
        return 1
    print("\nstatic checks: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
