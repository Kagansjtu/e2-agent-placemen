import numpy as np
import pytest

from ebp import plant


def test_pi_design_hits_unit_loop_gain_at_crossover():
    d = plant.LoopDesign(tau_tc=3.0, wc_tc=0.3)
    kp, ki = d.pi_gains()
    w = d.wc_tc
    c = kp + ki / (1j * w)
    g = 1.0 / (1.0 + 1j * w * d.tau_tc)
    assert abs(c * g) == pytest.approx(1.0, abs=1e-9)


def test_phase_margin_decreases_with_delay():
    d = plant.LoopDesign()
    assert d.phase_margin_deg(0.0) == pytest.approx(90.0, abs=1e-6)
    pms = [d.phase_margin_deg(x) for x in (0.0, 0.5, 1.0, 2.0)]
    assert pms == sorted(pms, reverse=True)
    # first-order sensitivity: 17.2 deg per unit delta at wc_tc = 0.3
    assert pms[0] - pms[2] == pytest.approx(np.degrees(0.3), abs=0.05)


def test_delta_crit_is_finite_and_bracketed():
    d = plant.LoopDesign()
    dc = plant.delta_crit(d)
    assert 4.0 < dc < 7.0
    assert d.phase_margin_deg(dc) == pytest.approx(0.0, abs=0.1)


def test_nominal_loop_is_stable_and_delay_degrades_it():
    r0 = plant.simulate_loop(delta=0.0, jit=0.0, seed=0)
    assert not r0["unstable"]
    assert r0["overshoot_pct"] < 25.0

    r2 = plant.simulate_loop(delta=2.0, jit=0.0, seed=0)
    assert not r2["unstable"]
    assert r2["overshoot_pct"] > r0["overshoot_pct"]

    r5 = plant.simulate_loop(delta=5.5, jit=0.0, seed=0)
    assert r5["unstable"]


def test_jitter_increases_dispersion_not_bias():
    base = [plant.simulate_loop(delta=1.0, jit=0.0, seed=s) for s in range(6)]
    jit = [plant.simulate_loop(delta=1.0, jit=0.3, seed=s) for s in range(6)]
    os_base = np.array([r["overshoot_pct"] for r in base])
    os_jit = np.array([r["overshoot_pct"] for r in jit])
    assert os_jit.std() > os_base.std()
    assert abs(os_jit.mean() - os_base.mean()) < 2.0


def test_aggregate_reports_mean_and_std():
    rows = plant.sweep(deltas=[0.0, 1.0], jitters=[0.0], seeds=[0, 1, 2])
    agg = plant.aggregate(rows)
    assert len(agg) == 2
    r = agg[0]
    assert r["n"] == 3
    assert r["unstable_rate"] == 0.0
    assert r["overshoot_pct_std"] >= 0.0


def test_fopdt_tracks_step_after_dead_time():
    p = plant.Fopdt(k=15.0, tau_s=600.0, theta_s=30.0)
    t = np.arange(0, 3000, 10.0)
    y = p.step_response(t, 1.0)
    assert y[0] == pytest.approx(0.0)
    assert np.all(y[t <= 20.0] == 0.0)                          # before dead time
    assert y[np.searchsorted(t, 40.0)] > 0.0                    # response has started
    assert y[-1] > 14.0                                          # approaches K after ~5 tau
    assert np.all(np.diff(y) >= -1e-12)
