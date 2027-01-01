"""Measurement harness: the three publication paths P0 / P1 / P2.

P0  in-controller : the agent is a function call inside the control task.
                     Latency = inference only; no transport leg exists.
P1  edge, OPC UA  : controller writes `trigger`; a separate OPC UA session
                     detects it, decides, writes `action` back.
P2  full stack    : controller -> OPC UA -> bridge -> MQTT -> agent -> MQTT ->
                     bridge -> OPC UA.  Two transports serialised.

All four boundaries are stamped with the host monotonic clock, so the legs sum
to the measured latency by construction:

    latency = detect + infer + commit

Each run writes results/<experiment>/<run_id>/{manifest.json, raw.csv,
summary.json} and never overwrites an existing run directory.
"""
from __future__ import annotations

import asyncio
import json
import math
import subprocess
import sys
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable

from . import core
from .agents import Agent, AgentResult
from .bus import InProcBus, MqttBus
from .opcua_server import DEFAULT_ENDPOINT, BenchClient, BenchServer

REPO_ROOT = Path(__file__).resolve().parents[2]
LOADGEN = REPO_ROOT / "scripts" / "run_bg_load.py"


# --------------------------------------------------------------------------- #
# observation source
# --------------------------------------------------------------------------- #


def default_obs(i: int) -> dict[str, float]:
    """Deterministic pseudo-observation (a slow thermal drift plus noise)."""
    err = 6.0 + 2.0 * math.sin(i / 7.0) + 0.3 * math.sin(i / 1.7)
    return {"err_um": round(err, 4), "y_um": round(8.0 - err, 4), "sp_um": 8.0, "rpm": 9000.0}


def _expected_action(res: AgentResult) -> float:
    return float(res.action.get("feed_override", 0.0))


# --------------------------------------------------------------------------- #
# paths
# --------------------------------------------------------------------------- #


async def _p0(agent: Agent, n: int, seed: int, timeout_s: float, ticks: Any) -> list[core.LatencySample]:
    samples: list[core.LatencySample] = []
    for i in range(n):
        obs = default_obs(i)
        t0 = core.now_ns()
        try:
            res = await asyncio.wait_for(agent.decide(obs), timeout_s)
            t2 = core.now_ns()
            samples.append(
                core.LatencySample(i, "P0", agent.name, seed, t0, t0, t2, t2,
                                   res.out_tokens, res.prompt_tokens, res.ok, False, res.note)
            )
        except asyncio.TimeoutError:
            t2 = core.now_ns()
            samples.append(
                core.LatencySample(i, "P0", agent.name, seed, t0, t0, t2, t2,
                                   0, 0, False, True, "timeout")
            )
        if ticks is not None:
            await ticks(i)
        await asyncio.sleep(0)
    return samples


async def _poll_until(pred: Callable[[], Awaitable[bool]], timeout_s: float, tick_s: float) -> bool:
    async def _loop() -> bool:
        while True:
            if await pred():
                return True
            await asyncio.sleep(tick_s)

    try:
        return await asyncio.wait_for(_loop(), timeout_s)
    except asyncio.TimeoutError:
        return False


async def _p1(
    agent: Agent, client: BenchClient, n: int, seed: int, timeout_s: float, tick_s: float
) -> list[core.LatencySample]:
    samples: list[core.LatencySample] = []
    for i in range(n):
        obs = default_obs(i)
        idx = float(i + 1)
        t_trigger = core.now_ns()
        await client.write("trigger", idx)

        async def seen(_idx: float = idx) -> bool:
            return await client.read("trigger") == _idx

        if not await _poll_until(seen, timeout_s, tick_s):
            samples.append(core.LatencySample(i, "P1", agent.name, seed, t_trigger, t_trigger,
                                              t_trigger, core.now_ns(), 0, 0, False, True, "detect_timeout"))
            continue
        t_detect = core.now_ns()
        try:
            res = await asyncio.wait_for(agent.decide(obs), timeout_s)
            t_decide = core.now_ns()
            await client.write("action", _expected_action(res))
            t_commit = core.now_ns()
            samples.append(
                core.LatencySample(i, "P1", agent.name, seed, t_trigger, t_detect, t_decide, t_commit,
                                   res.out_tokens, res.prompt_tokens, res.ok, False, res.note)
            )
        except asyncio.TimeoutError:
            t_decide = core.now_ns()
            samples.append(
                core.LatencySample(i, "P1", agent.name, seed, t_trigger, t_detect, t_decide, t_decide,
                                   0, 0, False, True, "decide_timeout")
            )
    return samples


@dataclass
class _Bridge:
    """Two one-way bridges between OPC UA and the bus."""

    client: BenchClient
    bus: Any
    tick_s: float
    stop: asyncio.Event = field(default_factory=asyncio.Event)
    tasks: list[asyncio.Task] = field(default_factory=list)

    def start(self) -> None:
        self.tasks = [
            asyncio.create_task(self._trigger_to_bus()),
            asyncio.create_task(self._bus_to_action()),
        ]

    async def _trigger_to_bus(self) -> None:
        last: float | None = None
        while not self.stop.is_set():
            try:
                v = await self.client.read("trigger")
            except Exception:
                await asyncio.sleep(self.tick_s)
                continue
            if v != last:
                last = v
                await self.bus.publish("bench/trigger", json.dumps({"v": v}))
            await asyncio.sleep(self.tick_s)

    async def _bus_to_action(self) -> None:
        inbox = await self.bus.subscribe("bench/action")
        while not self.stop.is_set():
            try:
                payload = await asyncio.wait_for(inbox.get(), self.tick_s * 4)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                return
            d = json.loads(payload)
            await self.client.write("action", float(d["u"]))

    async def stop_now(self) -> None:
        self.stop.set()
        for t in self.tasks:
            t.cancel()
        for t in self.tasks:
            try:
                await t
            except (asyncio.CancelledError, Exception):
                pass


async def _p2(
    agent: Agent,
    srv: BenchServer,
    bridge: _Bridge,
    bus: Any,
    n: int,
    seed: int,
    timeout_s: float,
    tick_s: float,
) -> list[core.LatencySample]:
    samples: list[core.LatencySample] = []
    inbox: asyncio.Queue = await bus.subscribe("bench/trigger")
    bridge.start()
    for i in range(n):
        obs = default_obs(i)
        idx = float(i + 1)
        t_trigger = core.now_ns()
        await srv.write("trigger", idx)

        # wait for the bus copy of this trigger
        t_detect = None
        deadline = asyncio.get_running_loop().time() + timeout_s
        while asyncio.get_running_loop().time() < deadline:
            try:
                payload = await asyncio.wait_for(inbox.get(), 0.05)
            except asyncio.TimeoutError:
                continue
            if float(json.loads(payload)["v"]) == idx:
                t_detect = core.now_ns()
                break
        if t_detect is None:
            samples.append(core.LatencySample(i, "P2", agent.name, seed, t_trigger, t_trigger,
                                              t_trigger, core.now_ns(), 0, 0, False, True, "detect_timeout"))
            continue

        try:
            res = await asyncio.wait_for(agent.decide(obs), timeout_s)
        except asyncio.TimeoutError:
            t_decide = core.now_ns()
            samples.append(
                core.LatencySample(i, "P2", agent.name, seed, t_trigger, t_detect, t_decide, t_decide,
                                   0, 0, False, True, "decide_timeout")
            )
            continue
        t_decide = core.now_ns()
        u = _expected_action(res)
        await bus.publish("bench/action", json.dumps({"u": u, "i": i}))

        async def committed(_u: float = u) -> bool:
            return abs(await srv.read("action") - _u) < 1e-9

        if not await _poll_until(committed, timeout_s, tick_s):
            samples.append(core.LatencySample(i, "P2", agent.name, seed, t_trigger, t_detect, t_decide,
                                              core.now_ns(), res.out_tokens, res.prompt_tokens,
                                              False, True, "commit_timeout"))
            continue
        t_commit = core.now_ns()
        samples.append(
            core.LatencySample(i, "P2", agent.name, seed, t_trigger, t_detect, t_decide, t_commit,
                               res.out_tokens, res.prompt_tokens, res.ok, False, res.note)
        )
    await bridge.stop_now()
    return samples


# --------------------------------------------------------------------------- #
# driver
# --------------------------------------------------------------------------- #


@dataclass
class BenchSpec:
    path: str = "P0"
    n: int = 200
    seed: int = 0
    trigger_hz: float = 1.0
    timeout_s: float = 15.0
    tick_s: float = 0.0005
    endpoint: str = DEFAULT_ENDPOINT
    bus_mode: str = "inproc"
    mqtt_host: str = "127.0.0.1"
    mqtt_port: int = 1883
    experiment: str = "e2_latency"
    out_root: str | Path = "results"
    # factor C: L0 none | L1 telemetry 100 Hz | L2 L1 + OPC UA subscription 1 kHz x 8
    load: str = "L0"
    # factor D: N0 none | N1 50 ms RTT + 1% loss
    fault: str = "N0"
    fault_injection: str = "none"   # none | userspace-tcp-relay | pf-dummynet
    notes: str = ""

    def as_config(self) -> dict[str, Any]:
        d = dict(self.__dict__)
        d.pop("out_root")
        return d


class _BgLoad:
    """A separate process that loads the bench host (factor C, L1/L2)."""

    def __init__(self, level: str, endpoint: str) -> None:
        self.level = level
        self.endpoint = endpoint
        self.lines: deque[str] = deque(maxlen=200)
        self._proc: subprocess.Popen | None = None
        self._reader: threading.Thread | None = None

    def start(self) -> None:
        self._proc = subprocess.Popen(
            [sys.executable, str(LOADGEN), "--mode", self.level, "--endpoint", self.endpoint],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1,
        )

        def _read() -> None:
            assert self._proc is not None and self._proc.stdout is not None
            for line in self._proc.stdout:
                self.lines.append(line.strip())

        self._reader = threading.Thread(target=_read, daemon=True)
        self._reader.start()
    async def wait_ready(self, timeout_s: float = 12.0) -> None:
        """Wait (without blocking the loop!) until the loader emits its t=0 line.

        A cell must never be recorded as "loaded" while the loader was still
        starting; and the wait must not block the bench server's event loop,
        which is the thing the loader has to connect to.
        """
        t0 = time.monotonic()
        while not self.lines and time.monotonic() - t0 < timeout_s:
            await asyncio.sleep(0.05)
        if not self.lines:
            self.stop()
            raise RuntimeError(
                f"background load {self.level} did not connect within {timeout_s:.0f}s; "
                "cell not recorded"
            )

    def stop(self) -> dict[str, Any]:
        if self._proc is None:
            return {}
        try:
            self._proc.terminate()
            self._proc.wait(timeout=8)
        except Exception:
            try:
                self._proc.kill()
            except Exception:
                pass
        if self._reader is not None:
            self._reader.join(timeout=2)
        last: dict[str, Any] = {}
        for line in reversed(self.lines):
            if line.startswith("{"):
                try:
                    last = json.loads(line)
                    break
                except json.JSONDecodeError:
                    continue
        return last


async def run_bench(
    agent: Agent, spec: BenchSpec, extra_summary: Callable[[], dict[str, Any]] | None = None
) -> dict[str, Any]:
    cfg = spec.as_config()
    extra: dict[str, Any] = {
        "agent": agent.name,
        "bus_mode": spec.bus_mode,
        "load": spec.load,
        "fault": spec.fault,
        "fault_injection": spec.fault_injection,
    }
    describe = getattr(agent, "describe", None)
    if callable(describe):
        # Record the *effective* agent configuration (CLI overrides included).
        # config_hash only covers BenchSpec, so without this a --max-tokens or
        # --pad-k override would be invisible in the manifest.
        acfg = describe()
        extra["agent_config"] = acfg
        extra["agent_config_hash"] = core.config_hash(acfg)
    manifest = core.build_manifest(cfg, spec.seed, notes=spec.notes, extra=extra)
    run_dir = Path(spec.out_root) / spec.experiment

    # start the OPC UA server first: the background loader has to connect to it
    srv: BenchServer | None = None
    cli: BenchClient | None = None
    bus: Any = None
    bridge: _Bridge | None = None
    if spec.path in ("P1", "P2"):
        srv = BenchServer(spec.endpoint)
        await srv.start()
        cli = BenchClient(spec.endpoint)
        await cli.connect()
        if spec.path == "P2":
            bus = InProcBus() if spec.bus_mode == "inproc" else MqttBus(spec.mqtt_host, spec.mqtt_port)
            if isinstance(bus, MqttBus):
                await bus.connect()
            bridge = _Bridge(cli, bus, spec.tick_s)

    bg: _BgLoad | None = None
    if spec.load != "L0":
        if spec.path == "P0":
            raise ValueError("background load L1/L2 needs an OPC UA server (path P1/P2)")
        bg = _BgLoad(spec.load, spec.endpoint)
        bg.start()
        await bg.wait_ready()   # raises if the loader never connects

    observed: dict[str, Any] = {}
    try:
        if spec.path == "P0":
            samples = await _p0(agent, spec.n, spec.seed, spec.timeout_s, None)
        elif spec.path == "P1":
            assert cli is not None
            samples = await _p1(agent, cli, spec.n, spec.seed, spec.timeout_s, spec.tick_s)
        elif spec.path == "P2":
            assert srv is not None and bridge is not None and bus is not None
            samples = await _p2(agent, srv, bridge, bus, spec.n, spec.seed, spec.timeout_s, spec.tick_s)
        else:
            raise ValueError(f"unknown path: {spec.path}")
    finally:
        if bg is not None:
            observed = bg.stop()
        if bus is not None:
            await bus.aclose()
        if cli is not None:
            await cli.disconnect()
        if srv is not None:
            await srv.stop()

    summary = summarize(samples, spec, agent.name)
    summary["load"] = {"level": spec.load, "observed": observed}
    summary["fault"] = {"level": spec.fault, "injection": spec.fault_injection}
    if extra_summary is not None:
        summary.update(extra_summary())
    core.write_run(run_dir, manifest, [s.to_row() for s in samples], summary)
    return {"run_dir": str(run_dir / manifest["run_id"]), "summary": summary,
            "manifest_run_id": manifest["run_id"]}


def summarize(samples: list[core.LatencySample], spec: BenchSpec, agent_name: str) -> dict[str, Any]:
    lat = [s.latency_ms for s in samples if s.ok]
    ok_samples = [s for s in samples if s.ok]
    out = {
        "experiment": spec.experiment,
        "path": spec.path,
        "agent": agent_name,
        "seed": spec.seed,
        "bus_mode": spec.bus_mode,
        "n_planned": spec.n,
        "n_ok": len(ok_samples),
        "n_failed": len(samples) - len(ok_samples),
        "timeout_rate": (sum(1 for s in samples if s.timed_out) / len(samples)) if samples else None,
        "latency_ms": core.summarize_latency(lat, seed=spec.seed),
        "legs_ms": {
            "detect": core.summarize_latency([s.detect_ms for s in ok_samples], seed=spec.seed),
            "infer": core.summarize_latency([s.infer_ms for s in ok_samples], seed=spec.seed),
            "commit": core.summarize_latency([s.commit_ms for s in ok_samples], seed=spec.seed),
        },
        "tokens": {
            "out_mean": (sum(s.out_tokens for s in ok_samples) / len(ok_samples)) if ok_samples else 0.0,
            "prompt_mean": (sum(s.prompt_tokens for s in ok_samples) / len(ok_samples)) if ok_samples else 0.0,
            # median of the measured output length: this, not max_tokens, is
            # the P3 x-axis (see agents.system_prompt / protocol.md v1.2)
            "out_p50": core.summarize_latency([float(s.out_tokens) for s in ok_samples], seed=spec.seed)["p50"]
            if ok_samples else 0.0,
        },
        "note_counts": _counts(ok_samples),
    }
    if lat:
        l = out["latency_ms"]
        rule = core.AdmissibilityRule()
        sigma = float(l.get("std", 0.0))
        out["admissibility"] = {
            "rule": rule.to_dict(),
            "min_loop_period_s": rule.min_loop_period_s(float(l["p95"]), sigma),
            "placement": {
                name: rule.verdict(float(l["p95"]), sigma, tc)
                for name, tc in core.LOOP_CLASSES.items()
            },
        }
    return out


def _counts(samples: list[core.LatencySample]) -> dict[str, int]:
    out: dict[str, int] = {}
    for s in samples:
        out[s.note] = out.get(s.note, 0) + 1
    return out
