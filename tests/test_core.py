import json

import pytest

from ebp import core


def test_config_hash_is_stable_and_sensitive():
    a = {"x": 1, "y": [1, 2]}
    b = {"y": [1, 2], "x": 1}
    assert core.config_hash(a) == core.config_hash(b)
    assert core.config_hash(a) != core.config_hash({"x": 2, "y": [1, 2]})


def test_summarize_latency_known_values():
    vals = [1.0, 2.0, 3.0, 4.0, 100.0]
    s = core.summarize_latency(vals, seed=0)
    assert s["n"] == 5
    assert s["p50"] == pytest.approx(3.0)
    assert s["max"] == pytest.approx(100.0)
    assert s["std"] > 0
    assert "p95_ci95" not in s  # n < 30: no bootstrap CI claimed


def test_summarize_latency_bootstrap_ci_brackets_point_estimate():
    vals = list(range(1, 501))
    s = core.summarize_latency([float(v) for v in vals], seed=3)
    lo, hi = s["p95_ci95"]
    assert lo <= s["p95"] <= hi
    assert s["jitter_ratio"] == pytest.approx(s["std"] / s["p50"])


def test_summarize_latency_empty():
    assert core.summarize_latency([]) == {"n": 0}


def test_admissibility_rule_bands():
    rule = core.AdmissibilityRule()
    # 100 ms p95 + 20 ms sigma, alpha = 0.5, k = 3 -> needs T_c >= (100 + 60)/0.5 ms
    assert rule.min_loop_period_s(100.0, 20.0) == pytest.approx(0.32)
    assert rule.verdict(100.0, 20.0, 1.0) == "admissible"
    assert rule.verdict(100.0, 20.0, 0.2) == "degraded"      # delta_p95 = 0.5
    assert rule.verdict(100.0, 20.0, 0.02) == "unstable"     # delta_p95 = 5.0


def test_delta_crit_matches_protocol():
    # protocol.md §4: delta_95 >= 4 is the unstable boundary (empirical 50% point)
    r = core.AdmissibilityRule()
    assert r.delta_crit == pytest.approx(4.0)
    assert r.verdict(100.0, 20.0, 0.1) == "degraded"   # delta_p95 = 1.0 < 4
    assert r.verdict(100.0, 20.0, 0.02) == "unstable"  # delta_p95 = 5.0 >= 4


def test_design_alpha_matches_phase_budget():
    assert core.design_alpha(11.5, 0.3) == pytest.approx(0.669, abs=0.01)
    assert core.design_alpha(9.0, 0.3) == pytest.approx(0.524, abs=0.01)


def test_loop_classes_cover_five_orders_of_magnitude():
    tcs = sorted(core.LOOP_CLASSES.values())
    assert tcs[0] == 1e-4 and tcs[-1] == 60.0
    assert tcs == sorted(set(tcs))


def test_write_run_is_immutable(tmp_path):
    manifest = core.build_manifest({"a": 1}, 0)
    rows = [{"i": 0, "latency_ms": 1.0}, {"i": 1, "extra": "x"}]
    run_dir = core.write_run(tmp_path, manifest, rows, {"n_ok": 2})
    assert (run_dir / "manifest.json").exists()
    assert (run_dir / "summary.json").exists()
    raw = (run_dir / "raw.csv").read_text().strip().splitlines()
    assert raw[0].startswith("i,latency_ms,extra")
    with pytest.raises(FileExistsError):
        core.write_run(tmp_path, manifest, rows, {"n_ok": 2})


def test_manifest_has_required_fields(tmp_path):
    m = core.build_manifest({"k": "v"}, 7, notes="unit")
    for key in ("schema_version", "run_id", "created_utc", "seed", "config_hash",
                "host", "packages", "git_sha", "git_dirty"):
        assert key in m
    assert m["seed"] == 7
    assert "cpu_count" in m["host"]
    json.dumps(m)  # must be serialisable
