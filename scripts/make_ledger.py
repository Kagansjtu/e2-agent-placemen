#!/usr/bin/env python
"""Regenerate RESULTS.md — the run ledger (every number in the paper must trace to a run_id).

    .venv/bin/python scripts/make_ledger.py

Scans results/e2_latency and results/x3_boundary for manifest.json + summary.json,
prints one line per run, writes RESULTS.md at the repo root.  Read-only on results/.

status:
  formal      clean tree (git_dirty == false) at the recorded git_sha
  dirty       run was made with uncommitted changes -> never enters a main table
  superseded  listed in SUPERSEDED below (kept on disk, not deleted)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "RESULTS.md"

# runs that are kept on disk but must not be cited as formal results
SUPERSEDED: set[str] = {
    # 第一批 A2 六格（含 2 格脏树 + 1 个 stray 格）：protocol v1.3 §5.3 决定 B 块整组重跑，
    # 全部 6 格在 2027-01-01 块 B 落盘后标 superseded（见 protocol §5.8）
    "20270101T085140458Z-9e26f812-s0",
    "20270101T085353931Z-f8649f79-s1",
    "20270101T082657017Z-9e26f812-s0",
    "20270101T085609311Z-e3bdb034-s2",
    "20270101T085914316Z-e49e0185-s0",
    "20270101T090413832Z-d8aed2e5-s1",
    "20270101T090546047Z-5387629c-s2",
    # P3 首格：--max-tokens 64 未改变输出长度且 manifest 未记 agent 配置（v1.2 作废）
    "20270101T091144381Z-fcf6d6a7-s0",
    # X3 预校验（20 seeds，粗网格，已被块 R 的 30 seeds 正式 run 取代）
    "20270101T034333352Z-871b14f8-s0",
    # A0 旧基线（n=500，无 load/fault 字段，已被块 A0 的 n=1000 取代）
    "20270101T034320894Z-b4388ae1-s0",
    "20270101T034324527Z-a2e73b14-s0",
    "20270101T034327389Z-d842ca60-s0",
    "20270101T041222672Z-ba97eb64-s0",
}


def fnum(x, nd=3):
    return "" if x is None else f"{x:.{nd}f}"


def band_letters(placement: dict) -> str:
    order = ["L1_servo_current", "L2_interpolation", "L3_thermal_fast",
             "L4_thermal_comp", "L5_adaptive_process", "L6_scheduling"]
    m = {"admissible": "A", "degraded": "D", "unstable": "U"}
    return "".join(m.get(placement.get(k, ""), "?") for k in order)


def status_of(run_id: str, m: dict) -> str:
    if m.get("git_dirty") and run_id not in SUPERSEDED:
        return "dirty"
    return "superseded" if run_id in SUPERSEDED else "formal"


def collect():
    lat, x3 = [], []
    for p in sorted((ROOT / "results" / "e2_latency").glob("*")):
        mp, sp = p / "manifest.json", p / "summary.json"
        if not (mp.exists() and sp.exists()):
            continue
        m, s = json.loads(mp.read_text()), json.loads(sp.read_text())
        cfg = m.get("config", {})
        adm = s.get("admissibility", {}) or {}
        lat.append({
            "run_id": p.name, "created": m.get("created_utc", ""), "notes": m.get("notes", ""),
            "agent": m.get("agent", ""), "path": cfg.get("path", ""), "bus": m.get("bus_mode", ""),
            "load": m.get("load", ""), "fault": m.get("fault", ""), "n": s.get("n_ok", 0),
            "fail": s.get("n_failed", 0), "p50": s.get("latency_ms", {}).get("p50"),
            "p95": s.get("latency_ms", {}).get("p95"), "sd": s.get("latency_ms", {}).get("std"),
            "tmin": (adm.get("min_loop_period_s") or 0.0) * 1e3,
            "bands": band_letters(adm.get("placement", {}) or {}),
            "git": (m.get("git_sha") or "")[:7], "status": status_of(p.name, m),
            "pad": (m.get("agent_config") or {}).get("pad_k"),
        })
    for p in sorted((ROOT / "results" / "x3_boundary").glob("*")):
        mp, sp = p / "manifest.json", p / "summary.json"
        if not (mp.exists() and sp.exists()):
            continue
        m, s = json.loads(mp.read_text()), json.loads(sp.read_text())
        cfg = m.get("config", {})
        x3.append({
            "run_id": p.name, "created": m.get("created_utc", ""), "tau": cfg.get("tau"),
            "n_tc": cfg.get("n_tc"), "deltas": cfg.get("deltas", ""),
            "dc": s.get("delta_crit_pm0"), "emp": s.get("delta_crit_empirical"),
            "git": (m.get("git_sha") or "")[:7], "status": status_of(p.name, m),
        })
    return lat, x3


def main() -> int:
    lat, x3 = collect()
    L: list[str] = []
    L.append("# RESULTS — 运行台账（自动生成）")
    L.append("")
    L.append("由 `scripts/make_ledger.py` 扫描 `results/` 生成，**不要手改**；重跑脚本即可。")
    L.append("`status`: `formal` = 可进正文；`dirty` = 跑时工作树未提交，不进主表；"
             "`superseded` = 保留在盘但已被后续正式 run 取代。")
    L.append("")
    L.append("## E2 时延测试台（results/e2_latency）")
    L.append("")
    L.append("| run_id | notes | agent | P | bus | load | fault | n | fail | p50 | p95 | σ | Tmin(ms) | bands | git | status |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in sorted(lat, key=lambda r: r["created"]):
        if not r["bands"] and not r["p95"]:
            continue
        L.append(
            f"| `{r['run_id']}` | {r['notes']} | {r['agent']} | {r['path']} | {r['bus']} | "
            f"{r['load']} | {r['fault']} | {r['n']} | {r['fail']} | {fnum(r['p50'])} | {fnum(r['p95'])} | "
            f"{fnum(r['sd'])} | {fnum(r['tmin'], 2)} | `{r['bands']}` | {r['git']} | {r['status']} |"
        )
    L.append("")
    L.append("## X3 稳定性扫频（results/x3_boundary）")
    L.append("")
    L.append("| run_id | tau | n_tc | deltas | δ_crit (PM=0) | δ_crit (grid) | git | status |")
    L.append("|---|---|---|---|---|---|---|---|")
    for r in sorted(x3, key=lambda r: r["created"]):
        L.append(
            f"| `{r['run_id']}` | {r['tau']:g} | {r['n_tc']} | `{r['deltas']}` | "
            f"{fnum(r['dc'], 3)} | {r['emp']} | {r['git']} | {r['status']} |"
        )
    L.append("")
    OUT.write_text("\n".join(L) + "\n")
    print(f"wrote {OUT}  ({len(lat)} latency runs, {len(x3)} x3 runs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
