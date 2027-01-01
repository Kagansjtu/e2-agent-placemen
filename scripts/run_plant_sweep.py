#!/usr/bin/env python
"""X3: normalised stability / jitter sweep and the empirical failure boundary.

Outputs results/x3_boundary/<run_id>/{manifest.json, raw.csv, summary.json}.

    python scripts/run_plant_sweep.py --tau 3 --wc 0.3 --seeds 30
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ebp import core, plant  # noqa: E402


def parse_floats(text: str) -> list[float]:
    return [float(x) for x in text.split(",") if x.strip()]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tau", type=float, default=3.0, help="plant time constant / T_c")
    ap.add_argument("--wc", type=float, default=0.3, help="crossover * T_c")
    ap.add_argument("--deltas", default="0,0.25,0.5,1,1.5,2,2.5,3,4,5,6")
    ap.add_argument("--jitters", default="0,0.1,0.2,0.4")
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--n-tc", type=int, default=160)
    ap.add_argument("--out", default=str(ROOT / "results"))
    args = ap.parse_args()

    design = plant.LoopDesign(tau_tc=args.tau, wc_tc=args.wc)
    deltas = parse_floats(args.deltas)
    jitters = parse_floats(args.jitters)
    seeds = list(range(args.seeds))

    rows = plant.sweep(deltas=deltas, jitters=jitters, seeds=seeds, design=design, n_tc=args.n_tc)
    agg = plant.aggregate(rows)

    dc = plant.delta_crit(design)                     # analytic: PM = 0
    emp = [r for r in agg if r["jitter"] == 0.0]
    first_fail = next((r["delta"] for r in emp if r["unstable_rate"] >= 0.5), None)
    rule = core.AdmissibilityRule()

    summary = {
        "design": {"tau_tc": args.tau, "wc_tc": args.wc, "pi_gains": design.pi_gains()},
        "pm0_deg": design.phase_margin_deg(0.0),
        "delta_crit_pm0": dc,
        "delta_crit_empirical": first_fail,
        "alpha_safe": rule.alpha_safe,
        "alpha_pm_budget": core.design_alpha(11.5, args.wc),
        "n_seeds": args.seeds,
        "aggregate": agg,
    }

    cfg = {k: v for k, v in vars(args).items() if k != "out"}
    manifest = core.build_manifest(cfg, 0, notes="X3 normalized stability sweep")
    run_dir = core.write_run(Path(args.out) / "x3_boundary", manifest, agg, summary)
    print(f"run_dir: {run_dir}")
    print(f"delta_crit (PM=0, analytic) = {dc:.3f}   empirical 50% failure = {first_fail}")
    print(f"alpha_safe = {rule.alpha_safe}   alpha(11.5 deg budget) = {summary['alpha_pm_budget']:.3f}")
    print(f"{'delta':>6} {'PM':>7} {'os%':>8} {'os_std':>7} {'IAE':>8} {'fail%':>7}")
    for r in emp:
        print(f"{r['delta']:>6.2f} {r['pm_deg_mean']:>7.1f} {r['overshoot_pct_mean']:>8.1f} "
              f"{r['overshoot_pct_std']:>7.2f} {r['iae_mean']:>8.3f} {100*r['unstable_rate']:>7.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
