"""Normalised networked-control simulation (X3) and thermal plant (X1 seed).

The stability sweep is written in *dimensionless* time so that a single set of
curves covers every loop class from 0.1 ms to 60 s:

    T_c = 1 unit          sampling / decision period of the loop
    tau_tc = tau / T_c    plant time constant in units of T_c
    delta  = L / T_c      decision latency in units of T_c
    jit    = J / T_c      latency jitter (std) in units of T_c
    wc_tc  = omega_c*T_c  design crossover frequency

Plant: G(s) = 1 / (tau*s + 1), PI controller with Ti = tau, gains chosen so
that |C(j wc) G(j wc)| = 1 at the design point; anti-windup on u and on the
integral state.  Delay enters through a delay line on the controller output,
so the phase loss omega_c * L is reproduced exactly (up to the RK/Euler step)
and the simulation can be cross-checked against the analytic PM.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, asdict
from typing import Any

import numpy as np


# --------------------------------------------------------------------------- #
# design
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class LoopDesign:
    tau_tc: float = 3.0     # plant time constant / T_c  (e.g. 3 s thermal lag at T_c = 1 s)
    wc_tc: float = 0.3      # crossover * T_c
    n_sub: int = 20         # integration sub-steps per T_c

    def pi_gains(self) -> tuple[float, float]:
        w = self.wc_tc
        ti = self.tau_tc
        c_shape = float(np.sqrt(1.0 + (1.0 / (w * ti)) ** 2))
        g = float(1.0 / np.sqrt(1.0 + (w * ti) ** 2))
        kp = 1.0 / (c_shape * g)
        ki = kp / ti
        return kp, ki

    def phase_margin_deg(self, delta: float) -> float:
        """Analytic PM of the continuous loop with pure delay delta (in T_c)."""
        kp, ki = self.pi_gains()
        w = self.wc_tc
        c = kp + ki / (1j * w)
        g = 1.0 / (1.0 + 1j * w * self.tau_tc)
        loop = c * g
        pm = 180.0 + float(np.degrees(np.angle(loop))) - float(np.degrees(w * delta))
        return pm


def delta_crit(design: LoopDesign, lo: float = 0.0, hi: float = 200.0, tol: float = 1e-4) -> float:
    """Smallest delta with PM <= 0, by bisection (PM is monotone in delta)."""
    if design.phase_margin_deg(hi) > 0:
        raise ValueError("PM still positive at hi bound; widen hi")
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if design.phase_margin_deg(mid) > 0:
            lo = mid
        else:
            hi = mid
        if hi - lo < tol:
            break
    return 0.5 * (lo + hi)


# --------------------------------------------------------------------------- #
# closed-loop simulation
# --------------------------------------------------------------------------- #


def simulate_loop(
    *,
    delta: float,
    jit: float = 0.0,
    design: LoopDesign | None = None,
    n_tc: int = 160,
    sp_tc: float = 10.0,
    sp: float = 1.0,
    dist_tc: float = 110.0,
    dist: float = 0.25,
    seed: int = 0,
    u_lim: float = 2.0,
) -> dict[str, Any]:
    """One closed-loop run.  Time unit = T_c, so dt = 1/n_sub."""
    design = design or LoopDesign()
    kp, ki = design.pi_gains()
    h = 1.0 / design.n_sub
    n_steps = int(n_tc * design.n_sub)
    rng = np.random.default_rng(seed)

    # jitter: one extra delay draw per controller period, truncated normal on [0, ..]
    n_ctrl = int(np.ceil(n_tc))
    z = np.clip(rng.normal(0.0, 1.0, size=n_ctrl), -3.0, 3.0)
    delays = np.maximum(0.0, delta + jit * z)
    shifts = np.rint(delays / h).astype(int)

    x = 0.0
    integ = 0.0
    y_trace = np.zeros(n_steps + 1)
    t_trace = np.arange(n_steps + 1) * h
    u_applied = 0.0
    in_flight: deque[tuple[int, float]] = deque()  # (delivery_step, u)

    for i in range(n_steps):
        t = i * h
        # controller update at every controller period
        if i % design.n_sub == 0:
            k = i // design.n_sub
            e = sp - x
            integ = float(np.clip(integ + e * 1.0, -20.0, 20.0))  # dt = 1.0 T_c
            u = float(np.clip(kp * e + ki * integ, -u_lim, u_lim))
            shift = int(shifts[min(k, n_ctrl - 1)])
            in_flight.append((i + shift, u))
        # deliver every command whose transport delay has elapsed; latest wins
        while in_flight and in_flight[0][0] <= i:
            u_applied = in_flight.popleft()[1]
        d_step = dist if t >= dist_tc else 0.0
        dx = (-x + 1.0 * (u_applied + d_step)) / design.tau_tc
        x += h * dx
        y_trace[i + 1] = x

    y = y_trace
    e = sp - y
    mask_step = t_trace >= sp_tc
    peak = float(np.max(y[mask_step])) if mask_step.any() else float(np.max(y))
    overshoot = (peak - sp) / sp * 100.0

    # settling (2 % band) after the set-point step, measured before the disturbance
    win = (t_trace >= sp_tc) & (t_trace < dist_tc)
    out_band = np.where(win & (np.abs(e) > 0.02 * sp))[0]
    settle = float(t_trace[out_band[-1]]) - sp_tc if out_band.size else 0.0

    post = t_trace >= dist_tc
    rec_out = np.where(post & (np.abs(e) > 0.05 * sp))[0]
    recover = float(t_trace[rec_out[-1]]) - dist_tc if rec_out.size else 0.0

    iae = float(np.sum(np.abs(e)) * h)
    # "unstable" must be detectable even when the controller saturates, so a
    # sustained oscillation in the tail counts as failure just like blow-up.
    tail = t_trace >= 0.8 * t_trace[-1]
    tail_rms = float(np.sqrt(np.mean(np.square(e[tail]))))
    unstable = bool(
        (not np.isfinite(peak)) or peak > 5.0 * sp or tail_rms > 0.10 * sp
    )

    return {
        "delta": delta,
        "jitter": jit,
        "tau_tc": design.tau_tc,
        "wc_tc": design.wc_tc,
        "seed": seed,
        "pm_deg": design.phase_margin_deg(delta),
        "overshoot_pct": float(overshoot),
        "peak": peak,
        "settle_tc": settle,
        "recover_tc": recover,
        "iae": iae,
        "unstable": unstable,
    }


def sweep(
    *,
    deltas: list[float],
    jitters: list[float],
    seeds: list[int],
    design: LoopDesign | None = None,
    n_tc: int = 160,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for d in deltas:
        for j in jitters:
            for s in seeds:
                rows.append(
                    simulate_loop(delta=d, jit=j, design=design, n_tc=n_tc, seed=s)
                )
    return rows


def aggregate(rows: list[dict[str, Any]], by: tuple[str, ...] = ("delta", "jitter")) -> list[dict[str, Any]]:
    """Mean/std aggregation over seeds for reporting; mean+-std is what the paper prints."""
    groups: dict[tuple, list[dict]] = {}
    for r in rows:
        groups.setdefault(tuple(r[k] for k in by), []).append(r)
    out: list[dict[str, Any]] = []
    for key, grp in sorted(groups.items()):
        rec: dict[str, Any] = {k: v for k, v in zip(by, key)}
        rec["n"] = len(grp)
        for m in ("overshoot_pct", "settle_tc", "recover_tc", "iae", "pm_deg"):
            vals = np.array([g[m] for g in grp], dtype=float)
            rec[f"{m}_mean"] = float(vals.mean())
            rec[f"{m}_std"] = float(vals.std(ddof=1)) if vals.size > 1 else 0.0
        rec["unstable_rate"] = float(np.mean([g["unstable"] for g in grp]))
        out.append(rec)
    return out


# --------------------------------------------------------------------------- #
# thermal plant (X1 seed: spindle thermal error, first order + dead time)
# --------------------------------------------------------------------------- #


@dataclass
class Fopdt:
    """K: um per unit input, tau_s: thermal time constant, theta_s: dead time."""

    k: float = 15.0
    tau_s: float = 900.0
    theta_s: float = 30.0
    y0: float = 0.0

    def step_response(self, t: np.ndarray | float, u: np.ndarray | float) -> np.ndarray:
        t = np.atleast_1d(np.asarray(t, dtype=float))
        u = np.atleast_1d(np.asarray(u, dtype=float))
        if u.size == 1:
            u = np.full_like(t, float(u[0]))
        u_eff = np.where(t >= self.theta_s, u, 0.0)
        y = np.zeros_like(t)
        y_prev = self.y0
        for i in range(t.size):
            dt = float(t[i] - (t[i - 1] if i else 0.0))
            if dt <= 0:
                y[i] = y_prev
                continue
            target = self.k * float(u_eff[i])
            y_prev = y_prev + dt * (target - y_prev) / self.tau_s
            y[i] = y_prev
        return y
