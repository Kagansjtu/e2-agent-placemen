import json
from pathlib import Path

import pytest

from ebp.agents import RuleAgent
from ebp.harness import BenchSpec, run_bench

TMP = None


async def test_p0_in_controller(tmp_path: Path):
    spec = BenchSpec(path="P0", n=30, seed=1, out_root=tmp_path, notes="unit P0")
    out = await run_bench(RuleAgent(), spec)
    run_dir = Path(out["run_dir"])
    assert (run_dir / "manifest.json").exists()
    rows = (run_dir / "raw.csv").read_text().strip().splitlines()
    assert len(rows) == 31  # header + 30
    s = out["summary"]
    assert s["n_ok"] == 30 and s["n_failed"] == 0
    lat = s["latency_ms"]
    # a local function call: the median is tight, the tail is left loose on
    # purpose (n=30; one OS scheduling / GC spike would otherwise flake p95)
    assert lat["p50"] < 5.0, f"p50={lat['p50']}"
    assert lat["p95"] < 200.0, f"p95={lat['p95']}"
    assert s["legs_ms"]["infer"]["p95"] > 0.0
    verdicts = s["admissibility"]["placement"]
    assert verdicts["L1_servo_current"] in ("degraded", "unstable")   # 0.1 ms loop
    assert verdicts["L6_scheduling"] == "admissible"                  # 60 s loop
    m = json.loads((run_dir / "manifest.json").read_text())
    assert m["agent"] == "A0-rule"
    assert m["config_hash"]
    # effective agent config is recorded (config_hash only covers BenchSpec)
    assert m["agent_config"]["kind"] == "rule"
    assert m["agent_config"]["gain_per_um"] == 0.02
    assert m["agent_config_hash"]


async def test_p1_opcua_roundtrip(tmp_path: Path):
    spec = BenchSpec(path="P1", n=10, seed=2, endpoint="opc.tcp://127.0.0.1:4842/ebp/",
                     out_root=tmp_path, notes="unit P1")
    out = await run_bench(RuleAgent(), spec)
    s = out["summary"]
    assert s["n_ok"] == 10
    assert s["legs_ms"]["detect"]["p50"] < 20.0
    assert s["latency_ms"]["p95"] < 100.0
    # the leg decomposition must reconstruct the total
    assert abs(s["legs_ms"]["detect"]["p50"] + s["legs_ms"]["infer"]["p50"]
               + s["legs_ms"]["commit"]["p50"] - s["latency_ms"]["p50"]) < 5.0


async def test_p2_via_inproc_bus_is_flagged(tmp_path: Path):
    spec = BenchSpec(path="P2", n=8, seed=3, endpoint="opc.tcp://127.0.0.1:4843/ebp/",
                     bus_mode="inproc", out_root=tmp_path, notes="unit P2")
    out = await run_bench(RuleAgent(), spec)
    s = out["summary"]
    assert s["n_ok"] == 8
    assert s["bus_mode"] == "inproc"     # never reportable as an MQTT result
    assert s["latency_ms"]["p95"] > s["legs_ms"]["infer"]["p95"]
    m = json.loads((Path(out["run_dir"]) / "manifest.json").read_text())
    assert m["bus_mode"] == "inproc"


async def test_runs_are_not_overwritable(tmp_path: Path):
    spec = BenchSpec(path="P0", n=3, seed=4, out_root=tmp_path)
    a = await run_bench(RuleAgent(), spec)
    b = await run_bench(RuleAgent(), spec)
    assert a["run_dir"] != b["run_dir"]


def test_loop_classes_acceptance_table_is_complete():
    from ebp import core

    for tc in core.LOOP_CLASSES.values():
        assert tc > 0
    # a 1 s p95 agent cannot legally close any sub-100 ms loop
    rule = core.AdmissibilityRule()
    assert not rule.admissible(1000.0, 100.0, 0.1)
    assert rule.verdict(1000.0, 100.0, 60.0) == "admissible"


async def test_manifest_records_factors_c_and_d(tmp_path: Path):
    spec = BenchSpec(path="P0", n=3, seed=5, out_root=tmp_path)
    out = await run_bench(RuleAgent(), spec)
    m = json.loads((Path(out["run_dir"]) / "manifest.json").read_text())
    assert m["load"] == "L0" and m["fault"] == "N0"
    assert m["fault_injection"] == "none"
    assert m["config"]["load"] == "L0"
    assert out["summary"]["load"]["level"] == "L0"
    assert out["summary"]["fault"] == {"level": "N0", "injection": "none"}


async def test_load_requires_an_opcua_server(tmp_path: Path):
    spec = BenchSpec(path="P0", n=2, seed=6, out_root=tmp_path, load="L1")
    with pytest.raises(ValueError):
        await run_bench(RuleAgent(), spec)
