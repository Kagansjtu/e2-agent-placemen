#!/usr/bin/env python
"""Start a local MQTT broker (amqtt, pure Python) for the `bus_mode: broker` path.

Only needed because this machine has no mosquitto.  A real deployment would use
mosquitto; this script exists so that the P2 numbers can still be produced with
a genuine MQTT broker and a genuine TCP round trip, with nothing installed
outside the project venv.

Usage:
    .venv/bin/python scripts/run_broker.py            # 127.0.0.1:1883, until Ctrl-C
    .venv/bin/python scripts/run_broker.py --port 1884
"""
from __future__ import annotations

import argparse
import asyncio
import logging

from amqtt.broker import Broker


def make_config(host: str, port: int) -> dict:
    return {
        "listeners": {
            "default": {
                "type": "tcp",
                "bind": f"{host}:{port}",
            }
        },
        "sys_interval": 0,
        "auth": {"allow-anonymous": True},
        "topic-check": {"enabled": False},
    }


async def serve(host: str, port: int) -> None:
    broker = Broker(make_config(host, port))
    await broker.start()
    print(f"[broker] listening on mqtt://{host}:{port}", flush=True)
    try:
        await asyncio.Event().wait()
    finally:
        await broker.shutdown()
        print("[broker] stopped", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=1883)
    args = ap.parse_args()
    logging.basicConfig(level=logging.WARNING)
    try:
        asyncio.run(serve(args.host, args.port))
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
