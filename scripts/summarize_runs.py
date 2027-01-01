#!/usr/bin/env python
"""Print one compact table for a set of run directories.

Usage:
    python scripts/summarize_runs.py results/e2_latency/<run_id> [<run_id> ...]
    python scripts/summarize_runs.py results/e2_latency/*

Reads summary.json / manifest.json of each run and prints, per run: path,
bus_mode, seed, n_ok, p50/p95/p99/std (ms), the bootstrap CI of p95,
the minimum admissible loop period T_c,min (ms) and the six-band verdict.

Placement legend: six loop classes L1..L6 in the order of core.LOOP_CLASSES
(L1 = 10 kHz servo ... L6 = 1/min scheduling); A = admissible, D = degraded,
U = unstable.  Nothing here writes to disk: results/ stays read-only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ebp.core import LOOP_CLASSES  # noqa: E402

VERDICT_CODE = {"admissible": "A", "degraded": "D", "unstable": "U"}
SHORT_LOOP = {k: f"L{i + 1}" for i, k in enumerate(LOOP_CLASSES)}


def load(run_dir: Path) -> tuple[dict, dict]:
    with (run_dir / "summary.json").open(encoding="utf-8") as fh:
        summary = json.load(fh)
    manifest_path = run_dir / "manifest.json"
    manifest = {}
    if manifest_path.exists():
        with manifest_path.open(encoding="utf-8") as fh:
            manifest = json.load(fh)
    return summary, manifest


def num(x: float) -> str:
    """Adaptive precision: sub-ms values keep 3 decimals instead of collapsing to 0.0."""
    if x < 1:
        return f"{x:.3f}"
    if x < 10:
        return f"{x:.2f}"
    return f"{x:.1f}"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="*", help="run directories (or wildcard-expanded paths)")
    args = ap.parse_args()
    if not args.runs:
        ap.error("give at least one run directory")

    header = (
        f"{'run_id':<34} {'agent':<13} {'path':<4} {'bus_mode':<8} {'ld':<3} {'flt':<3} {'seed':>4} {'n_ok':>5} "
        f"{'pad':>3} {'out':>4} "
        f"{'p50':>8} {'p95':>8} {'p99':>8} {'std':>7} {'p95_ci95':<20} "
        f"{'Tmin_ms':>8}  L1..L6"
    )
    print(header)
    print("-" * len(header))

    created: list[str] = []
    for raw in args.runs:
        d = Path(raw)
        if not d.is_dir():
            print(f"{d.name:<34}  (not a directory)", file=sys.stderr)
            continue
        s, m = load(d)
        lat = s.get("latency_ms", {})
        adm = s.get("admissibility", {})
        ci = lat.get("p95_ci95")
        ci_txt = f"[{num(ci[0])}, {num(ci[1])}]" if ci else "-"
        placement = adm.get("placement", {})
        bands = " ".join(
            VERDICT_CODE.get(placement.get(name, ""), "-") for name in LOOP_CLASSES
        )
        tmin = adm.get("min_loop_period_s")
        pad = (m.get("agent_config") or {}).get("pad_k", "-")
        tok = s.get("tokens") or {}
        out_p50 = tok.get("out_p50", tok.get("out_mean"))  # older summaries lack out_p50
        out_txt = "-" if out_p50 is None else f"{out_p50:.0f}"
        load_lvl = (s.get("load") or {}).get("level") or m.get("load", "-")
        fault_lvl = (s.get("fault") or {}).get("level") or m.get("fault", "-")
        row = (
            f"{d.name:<34} {s.get('agent', '-'):<13} {s.get('path', '-'):<4} {s.get('bus_mode', '-'):<8} "
            f"{load_lvl:<3} {fault_lvl:<3} "
            f"{s.get('seed', 0):>4} {s.get('n_ok', 0):>5} "
            f"{str(pad):>3} {out_txt:>4} "
            f"{num(lat.get('p50', float('nan'))):>8} {num(lat.get('p95', float('nan'))):>8} "
            f"{num(lat.get('p99', float('nan'))):>8} {num(lat.get('std', float('nan'))):>7} "
            f"{ci_txt:<20} {num((tmin or 0) * 1e3):>8}  {bands}"
        )
        print(row)
        if m.get("created_utc"):
            created.append(f"{m['created_utc']}  {d.name}")

    if created:
        print("\ncreated_utc (first -> last):")
        print(f"  {min(created)[:19]}  ...  {max(created)[:19]}")
        if len(created) > 1:
            print("  注：协议要求同一组比较落在 2 小时窗口内，请核对上面首末时差。")
    print("\nL1..L6 = " + ", ".join(f"{SHORT_LOOP[k]}={v}s" for k, v in LOOP_CLASSES.items()))
    print("A=admissible  D=degraded  U=unstable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
