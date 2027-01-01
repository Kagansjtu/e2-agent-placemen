#!/usr/bin/env python
"""Background-load generator for latency factor C (protocol §5.2 C).

L0  no load (the bench generates it itself)
L1  telemetry 100 Hz: the controller's own cyclic writes into the OPC UA server
L2  L1 + one OPC UA subscription at 1 kHz watching 8 monitored items

This script is spawned *as a separate process* by ``run_latency_bench.py`` when
``--load`` is L1 or L2, so that the load competes with the bench for the host
(CPU, server task queue) the way a second PLC task would, rather than sharing
the bench's asyncio loop.

It prints one JSON status line every two seconds and a final line on SIGTERM:

    {"t": 2.0, "telemetry_hz": 98.4, "sub_hz": 912.0, "sub_items": 8,
     "cpu_s": 0.21}

The bench keeps the last line in ``summary.json -> load.observed``.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import signal
import time

from asyncua import Client


class Counter:
    def __init__(self) -> None:
        self.n = 0

    def datachange_notification(self, node, val, data) -> None:  # noqa: D401
        self.n += 1


async def _connect(url: str, deadline_s: float) -> Client:
    t0 = time.monotonic()
    last: Exception | None = None
    while time.monotonic() - t0 < deadline_s:
        client = Client(url)
        try:
            await client.connect()
            return client
        except Exception as exc:  # server not up yet
            last = exc
            await asyncio.sleep(0.25)
    raise SystemExit(f"[loadgen] cannot connect to {url}: {last}")


async def run(args: argparse.Namespace) -> int:
    client = await _connect(args.endpoint, args.wait_s)
    stop = asyncio.Event()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            pass

    nsi = await client.get_namespace_index("urn:ebp:bench")
    bench = await client.nodes.objects.get_child_from_string(f"{nsi}:Bench")
    names = ["spindle_rpm", "spindle_temp_c", "thermal_err_um",
             "feed_override", "trigger", "action"]
    nodes = {n: await bench.get_child_from_string(f"{nsi}:{n}") for n in names}

    sub_counter = Counter()
    subs = []
    if args.mode == "L2":
        # one subscription per monitored item: "OPC UA subscription 1 kHz x 8"
        items = [nodes[n] for n in names]
        while len(items) < args.subs:  # 8 items over the 6 bench nodes
            items.append(nodes[names[len(items) % len(names)]])
        period_ms = max(1, int(round(1000.0 / args.sub_hz)))
        for node in items[: args.subs]:
            sub = await client.create_subscription(period=period_ms, handler=sub_counter)
            await sub.subscribe_data_change(node, queuesize=1, sampling_interval=period_ms)
            subs.append(sub)

    tele_nodes = [nodes["spindle_rpm"], nodes["spindle_temp_c"], nodes["thermal_err_um"]]
    tele_count = {"n": 0}
    period = 1.0 / args.telemetry_hz

    async def telemetry() -> None:
        i = 0
        next_t = time.perf_counter()
        while not stop.is_set():
            try:
                await tele_nodes[0].write_value(3000.0 + 50.0 * (i % 20) / 20.0)
                await tele_nodes[1].write_value(25.0 + 0.01 * (i % 100))
                await tele_nodes[2].write_value(1.0 + 0.001 * (i % 50))
            except Exception:
                return
            i += 1
            tele_count["n"] = i
            next_t += period
            delay = next_t - time.perf_counter()
            if delay > 0:
                await asyncio.sleep(delay)
            elif delay < -0.5:  # hopelessly behind: resync instead of spinning
                next_t = time.perf_counter()

    print(json.dumps({
        "t": 0.0, "mode": args.mode, "telemetry_hz": None, "sub_hz": None,
        "sub_items": args.subs if args.mode == "L2" else 0,
        "sub_notifications": 0, "telemetry_writes": 0, "cpu_s": 0.0,
    }), flush=True)

    task = asyncio.create_task(telemetry())
    t0 = time.monotonic()
    prev_t, prev_tele, prev_sub = t0, 0, 0
    cpu0 = time.process_time()

    while not stop.is_set() and (args.duration <= 0 or time.monotonic() - t0 < args.duration):
        await asyncio.sleep(2.0)
        now = time.monotonic()
        dt = now - prev_t
        line = {
            "t": round(now - t0, 2),
            "mode": args.mode,
            "telemetry_hz": round((tele_count["n"] - prev_tele) / dt, 1) if dt > 0 else None,
            "sub_hz": round((sub_counter.n - prev_sub) / dt, 1) if dt > 0 else None,
            "sub_items": args.subs if args.mode == "L2" else 0,
            "sub_notifications": sub_counter.n,
            "telemetry_writes": tele_count["n"],
            "cpu_s": round(time.process_time() - cpu0, 3),
        }
        print(json.dumps(line), flush=True)
        prev_t, prev_tele, prev_sub = now, tele_count["n"], sub_counter.n

    stop.set()
    task.cancel()
    try:
        await task
    except (asyncio.CancelledError, Exception):
        pass
    for s in subs:
        try:
            await s.delete()
        except Exception:
            pass
    try:
        await client.disconnect()
    except Exception:
        pass
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["L1", "L2"], default="L2")
    ap.add_argument("--endpoint", default="opc.tcp://127.0.0.1:4841/ebp/")
    ap.add_argument("--telemetry-hz", type=float, default=100.0)
    ap.add_argument("--subs", type=int, default=8)
    ap.add_argument("--sub-hz", type=float, default=1000.0)
    ap.add_argument("--duration", type=float, default=0.0, help="seconds; 0 = until SIGTERM")
    ap.add_argument("--wait-s", type=float, default=20.0, help="how long to wait for the server")
    args = ap.parse_args()
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
