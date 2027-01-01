#!/usr/bin/env python
"""Run one latency-benchmark cell and print its summary.

Examples
--------
    python scripts/run_latency_bench.py --agent rule  --path P0 --n 500
    python scripts/run_latency_bench.py --agent rule  --path P2 --n 500 --bus-mode broker
    python scripts/run_latency_bench.py --agent local --path P2 --n 200 --model qwen2.5:7b-instruct-q4_K_M
    python scripts/run_latency_bench.py --agent cloud --path P2 --n 200 --model deepseek-chat

Every invocation writes an immutable run directory under results/e2_latency/.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ebp.agents import make_agent  # noqa: E402
from ebp.core import load_dotenv  # noqa: E402
from ebp.harness import BenchSpec, run_bench  # noqa: E402


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "config" / "bench.yaml"))
    ap.add_argument("--agent", choices=["rule", "local", "cloud"], default="rule")
    ap.add_argument("--path", choices=["P0", "P1", "P2"], default="P0")
    ap.add_argument("--n", type=int, default=None)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--model", default=None)
    ap.add_argument("--max-tokens", type=int, default=None)
    ap.add_argument("--pad-k", type=int, default=None,
                    help="P3 output-length arm: append the pad-array 1..K instruction (0 = base prompt)")
    ap.add_argument("--timeout", type=float, default=None)
    ap.add_argument("--bus-mode", choices=["inproc", "broker"], default=None)
    ap.add_argument("--warmup", type=int, default=None)
    ap.add_argument("--notes", default="")
    ap.add_argument("--out", default=None)
    return ap.parse_args()


def main() -> int:
    args = parse_args()
    load_dotenv()  # E2_CLOUD_KEY may live in <project>/.env; real env vars win
    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    agent_cfg = dict(cfg.get("agents", {}).get(args.agent, {}))
    bench_cfg = dict(cfg.get("bench", {}))

    if args.model:
        agent_cfg["model"] = args.model
    if args.max_tokens is not None:
        agent_cfg["max_tokens"] = args.max_tokens
    if args.pad_k is not None:
        agent_cfg["pad_k"] = args.pad_k
    if args.path in ("P1", "P2") and "name" not in agent_cfg:
        agent_cfg["name"] = f"A-{args.agent}"

    spec = BenchSpec(
        path=args.path,
        n=args.n if args.n is not None else int(bench_cfg.get("n", {}).get(args.agent, 200)),
        seed=args.seed if args.seed is not None else int(bench_cfg.get("seed", 0)),
        timeout_s=args.timeout if args.timeout is not None else float(bench_cfg.get("timeout_s", 15.0)),
        bus_mode=args.bus_mode or bench_cfg.get("bus_mode", "inproc"),
        tick_s=float(bench_cfg.get("tick_ms", 0.5)) / 1e3,
        endpoint=bench_cfg.get("endpoint", "opc.tcp://127.0.0.1:4841/ebp/"),
        out_root=args.out or str(ROOT / "results"),
        notes=args.notes,
    )

    agent = make_agent(args.agent, agent_cfg)
    warmup = args.warmup if args.warmup is not None else (
        int(bench_cfg.get("warmup", {}).get(args.agent, 3)) if args.agent != "rule" else 0
    )

    async def _go() -> dict:
        if warmup:
            fn = getattr(agent, "warmup", None)
            if fn is not None:
                discarded = await fn(warmup)
                print(f"# warmup discarded: {[round(x, 1) for x in discarded]} ms", file=sys.stderr)
        try:
            return await run_bench(agent, spec)
        finally:
            close = getattr(agent, "aclose", None)
            if close is not None:
                await close()

    out = asyncio.run(_go())
    describe = getattr(agent, "describe", None)
    if callable(describe):
        out["agent_config"] = describe()
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
