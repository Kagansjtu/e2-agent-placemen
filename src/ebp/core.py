"""Core primitives for the EBP (Edge-Boundary Placement) benchmark.

Everything here is unit-testable without network, broker or model access:
clock, run manifest, latency summarisation, admissibility criterion.

Single-host measurement rule: `now_ns()` reads the host monotonic clock
(mach_absolute_time / CLOCK_MONOTONIC).  If a later version distributes the
benchmark over two hosts, this file must be forked: cross-host timestamps are
NOT comparable without an explicit offset estimate.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import platform
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any, Iterable, Sequence

import numpy as np

SCHEMA_VERSION = "ebp-1.0"

# --------------------------------------------------------------------------- #
# clock
# --------------------------------------------------------------------------- #


def load_dotenv(path: str | Path | None = None) -> dict[str, str]:
    """Minimal .env reader (KEY=VALUE, '#' comments).  Never overrides real env vars.

    Default location is <project_root>/.env, which is git-ignored: the API key
    must never enter a commit or a run manifest.
    """
    p = Path(path) if path else Path(__file__).resolve().parents[2] / ".env"
    out: dict[str, str] = {}
    if not p.exists():
        return out
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if not k:
            continue
        if k not in os.environ:
            os.environ[k] = v
        out[k] = v
    return out


def now_ns() -> int:
    """Monotonic nanoseconds, comparable across processes on the same host."""
    return time.perf_counter_ns()


def wall_ns() -> int:
    """Wall-clock nanoseconds, used only as a human-readable anchor."""
    return time.time_ns()


# --------------------------------------------------------------------------- #
# hashing / manifest
# --------------------------------------------------------------------------- #


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def config_hash(obj: Any) -> str:
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def _git(*args: str) -> str | None:
    try:
        return subprocess.check_output(
            ["git", *args], text=True, stderr=subprocess.DEVNULL, timeout=5
        ).strip()
    except Exception:  # not a repo, no git, or timeout
        return None


def git_state() -> dict[str, Any]:
    sha = _git("rev-parse", "HEAD")
    porcelain = _git("status", "--porcelain")
    return {
        "git_sha": sha,
        "git_dirty": (None if porcelain is None else bool(porcelain)),
    }


def _sysctl(key: str) -> str | None:
    try:
        return subprocess.check_output(
            ["sysctl", "-n", key], text=True, stderr=subprocess.DEVNULL, timeout=5
        ).strip()
    except Exception:
        return None


def host_info() -> dict[str, Any]:
    mem_bytes = _sysctl("hw.memsize")
    return {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": _sysctl("machdep.cpu.brand_string") or platform.processor() or None,
        "cpu_count": os.cpu_count(),
        "memory_gb": (round(int(mem_bytes) / 2**30, 1) if mem_bytes else None),
        "python": sys.version.split()[0],
    }


_PKGS = ("asyncua", "aiomqtt", "httpx", "numpy", "pytest", "PyYAML")


def pkg_versions() -> dict[str, str | None]:
    out: dict[str, str | None] = {}
    for name in _PKGS:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = None
    return out


def make_run_id(cfg: dict[str, Any], seed: int) -> str:
    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y%m%dT%H%M%S") + f"{now.microsecond // 1000:03d}Z"
    return f"{stamp}-{config_hash(cfg)[:8]}-s{seed}"


def build_manifest(
    cfg: dict[str, Any],
    seed: int,
    *,
    notes: str = "",
    run_id: str | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    m: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "run_id": run_id or make_run_id(cfg, seed),
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seed": seed,
        "config": cfg,
        "config_hash": config_hash(cfg),
        "host": host_info(),
        "packages": pkg_versions(),
        "notes": notes,
    }
    m.update(git_state())
    if extra:
        m.update(extra)
    return m


def write_run(
    out_root: str | Path,
    manifest: dict[str, Any],
    rows: Sequence[dict[str, Any]],
    summary: dict[str, Any],
    *,
    raw_suffix: str = ".csv",
) -> Path:
    """Materialise one immutable run directory.

    Layout:  results/<experiment>/<run_id>/{manifest.json, raw.csv, summary.json}
    Refuses to overwrite an existing run directory: a number in the paper must
    map to exactly one run_id, never to a re-run that silently replaced it.
    """
    run_dir = Path(out_root) / manifest["run_id"]
    if run_dir.exists():
        raise FileExistsError(f"run directory already exists: {run_dir}")
    run_dir.mkdir(parents=True)

    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (run_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    if rows:
        keys: list[str] = list(rows[0].keys())
        for r in rows[1:]:
            for k in r:
                if k not in keys:
                    keys.append(k)
        import csv

        with (run_dir / f"raw{raw_suffix}").open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            for r in rows:
                w.writerow(r)
    return run_dir


# --------------------------------------------------------------------------- #
# samples and summaries
# --------------------------------------------------------------------------- #


@dataclass
class LatencySample:
    """One closed-loop decision cycle, instrumented at four boundaries."""

    idx: int
    path: str
    agent: str
    seed: int
    t_trigger_ns: int
    t_detect_ns: int
    t_decide_ns: int
    t_commit_ns: int
    out_tokens: int = 0
    prompt_tokens: int = 0
    ok: bool = True
    timed_out: bool = False
    note: str = ""

    @property
    def latency_ms(self) -> float:
        return (self.t_commit_ns - self.t_trigger_ns) / 1e6

    @property
    def detect_ms(self) -> float:
        return (self.t_detect_ns - self.t_trigger_ns) / 1e6

    @property
    def infer_ms(self) -> float:
        return (self.t_decide_ns - self.t_detect_ns) / 1e6

    @property
    def commit_ms(self) -> float:
        return (self.t_commit_ns - self.t_decide_ns) / 1e6

    def to_row(self) -> dict[str, Any]:
        d = asdict(self)
        d.update(
            latency_ms=round(self.latency_ms, 4),
            detect_ms=round(self.detect_ms, 4),
            infer_ms=round(self.infer_ms, 4),
            commit_ms=round(self.commit_ms, 4),
        )
        return d


def summarize_latency(
    values_ms: Sequence[float],
    *,
    seed: int = 0,
    n_boot: int = 2000,
    alpha_ci: float = 0.05,
) -> dict[str, Any]:
    """Quantiles, dispersion and a bootstrap CI for p95.

    LLM latency is right-skewed, so the p95 CI is reported with every summary
    instead of being assumed narrow.  n=200 typically gives a CI of about
    +-20-25 % on p95; that width is part of the result, not a footnote.
    """
    arr = np.asarray(list(values_ms), dtype=float)
    n = int(arr.size)
    if n == 0:
        return {"n": 0}
    p50, p90, p95, p99 = np.percentile(arr, [50, 90, 95, 99])
    sigma = float(arr.std(ddof=1)) if n > 1 else 0.0
    out: dict[str, Any] = {
        "n": n,
        "mean": float(arr.mean()),
        "std": sigma,
        "min": float(arr.min()),
        "max": float(arr.max()),
        "p50": float(p50),
        "p90": float(p90),
        "p95": float(p95),
        "p99": float(p99),
        "iqr": float(np.percentile(arr, 75) - np.percentile(arr, 25)),
        "jitter_ratio": (sigma / float(p50)) if p50 > 0 else None,
    }
    if n >= 30:
        rng = np.random.default_rng(seed)
        idx = rng.integers(0, n, size=(n_boot, n))
        boot = np.percentile(arr[idx], 95, axis=1)
        lo, hi = np.percentile(boot, [100 * alpha_ci / 2, 100 * (1 - alpha_ci / 2)])
        out["p95_ci95"] = [float(lo), float(hi)]
    return out


# --------------------------------------------------------------------------- #
# admissibility criterion
# --------------------------------------------------------------------------- #


def design_alpha(phase_budget_deg: float, wc_tc: float) -> float:
    """Largest L/T_c that spends at most `phase_budget_deg` of phase margin.

    A transport delay L inside a loop of crossover omega_c costs
    delta_phi = omega_c * L (rad).  Writing omega_c = wc_tc / T_c gives
    L/T_c <= radians(budget) / wc_tc.  With budget 11.5 deg (0.2 rad) and
    wc_tc = 0.3 this yields alpha ~= 0.67; a 9 deg budget yields ~0.5.
    """
    return math.radians(phase_budget_deg) / wc_tc


@dataclass(frozen=True)
class AdmissibilityRule:
    """Proposition P1 of protocol.md, in executable form.

    admissible : L_p95 + k * sigma <= alpha_safe * T_c   (design rule)
    degraded   : ratio met, but delta_p95 still below the instability boundary
    unstable   : L_p95 / T_c >= delta_crit
    """

    alpha_safe: float = 0.5
    k_sigma: float = 3.0
    delta_crit: float = 3.5

    def budget_ms(self, tc_s: float) -> float:
        return self.alpha_safe * tc_s * 1e3

    def ratio(self, l_p95_ms: float, sigma_ms: float, tc_s: float) -> float:
        return (l_p95_ms + self.k_sigma * sigma_ms) / (tc_s * 1e3)

    def admissible(self, l_p95_ms: float, sigma_ms: float, tc_s: float) -> bool:
        return self.ratio(l_p95_ms, sigma_ms, tc_s) <= self.alpha_safe

    def min_loop_period_s(self, l_p95_ms: float, sigma_ms: float) -> float:
        """Smallest T_c for which the agent is still admissible in-loop."""
        return (l_p95_ms + self.k_sigma * sigma_ms) / 1e3 / self.alpha_safe

    def verdict(self, l_p95_ms: float, sigma_ms: float, tc_s: float) -> str:
        if (l_p95_ms / 1e3) / tc_s >= self.delta_crit:
            return "unstable"
        if self.admissible(l_p95_ms, sigma_ms, tc_s):
            return "admissible"
        return "degraded"

    def to_dict(self) -> dict[str, float]:
        return asdict(self)


# nominal industrial loop classes (s) used for the placement audit table
LOOP_CLASSES: dict[str, float] = {
    "L1_servo_current": 1e-4,     # 10 kHz current/velocity loop
    "L2_interpolation": 1e-3,     # 1 kHz position / interpolation
    "L3_thermal_fast": 1e-2,      # 100 Hz spindle thermal guard
    "L4_thermal_comp": 1.0,       # 1 Hz compensation update
    "L5_adaptive_process": 10.0,  # 0.1 Hz feed/override adaptation
    "L6_scheduling": 60.0,        # 1/min re-planning
}
