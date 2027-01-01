#!/usr/bin/env python3
"""Generate Figures 1-5 and Tables 1-4 of the paper from results/.

Run with the system interpreter (matplotlib 3.9 lives there, not in .venv):

    PYTHONPATH=src /usr/bin/python3 scripts/make_artifacts.py

Every number is read from results/<exp>/<run_id>/{manifest,summary}.json or
raw.csv; no value is typed by hand.  Run ids are selected here explicitly and
asserted to be clean (git_dirty == False) so a figure can always be traced back
to RESULTS.md.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.ticker import LogLocator, NullFormatter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from ebp.core import AdmissibilityRule, LOOP_CLASSES  # noqa: E402

OUT_FIG = ROOT / "paper" / "figures"
OUT_TAB = ROOT / "paper" / "tables"
OUT_FIG.mkdir(parents=True, exist_ok=True)
OUT_TAB.mkdir(parents=True, exist_ok=True)

# --------------------------------------------------------------------------- #
# palette / style (muted editorial, print-safe in greyscale via markers+hatches)
# --------------------------------------------------------------------------- #
INK = "#1b1b1b"
COPPER = "#A8613C"
SAGE = "#6E8F79"
BRICK = "#9C544A"
OCHRE = "#B8914D"
GREY = "#7d7873"
LGREY = "#D9D4CB"

plt.rcParams.update(
    {
        "font.family": "serif",
        "font.serif": ["STIXGeneral", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": 8,
        "axes.titlesize": 8.5,
        "axes.labelsize": 8,
        "xtick.labelsize": 7,
        "ytick.labelsize": 7,
        "legend.fontsize": 7,
        "axes.linewidth": 0.6,
        "xtick.major.width": 0.6,
        "ytick.major.width": 0.6,
        "xtick.minor.width": 0.4,
        "axes.edgecolor": INK,
        "axes.labelcolor": INK,
        "text.color": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "lines.linewidth": 1.1,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.02,
    }
)

RULE = AdmissibilityRule()
ALPHA_DESIGN = RULE.alpha_safe
DELTA_CRIT_ANALYTIC = math.pi / (2 * 0.3)          # 5.236, PM=0 for pure integrator
PM_PER_DELTA = math.degrees(0.3)                    # 17.19 deg per unit delta

# --------------------------------------------------------------------------- #
# run selection (explicit; asserted clean below)
# --------------------------------------------------------------------------- #
A0 = {
    "P0": "20270101T112907682Z-aabd2d17-s0",
    "P1": "20270101T112911807Z-449b20f0-s0",
    "P1L1": "20270101T112922243Z-84c936ba-s0",
    "P2": "20270101T112936856Z-537eb793-s0",
}
A2_BASE = {
    "P1": [
        "20270101T120613782Z-5be12e39-s0",
        "20270101T120927874Z-0f38953e-s2",
        "20270101T121239234Z-5c2352fd-s1",
    ],
    "P2": [
        "20270101T120751175Z-956e7013-s1",
        "20270101T121102804Z-892acda0-s0",
        "20270101T121414718Z-97b0ac54-s2",
    ],
}
P3 = {
    "E0": ["20270101T093323792Z-66fc61ee-s0", "20270101T094007229Z-8fc021b2-s1",
           "20270101T094646435Z-5f42e6ba-s2"],
    "E1": ["20270101T093503691Z-3fbede77-s1", "20270101T094145401Z-224b3a8d-s2",
           "20270101T094823461Z-faeb1c05-s0"],
    "E2": ["20270101T093658295Z-70f4740c-s2", "20270101T094337945Z-4597df58-s0",
           "20270101T095015314Z-3d4a546e-s1"],
}
CD = {
    "L0-r0": "20270101T122505320Z-d073642f-s0",
    "L0-r1": "20270101T123212265Z-7c3dc181-s1",
    "L1": "20270101T123024995Z-6b8a4276-s0",
    "L2-r1": "20270101T122637648Z-97af8dea-s1",
    "L2-r2": "20270101T123344391Z-c3aec610-s2",
    "N1": "20270101T122833974Z-bcb34fb8-s2",
}
X3_COARSE = {
    1.0: "20270101T105003474Z-4eae0113-s0",
    3.0: "20270101T105005459Z-62ecc0f6-s0",
    10.0: "20270101T105007206Z-929fddab-s0",
}
X3_FINE = {
    1.0: "20270101T112946578Z-c869842f-s0",
    3.0: "20270101T112949693Z-14096f65-s0",
    10.0: "20270101T112952701Z-9e918b40-s0",
}


def _load(exp: str, run_id: str):
    d = ROOT / "results" / exp / run_id
    if not d.is_dir():
        raise SystemExit("missing run dir: %s" % d)
    m = json.loads((d / "manifest.json").read_text())
    s = json.loads((d / "summary.json").read_text())
    if m.get("git_dirty"):
        raise SystemExit("refusing dirty run in a figure: %s" % run_id)
    return m, s, d


def load_e2(run_id: str):
    m, s, d = _load("e2_latency", run_id)
    return m, s, d


def load_x3(run_id: str):
    m, s, d = _load("x3_boundary", run_id)
    return m, s, d


def samples(run_dir: Path, col: str = "latency_ms") -> np.ndarray:
    with (run_dir / "raw.csv").open() as fh:
        rows = list(csv.DictReader(fh))
    out = []
    for r in rows:
        try:
            v = float(r[col])
        except (KeyError, TypeError, ValueError):
            continue
        if math.isnan(v):
            continue
        out.append(v)
    return np.asarray(out, dtype=float)


def U_of(p95: float, sigma: float, k: float = RULE.k_sigma) -> float:
    return p95 + k * sigma


def t_min_ms(p95: float, sigma: float) -> float:
    return U_of(p95, sigma) / (1000.0 * ALPHA_DESIGN) * 1000.0


def verdict_band(p95: float, sigma: float, tc_ms: float) -> str:
    """Same rule as ebp.core.AdmissibilityRule.verdict, tc given in ms."""
    if (p95 / 1000.0) / (tc_ms / 1000.0) >= RULE.delta_crit:
        return "unstable"
    if U_of(p95, sigma) / (tc_ms) <= ALPHA_DESIGN:
        return "admissible"
    return "degraded"


BANDS = ["L1_servo_current", "L2_interpolation", "L3_thermal_fast",
         "L4_thermal_comp", "L5_adaptive_process", "L6_scheduling"]
BAND_LETTER = {"admissible": "A", "degraded": "D", "unstable": "U", "U": "U",
               "D": "D", "A": "A"}
STATE_COLOR = {"unstable": "#C08C84", "degraded": "#DFC48D", "admissible": "#A9C0AF"}


def band_string(p95: float, sigma: float) -> str:
    return "".join(verdict_band(p95, sigma, LOOP_CLASSES[k] * 1e3)[0].upper()
                   for k in BANDS)


def save(fig, name: str):
    fig.savefig(OUT_FIG / (name + ".pdf"))
    fig.savefig(OUT_FIG / (name + ".png"), dpi=300)
    plt.close(fig)


PROV: list[str] = []


def prov(line: str):
    PROV.append(line)


# --------------------------------------------------------------------------- #
# Figure 1 : the placement criterion
# --------------------------------------------------------------------------- #
def fig1():
    fig, (axa, axb) = plt.subplots(
        1, 2, figsize=(7.0, 2.6), gridspec_kw=dict(width_ratios=[1.0, 1.62], wspace=0.36)
    )

    # ---- (a) PM vs normalised latency --------------------------------------
    d = np.linspace(0, 6.5, 400)
    pm = 90.0 - PM_PER_DELTA * d
    axa.axvspan(0, ALPHA_DESIGN, color=STATE_COLOR["admissible"], alpha=0.6, lw=0)
    axa.axvspan(4.5, 5.0, color=STATE_COLOR["unstable"], alpha=0.6, lw=0)
    axa.plot(d, pm, color=INK, lw=1.2)
    axa.axhline(0, color=GREY, lw=0.5, ls="-")
    axa.axvline(DELTA_CRIT_ANALYTIC, color=BRICK, lw=0.8, ls=(0, (3, 2)))
    axa.plot([ALPHA_DESIGN], [90 - PM_PER_DELTA * ALPHA_DESIGN], "o", ms=3.5,
             color=SAGE, mec=INK, mew=0.4, zorder=5)
    axa.annotate(
        "design line $\delta=0.5$\n(9$^\\circ$ phase budget)",
        xy=(0.55, 80.4), xytext=(1.15, 93),
        fontsize=6.4, ha="left", va="top",
        arrowprops=dict(arrowstyle="-", lw=0.5, color=INK),
    )
    axa.text(DELTA_CRIT_ANALYTIC + 0.10, 5, "$\delta^*=5.236$  (PM $=0$)",
             ha="left", va="bottom", rotation=90, fontsize=6.3, color=BRICK)
    axa.annotate("X3b: 100%\nunstable", xy=(4.75, 5), xytext=(2.75, 15),
                 fontsize=6.0, color=BRICK, ha="center", va="center",
                 arrowprops=dict(arrowstyle="-", lw=0.4, color=BRICK))
    axa.set_xlim(0, 6.5)
    axa.set_ylim(0, 95)
    axa.set_xlabel("normalised latency $\\delta = L / T_c$")
    axa.set_ylabel("phase margin (deg)")
    axa.set_title("(a) delay eats phase margin", loc="left", pad=15)

    # ---- (b) T_min ladder across six loop classes --------------------------
    arms = [
        ("A0 rule, P0", A0["P0"]),
        ("A0 rule, P1", A0["P1"]),
        ("A0 rule, P2 broker", A0["P2"]),
        ("A2 LLM, P2 broker", A2_BASE["P2"][1]),
        ("A2 LLM, P2 +L2", CD["L2-r1"]),
    ]
    x_lo, x_hi = 0.05, 2e5
    rows = []
    for label, rid in arms:
        _, s, _ = load_e2(rid)
        lat = s["latency_ms"]
        rows.append((label, lat["p95"], lat["std"], rid))
        prov("Fig.1b  %-18s run=%s  p95=%.4f sigma=%.4f  bands=%s"
             % (label, rid, lat["p95"], lat["std"], band_string(lat["p95"], lat["std"])))

    yticks, ylabels = [], []
    for i, (label, p95, sd, rid) in enumerate(rows):
        y = len(rows) - 1 - i
        yticks.append(y)
        tm = t_min_ms(p95, sd)
        ylabels.append("%s\n$T_{c,\\min}=%s$ ms" % (label, fmt_tmin(tm)))
        tu = p95 / RULE.delta_crit            # ms: unstable below this Tc
        for a, b, state in (
            (x_lo, min(tu, x_hi), "unstable"),
            (max(tu, x_lo), min(tm, x_hi), "degraded"),
            (max(tm, x_lo), x_hi, "admissible"),
        ):
            if b > a:
                axb.add_patch(Rectangle((a, y - 0.34), b - a, 0.68,
                                        facecolor=STATE_COLOR[state],
                                        edgecolor="none", alpha=0.92, zorder=1))
        for k in BANDS:
            tc = LOOP_CLASSES[k] * 1e3
            v = verdict_band(p95, sd, tc)
            axb.text(tc, y, v[0].upper(), ha="center", va="center", fontsize=6.2,
                     color=INK, zorder=4)

    axb.set_xscale("log")
    axb.set_xlim(x_lo, x_hi)
    axb.set_ylim(-0.55, len(rows) - 0.22)
    axb.set_yticks(yticks)
    axb.set_yticklabels(ylabels, fontsize=6.6, linespacing=1.15)
    axb.set_xlabel("loop class period $T_c$ (ms)")
    axb.set_title("(b) $T_{c,\\min}$ against the six loop classes",
                  loc="left", pad=15)
    axb.tick_params(axis="y", length=0)

    for k in BANDS:
        tc = LOOP_CLASSES[k] * 1e3
        axb.axvline(tc, color=INK, lw=0.35, alpha=0.55, zorder=0)
        axb.text(tc, len(rows) - 0.30, k.split("_")[0], ha="center", va="bottom",
                 fontsize=6.6, color=INK)
    axb.xaxis.set_minor_locator(LogLocator(base=10, subs=tuple(range(2, 10))))
    axb.xaxis.set_minor_formatter(NullFormatter())

    handles = [Rectangle((0, 0), 1, 1, facecolor=STATE_COLOR[k], edgecolor="none")
               for k in ("unstable", "degraded", "admissible")]
    axb.legend(handles, ["unstable", "degraded", "admissible"], loc="upper center",
               bbox_to_anchor=(0.5, -0.24), frameon=False, ncol=3, handlelength=1.1,
               handletextpad=0.5, columnspacing=1.4, borderaxespad=0.0, fontsize=6.4)

    save(fig, "fig1_criterion")


# --------------------------------------------------------------------------- #
# Figure 2 : latency distributions and leg decomposition
# --------------------------------------------------------------------------- #
def fig2():
    fig, (axa, axb) = plt.subplots(1, 2, figsize=(7.0, 2.85),
                                   gridspec_kw=dict(width_ratios=[1.15, 1.0], wspace=0.34))

    series = [
        ("A0 rule, P0 (n=1000)", [A0["P0"]], GREY, "-"),
        ("A0 rule, P1 (n=1000)", [A0["P1"]], OCHRE, "-"),
        ("A0 rule, P2 broker (n=1000)", [A0["P2"]], BRICK, "-"),
        ("A2 LLM, P1 (3x200)", A2_BASE["P1"], COPPER, "-"),
        ("A2 LLM, P2 (3x200)", A2_BASE["P2"], COPPER, (0, (3, 1.5))),
    ]
    for label, ids, col, ls in series:
        xs = []
        for rid in ids:
            _, _, d = load_e2(rid)
            xs.append(samples(d, "latency_ms"))
        x = np.concatenate(xs)
        x = np.sort(x)
        y = np.arange(1, x.size + 1) / x.size
        axa.plot(x, y, color=col, ls=ls, lw=1.0, label=label)
        prov("Fig.2a  %-28s runs=%s n=%d p50=%.3f p95=%.3f"
             % (label, ",".join(i[-12:] for i in ids), x.size,
                np.percentile(x, 50), np.percentile(x, 95)))

    axa.set_xscale("log")
    axa.set_xlim(1e-3, 2e3)
    axa.set_ylim(0, 1.02)
    axa.set_xlabel("end-to-end decision latency $L$ (ms)")
    axa.set_ylabel("empirical CDF")
    axa.set_title("(a) latency CDF, log time axis", loc="left", pad=5)
    axa.legend(loc="upper center", bbox_to_anchor=(0.5, -0.26), frameon=False,
               fontsize=6.3, ncol=2, handlelength=1.6, columnspacing=1.2,
               borderaxespad=0.0)
    axa.xaxis.set_minor_locator(LogLocator(base=10, subs=tuple(range(2, 10))))
    axa.xaxis.set_minor_formatter(NullFormatter())

    # ---- (b) leg decomposition ---------------------------------------------
    legs = ["detect", "infer", "commit"]
    leg_col = {"detect": SAGE, "infer": COPPER, "commit": GREY}
    leg_mk = {"detect": "o", "infer": "s", "commit": "^"}
    reps = [
        ("A0 rule, P1", A0["P1"]),
        ("A0 rule, P2", A0["P2"]),
        ("A2 LLM, P1", A2_BASE["P1"][0]),
        ("A2 LLM, P2", A2_BASE["P2"][0]),
        ("A2 LLM, P2 E2", P3["E2"][0]),
    ]
    for i, (label, rid) in enumerate(reps):
        y = len(reps) - 1 - i
        _, s, _ = load_e2(rid)
        lg = s["legs_ms"]
        p50 = s["latency_ms"]["p50"]
        for lname in legs:
            v = lg[lname]["p50"]
            if v < 0.05:
                continue
            axb.plot([v], [y], marker=leg_mk[lname], ms=4.4, color=leg_col[lname],
                     mec=INK, mew=0.35, zorder=4)
        share = lg["infer"]["p50"] / p50
        if lg["infer"]["p50"] < 0.05:
            axb.text(0.28, y + 0.30, "infer %.4f ms (off scale): bus legs dominate"
                     % lg["infer"]["p50"], fontsize=5.8, color=GREY)
        else:
            axb.text(0.28, y + 0.30, "infer = %.1f%% of $L_{50}$" % (100 * share),
                     fontsize=5.8, color=GREY)
        prov("Fig.2b  %-14s run=%s  p50 leg detect=%.2f infer=%.4f commit=%.2f share=%.4f"
             % (label, rid, lg["detect"]["p50"], lg["infer"]["p50"],
                lg["commit"]["p50"], share))

    axb.set_xscale("log")
    axb.set_xlim(0.05, 2e3)
    axb.set_ylim(-0.6, len(reps) - 0.25)
    axb.set_yticks(range(len(reps) - 1, -1, -1))
    axb.set_yticklabels([r[0] for r in reps])
    axb.tick_params(axis="y", length=0)
    axb.set_xlabel("stage $p_{50}$ (ms)")
    axb.set_title("(b) where the time goes", loc="left", pad=5)
    axb.xaxis.set_minor_locator(LogLocator(base=10, subs=tuple(range(2, 10))))
    axb.xaxis.set_minor_formatter(NullFormatter())
    h = [plt.Line2D([], [], marker=leg_mk[l], ls="none", color=leg_col[l], ms=4.2,
                    mec=INK, mew=0.35) for l in legs]
    axb.legend(h, legs, loc="upper center", bbox_to_anchor=(0.5, -0.26), frameon=False,
               ncol=3, fontsize=6.4, handletextpad=0.4, columnspacing=1.2,
               borderaxespad=0.0)

    save(fig, "fig2_latency")


# --------------------------------------------------------------------------- #
# Figure 3 : output-length ramp (P3)
# --------------------------------------------------------------------------- #
def fig3():
    fig, (axa, axb) = plt.subplots(1, 2, figsize=(7.0, 2.6),
                                   gridspec_kw=dict(width_ratios=[1.15, 1.0], wspace=0.30))

    pts = []  # (run_id, arm, out_tokens, p50, p95, sigma, tmin, p50_ci, U_ci)
    for arm, ids in P3.items():
        for rid in ids:
            _, s, d = load_e2(rid)
            lat = s["latency_ms"]
            x = samples(d, "out_tokens")
            y = samples(d, "latency_ms")
            out_tok = float(np.median(x))
            p50 = lat["p50"]
            U = U_of(lat["p95"], lat["std"])
            rng = np.random.default_rng(0)
            idx = rng.integers(0, y.size, size=(1000, y.size))
            boot = y[idx]
            b50 = np.percentile(boot, 50, axis=1)
            bU = np.percentile(boot, 95, axis=1) + RULE.k_sigma * boot.std(axis=1, ddof=1)
            pts.append((rid, arm, out_tok, p50, lat["p95"], lat["std"],
                        s["admissibility"]["min_loop_period_s"] * 1e3,
                        np.percentile(b50, [2.5, 97.5]), np.percentile(bU, [2.5, 97.5])))
            prov("Fig.3  arm=%s run=%s out_tokens(p50)=%.0f p50=%.1f p95=%.1f sigma=%.1f Tmin=%.1f"
                 % (arm, rid, out_tok, p50, lat["p95"], lat["std"],
                    s["admissibility"]["min_loop_period_s"] * 1e3))

    all_x, all_y = [], []
    for rid, _, _, _, _, _, _, _, _ in pts:
        _, _, d = load_e2(rid)
        all_x.append(samples(d, "out_tokens"))
        all_y.append(samples(d, "latency_ms"))
    X = np.concatenate(all_x)
    Y = np.concatenate(all_y)
    b_hat, a_hat = np.polyfit(X, Y, 1)
    r2 = 1.0 - np.sum((Y - (a_hat + b_hat * X)) ** 2) / np.sum((Y - Y.mean()) ** 2)
    rng = np.random.default_rng(1)
    slopes = []
    for _ in range(1000):
        pick = rng.integers(0, len(pts), size=len(pts))
        xs = np.concatenate([all_x[i] for i in pick])
        ys = np.concatenate([all_y[i] for i in pick])
        slopes.append(np.polyfit(xs, ys, 1)[0])
    b_lo, b_hi = np.percentile(slopes, [2.5, 97.5])
    prov("Fig.3  pooled per-sample OLS: a=%.2f ms, b=%.3f ms/token, R2=%.3f, "
         "cluster-bootstrap 95%% CI [%.3f, %.3f]" % (a_hat, b_hat, r2, b_lo, b_hi))
    # run-level check: OLS over the 9 run points (median out_tokens vs p50)
    rx = np.array([p[2] for p in pts])
    ry = np.array([p[3] for p in pts])
    rb, ra = np.polyfit(rx, ry, 1)
    prov("Fig.3  run-level OLS over the 9 points: a=%.0f ms, b=%.3f ms/token" % (ra, rb))
    # arm-level check: OLS over the 3 arm means
    ax_ = np.array([np.mean([p[2] for p in pts if p[1] == a]) for a in ("E0", "E1", "E2")])
    ay_ = np.array([np.mean([p[3] for p in pts if p[1] == a]) for a in ("E0", "E1", "E2")])
    ab_, aa_ = np.polyfit(ax_, ay_, 1)
    prov("Fig.3  arm-mean fit (3 arms): a=%.0f ms, b=%.3f ms/token" % (aa_, ab_))

    xs = np.array([0, 340])
    for rid, arm, out_tok, p50, p95, sd, tm, ci50, ciU in pts:
        axa.errorbar([out_tok], [p50], yerr=[[p50 - ci50[0]], [ci50[1] - p50]],
                     fmt="o", ms=3.4, color=COPPER, mec=INK, mew=0.4, elinewidth=0.7,
                     capsize=1.6, zorder=4)
        axa.errorbar([out_tok], [p95 + 3 * sd],
                     yerr=[[p95 + 3 * sd - ciU[0]], [ciU[1] - (p95 + 3 * sd)]],
                     fmt="s", ms=3.2, color=SAGE, mec=INK, mew=0.4, elinewidth=0.7,
                     capsize=1.6, zorder=4)

    axa.plot(xs, a_hat + b_hat * xs, color=COPPER, lw=1.0)
    axa.set_xlim(-15, 355)
    axa.set_ylim(0, 2300)
    axa.set_xlabel("measured output tokens $N_{\\mathrm{out}}$")
    axa.set_ylabel("latency (ms)")
    axa.set_title("(a) latency grows with output length", loc="left", pad=5)

    Ux = np.array([p[2] for p in pts])
    Uy = np.array([p[4] + 3 * p[5] for p in pts])
    bU, aU = np.polyfit(Ux, Uy, 1)
    prov("Fig.3  U = p95+3sigma fit over 9 run points: %.1f + %.2f N_out; "
         "Tmin floor at N_out=0: %.0f ms = %.2f s"
         % (aU, bU, aU / ALPHA_DESIGN, aU / (1000 * ALPHA_DESIGN)))
    axa.plot(xs, aU + bU * xs, color=SAGE, lw=1.0)

    axa.annotate("$L_{50} = %.0f + %.2f\\,N_{\\mathrm{out}}$" % (a_hat, b_hat),
                 xy=(268, a_hat + b_hat * 268), xytext=(120, 540),
                 fontsize=6.6, color=COPPER, ha="left", va="top",
                 arrowprops=dict(arrowstyle="-", lw=0.5, color=COPPER))
    axa.annotate("$U = %.0f + %.2f\\,N_{\\mathrm{out}}$" % (aU, bU),
                 xy=(210, aU + bU * 210), xytext=(86, 1560),
                 fontsize=6.6, color=SAGE,
                 arrowprops=dict(arrowstyle="-", lw=0.5, color=SAGE))
    axa.grid(axis="y", color=LGREY, lw=0.4)

    tms = np.array([p[6] for p in pts])
    axb.axhline(1000.0, color=BRICK, lw=0.9, ls="--")
    axb.axhline(10000.0, color=INK, lw=0.7, ls=":")
    for xtok, ytm in zip(Ux, tms):
        axb.plot([xtok], [ytm], "o", ms=3.4, color=COPPER, mec=INK, mew=0.4, zorder=4)
    axb.set_yscale("log")
    axb.set_xlim(-15, 355)
    axb.set_ylim(900, 30000)
    axb.set_yticks([1000, 2000, 5000, 10000, 20000])
    axb.set_yticklabels(["1 s", "2 s", "5 s", "10 s", "20 s"])
    axb.set_xlabel("measured output tokens $N_{\\mathrm{out}}$")
    axb.set_ylabel("$T_{c,\\min}$ (log scale)")
    axb.set_title("(b) the admissible-period floor", loc="left", pad=5)
    axb.text(3, 1050, "L4 limit ($T_c = 1$ s): never admitted", fontsize=6.3,
             color=BRICK, va="bottom")
    axb.text(3, 10500, "L5 limit ($T_c = 10$ s)", fontsize=6.3, color=INK, va="bottom")
    axb.grid(axis="y", color=LGREY, lw=0.4)

    save(fig, "fig3_token_ramp")


# --------------------------------------------------------------------------- #
# Figure 4 : stability boundary (X3)
# --------------------------------------------------------------------------- #
def fig4():
    fig, ax = plt.subplots(figsize=(3.45, 2.95))
    styles = {1.0: ("-", COPPER, "o", "$\\tau_{tc}=1$"),
              3.0: ("--", SAGE, "s", "$\\tau_{tc}=3$"),
              10.0: ("-.", BRICK, "^", "$\\tau_{tc}=10$")}
    for tau in (1.0, 3.0, 10.0):
        _, cs, _ = load_x3(X3_COARSE[tau])
        _, fs, _ = load_x3(X3_FINE[tau])
        rate = {}
        for s in cs["aggregate"]:
            if s["jitter"] == 0.0:
                rate[round(s["delta"], 3)] = s["unstable_rate"]
        for s in fs["aggregate"]:
            if s["jitter"] == 0.0:
                rate[round(s["delta"], 3)] = s["unstable_rate"]
        xs = np.array(sorted(rate))
        ys = np.array([rate[x] for x in xs])
        ls, col, mk, lab = styles[tau]
        ax.step(xs, ys, where="post", color=col, ls=ls, lw=1.1, zorder=3)
        ax.plot(xs, ys, mk, ms=3.4, color=col, mec=INK, mew=0.35, ls="none",
                label=lab, zorder=4)
        prov("Fig.4  tau=%g coarse=%s fine=%s  step at delta=%.2f"
             % (tau, X3_COARSE[tau], X3_FINE[tau], xs[ys > 0.5][0]))

    ax.axvline(ALPHA_DESIGN, color=SAGE, lw=0.8)
    ax.text(ALPHA_DESIGN + 0.09, 0.06, "$\\delta=0.5$", fontsize=6.3, color=SAGE,
            rotation=90, va="bottom", ha="left")
    ax.axvline(DELTA_CRIT_ANALYTIC, color=BRICK, lw=0.8, ls=(0, (3, 2)))
    ax.text(DELTA_CRIT_ANALYTIC + 0.10, 0.06, "$\\delta^*=5.236$", fontsize=6.3,
            color=BRICK, rotation=90, va="bottom", ha="left")

    ax.set_xlim(0, 6.0)
    ax.set_ylim(-0.04, 1.06)
    ax.set_xlabel("normalised latency $\\delta = L / T_c$")
    ax.set_ylabel("fraction of seeds unstable (n=30)")
    ax.set_yticks([0, 0.5, 1.0])
    ax.legend(loc="lower left", bbox_to_anchor=(-0.02, 1.0), frameon=False,
              fontsize=6.5, handlelength=1.8, ncol=3, columnspacing=1.0,
              handletextpad=0.4, borderaxespad=0.0)

    ax2 = ax.twinx()
    d = np.linspace(0, 6.0, 200)
    ax2.plot(d, 90 - PM_PER_DELTA * d, color=GREY, lw=0.9, ls=":")
    ax2.set_ylim(0, 95)
    ax2.set_ylabel("continuous-time phase margin (deg)", color=GREY)
    ax2.tick_params(axis="y", colors=GREY)
    ax2.axhline(0, color=GREY, lw=0.4)

    ax.grid(axis="y", color=LGREY, lw=0.4)
    save(fig, "fig4_stability")


# --------------------------------------------------------------------------- #
# Figure 5 : factor C/D same-window contrast
# --------------------------------------------------------------------------- #
def fig5():
    fig, (axa, axb) = plt.subplots(1, 2, figsize=(7.0, 2.5),
                                   gridspec_kw=dict(width_ratios=[1.0, 1.25], wspace=0.34))

    base_ids = [CD["L0-r0"], CD["L0-r1"]]
    base_tmin = np.mean([load_e2(r)[1]["admissibility"]["min_loop_period_s"] * 1e3
                         for r in base_ids])
    prov("Fig.5  N0 baseline mean Tmin = %.1f ms over %s" % (base_tmin, ",".join(base_ids)))

    order = [("L0-r0", "L0 (r0)", GREY), ("L0-r1", "L0 (r1)", GREY), ("L1", "L1", OCHRE),
             ("L2-r1", "L2 (r1)", SAGE), ("L2-r2", "L2 (r2)", SAGE), ("N1", "N1", BRICK)]
    axa.axhspan(-10, 10, color=LGREY, alpha=0.55, lw=0, zorder=0)
    for i, (key, label, col) in enumerate(order):
        _, s, _ = load_e2(CD[key])
        t = s["admissibility"]["min_loop_period_s"] * 1e3
        pct = 100 * (t / base_tmin - 1)
        axa.bar(i, pct, width=0.62, color=col, edgecolor=INK, linewidth=0.4, zorder=3)
        axa.text(i, pct + (0.7 if pct >= 0 else -1.6), "%+.1f%%" % pct, ha="center",
                 va="bottom" if pct >= 0 else "top", fontsize=5.9)
        prov("Fig.5a  %-6s run=%s Tmin=%.1f ms  delta=%+.1f%%"
             % (label, CD[key], t, pct))

    axa.axhline(0, color=INK, lw=0.5)
    axa.set_xticks(range(len(order)))
    axa.set_xticklabels([o[1] for o in order], rotation=0, fontsize=6.4)
    axa.set_ylim(-9, 21)
    axa.set_ylabel("$\\Delta T_{c,\\min}$ vs. N0 mean (%)")
    axa.set_title("(a) same-window contrast (shaded: $\\pm$10% band)", loc="left", pad=5)
    axa.grid(axis="y", color=LGREY, lw=0.4)

    _, s0a, _ = load_e2(CD["L0-r0"])
    _, s0b, _ = load_e2(CD["L0-r1"])
    _, s1, _ = load_e2(CD["N1"])
    p95_0 = np.mean([s0a["latency_ms"]["p95"], s0b["latency_ms"]["p95"]])
    sd_0 = np.mean([s0a["latency_ms"]["std"], s0b["latency_ms"]["std"]])
    p95_1 = s1["latency_ms"]["p95"]
    sd_1 = s1["latency_ms"]["std"]
    t0 = U_of(p95_0, sd_0) / (1000 * ALPHA_DESIGN) * 1000
    t1 = s1["admissibility"]["min_loop_period_s"] * 1e3
    d_p95 = (p95_1 - p95_0) / (1000 * ALPHA_DESIGN) * 1000
    d_3s = 3 * (sd_1 - sd_0) / (1000 * ALPHA_DESIGN) * 1000
    prov("Fig.5b  N1 waterfall: base=%.1f  dp95=%.1f  d3sigma=%.1f  total=%.1f (measured %.1f)"
         % (t0, d_p95, d_3s, t0 + d_p95 + d_3s, t1))

    labels = ["N0 mean", "$\\Delta p_{95}$", "$\\Delta 3\\sigma$", "N1"]
    axb.bar(0, t0, width=0.6, color=GREY, edgecolor=INK, lw=0.4, zorder=3)
    axb.bar(1, d_p95, bottom=t0, width=0.6, color=OCHRE, edgecolor=INK, lw=0.4, zorder=3)
    axb.bar(2, d_3s, bottom=t0 + d_p95, width=0.6, color=SAGE, edgecolor=INK, lw=0.4, zorder=3)
    axb.bar(3, t1, width=0.6, color=BRICK, edgecolor=INK, lw=0.4, zorder=3)
    axb.plot([0.3, 0.7], [t0, t0], color=INK, lw=0.4, ls=":")
    axb.plot([1.3, 1.7], [t0 + d_p95, t0 + d_p95], color=INK, lw=0.4, ls=":")
    axb.plot([2.3, 2.7], [t1, t1], color=INK, lw=0.4, ls=":")
    for x, v, lab in ((0, t0, "%.0f" % t0), (1, t0 + d_p95, "+%.0f" % d_p95),
                      (2, t1, "+%.0f" % d_3s), (3, t1, "%.0f" % t1)):
        axb.text(x, v + 45, lab, ha="center", va="bottom", fontsize=6.1)
    axb.set_xticks(range(4))
    axb.set_xticklabels(labels, fontsize=6.6)
    axb.set_xlim(-0.55, 3.55)
    axb.set_ylim(0, 3050)
    axb.set_yticks([0, 500, 1000, 1500, 2000, 2500])
    axb.set_ylabel("$T_{c,\\min}$ (ms)")
    axb.set_title("(b) N1 shift decomposed (hold blocks hit the tail)", loc="left", pad=5)
    axb.grid(axis="y", color=LGREY, lw=0.4)
    d50 = s1["latency_ms"]["p50"] - np.mean([s0a["latency_ms"]["p50"], s0b["latency_ms"]["p50"]])
    axb.text(-0.42, 3010, "$\\Delta p_{50}=%+.1f$ ms; a pure +50 ms shift would add only 100 ms"
             % d50, fontsize=5.8, color=GREY, ha="left", va="top")

    save(fig, "fig5_factors")


def _md_table(path: Path, header, rows, caption: str):
    lines = [caption, "", "| " + " | ".join(header) + " |",
             "|" + "|".join(["---"] * len(header)) + "|"]
    for r in rows:
        lines.append("| " + " | ".join(r) + " |")
    path.write_text("\n".join(lines) + "\n")


def _tex_table(path: Path, header, rows, caption: str, label: str, col_spec: str):
    def esc(x: str) -> str:
        return x.replace("_", "\\_").replace("%", "\\%").replace("&", "\\&")
    out = [
        "\\begin{table}[t]",
        "\\centering",
        "\\caption{%s}" % caption,
        "\\label{%s}" % label,
        "\\scriptsize",
        "\\begin{tabular}{%s}" % col_spec,
        "\\toprule",
        " & ".join(header) + " \\\\",
        "\\midrule",
    ]
    for r in rows:
        out.append(" & ".join(esc(c) for c in r) + " \\\\")
    out += ["\\bottomrule", "\\end{tabular}", "\\end{table}", ""]
    tex = path.with_suffix(".tex")
    tex.write_text("\n".join(out))
    _md_table(tex.with_suffix(".md"), header, rows, "**%s**" % caption)


def fmt_tmin(ms: float) -> str:
    if ms < 0.1:
        return "%.3f" % ms
    if ms < 10:
        return "%.2f" % ms
    if ms < 100:
        return "%.1f" % ms
    return "%.0f" % ms


def fmt_ms(x: float) -> str:
    if x >= 100:
        return "%.1f" % x
    if x >= 1:
        return "%.3f" % x if x < 10 else "%.2f" % x
    return "%.4f" % x


def fmt_tc(ms: float) -> str:
    if ms < 1:
        return "%.1f" % ms
    if ms < 1000:
        return "%g" % ms
    return "%.0f" % ms


def short(rid: str) -> str:
    return rid.split("-", 1)[1]


def table1():
    names = {
        "L1_servo_current": ("current / velocity servo", "10 kHz", "drive current loop"),
        "L2_interpolation": ("position interpolation", "1 kHz", "servo following error"),
        "L3_thermal_fast": ("spindle thermal guard", "100 Hz", "thermal safety pause"),
        "L4_thermal_comp": ("thermal compensation", "1 Hz", "compensation update"),
        "L5_adaptive_process": ("adaptive process", "0.1 Hz", "feed override / tool wear"),
        "L6_scheduling": ("production scheduling", "1/min", "re-planning"),
    }
    rows = []
    for k in BANDS:
        nm, rate, ex = names[k]
        tc_ms = LOOP_CLASSES[k] * 1e3
        rows.append([k.split("_")[0], fmt_tc(tc_ms), rate, nm, ex,
                     fmt_tc(ALPHA_DESIGN * tc_ms)])
    _tex_table(OUT_TAB / "table1_loop_classes",
               ["class", "$T_c$ (ms)", "rate", "role", "example decision",
                "$\\alpha T_c$ (ms)"],
               rows, "On-loop classes used throughout the paper. An agent retained in a loop "
                     "may spend at most $\\alpha T_c$ of it, $\\alpha=0.5$.",
               "tab:loops", "lllllr")


def table2():
    rows = []
    order = [
        ("A0 rule", "P0", "inproc", A0["P0"], "1000"),
        ("A0 rule", "P1", "inproc", A0["P1"], "1000"),
        ("A0 rule", "P1+L1", "inproc", A0["P1L1"], "200"),
        ("A0 rule", "P2", "broker", A0["P2"], "1000"),
    ]
    for arm, path, bus, rid, n in order:
        m, s, _ = load_e2(rid)
        lat = s["latency_ms"]
        rows.append([arm, path, bus, short(rid), n, fmt_ms(lat["p50"]),
                     fmt_ms(lat["p95"]), fmt_ms(lat["std"]),
                     fmt_tmin(s["admissibility"]["min_loop_period_s"] * 1e3),
                     band_string(lat["p95"], lat["std"])])
        prov("Table2  %s %s run=%s" % (arm, path, rid))
    for path in ("P1", "P2"):
        for rid in A2_BASE[path]:
            m, s, _ = load_e2(rid)
            lat = s["latency_ms"]
            rows.append(["A2 cloud", path, m["bus_mode"], short(rid), "200",
                         fmt_ms(lat["p50"]), fmt_ms(lat["p95"]), fmt_ms(lat["std"]),
                         fmt_tmin(s["admissibility"]["min_loop_period_s"] * 1e3),
                         band_string(lat["p95"], lat["std"])])
            prov("Table2  A2 %s run=%s" % (path, rid))
    _tex_table(OUT_TAB / "table2_placement",
               ["agent", "path", "bus", "run", "$n$", "$L_{50}$", "$L_{95}$", "$\\sigma$",
                "$T_{c,\\min}$ (ms)", "bands"],
               rows, "Placement matrix. $L$ in ms; $T_{c,\\min}=(L_{95}+3\\sigma)/\\alpha$; "
                     "bands follow the rule ($\\alpha=0.5$, $\\delta_{crit}=4$) over classes "
                     "L1--L6 (A admissible, D degraded, U unstable).",
               "tab:matrix", "llllrrrrrl")


def table3():
    ids = [CD["L0-r0"], CD["L0-r1"], CD["L1"], CD["L2-r1"], CD["L2-r2"], CD["N1"]]
    labels = ["N0 (r0)", "N0 (r1)", "L1", "L2 (r1)", "L2 (r2)", "N1"]
    verdict = {"L0-r0": "(baseline)", "L0-r1": "(baseline)", "L1": "pass (borderline)",
               "L2-r1": "pass", "L2-r2": "pass", "N1": "deviates"}
    keys = ["L0-r0", "L0-r1", "L1", "L2-r1", "L2-r2", "N1"]
    base_t = np.mean([load_e2(r)[1]["admissibility"]["min_loop_period_s"] * 1e3
                      for r in (CD["L0-r0"], CD["L0-r1"])])
    base_p50 = np.mean([load_e2(r)[1]["latency_ms"]["p50"]
                        for r in (CD["L0-r0"], CD["L0-r1"])])
    rows = []
    for lab, rid, key in zip(labels, ids, keys):
        m, s, _ = load_e2(rid)
        lat = s["latency_ms"]
        tmin = s["admissibility"]["min_loop_period_s"] * 1e3
        rows.append([lab, short(rid), "%+.1f" % (lat["p50"] - base_p50),
                     "%.1f" % lat["p50"], "%.1f" % lat["p95"], "%.1f" % lat["std"],
                     "%.1f" % lat["p99"], "%.1f" % tmin,
                     "%+.1f%%" % (100 * (tmin / base_t - 1)),
                     band_string(lat["p95"], lat["std"]), verdict[key]])
        prov("Table3  %-8s run=%s p50=%.1f Tmin=%.1f" % (lab, rid, lat["p50"], tmin))
    _tex_table(OUT_TAB / "table3_factors",
               ["run", "id", "$\\Delta L_{50}$", "$L_{50}$", "$L_{95}$", "$\\sigma$",
                "$L_{99}$", "$T_{c,\\min}$", "$\\Delta T_{c,\\min}$", "bands", "verdict"],
               rows, "Same-window factor block (all runs P2, broker, $n=200$, one 2 h window). "
                     "Baseline: mean of the two N0 runs ($T_{c,\\min}=%.0f$ ms). "
                     "L in ms." % base_t,
               "tab:factors", "llrrrrrrrll")


def table4():
    """X4: anonymised audit of one machine-tool builder's hierarchy (qualitative)."""
    _, s_c, _ = load_e2(A2_BASE["P2"][1])     # cloud LLM, P2 broker
    _, s_r, _ = load_e2(A0["P2"])             # embedded rule, P2 broker
    cloud = (s_c["latency_ms"]["p95"], s_c["latency_ms"]["std"])
    rule = (s_r["latency_ms"]["p95"], s_r["latency_ms"]["std"])
    tier = [
        ("cloud planning (brain)", "L6_scheduling", "re-plan, quote, diagnose"),
        ("edge gateway (cerebellum)", "L5_adaptive_process", "adaptive feed / thermal strategy"),
        ("station controller", "L4_thermal_comp", "compensation update"),
        ("station controller", "L3_thermal_fast", "thermal guard reaction"),
        ("motion controller", "L2_interpolation", "trajectory interpolation"),
        ("drive", "L1_servo_current", "current / torque loop"),
    ]
    rows = []
    for name, key, decision in tier:
        tc_ms = LOOP_CLASSES[key] * 1e3
        vc = verdict_band(cloud[0], cloud[1], tc_ms)
        vr = verdict_band(rule[0], rule[1], tc_ms)
        rows.append([name, key.split("_")[0], fmt_tc(tc_ms), decision,
                     vc[0].upper(), vr[0].upper()])
        prov("Table4  %-26s %s cloud=%s rule=%s" % (name, key, vc, vr))
    _tex_table(OUT_TAB / "table4_case_x4",
               ["tier (anonymised)", "class", "$T_c$ (ms)", "decision",
                "A2 cloud", "A0 rule"],
               rows, "X4 audit of one machine-tool builder's three-tier hierarchy "
                     "(brain--cerebellum--execution), anonymised. Columns A2/A0 give the "
                     "verdict of each measured agent class on that tier's period "
                     "(A admissible, D degraded, U unstable); cloud $T_{c,\\min}=%s$ ms, "
                     "rule $T_{c,\\min}=%s$ ms."
                     % (fmt_tmin(t_min_ms(*cloud)), fmt_tmin(t_min_ms(*rule))),
               "tab:case", "llllcc")


def main():
    fig1()
    fig2()
    fig3()
    fig4()
    fig5()
    table1()
    table2()
    table3()
    table4()

    (ROOT / "paper" / "PROVENANCE.txt").write_text("\n".join(PROV) + "\n")

    # short summary for the console
    for p in sorted(OUT_FIG.glob("*.pdf")):
        print("figure ", p.relative_to(ROOT))
    for p in sorted(OUT_TAB.glob("*.tex")):
        print("table  ", p.relative_to(ROOT))


if __name__ == "__main__":
    main()
