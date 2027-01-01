#!/usr/bin/env python
"""Probe the cloud endpoint BEFORE spending a 200-sample cell.

Answers five questions, in order, and prints one verdict line:

  1. is the key accepted / is the endpoint reachable
  2. is the model id valid (prints the model echoed back)
  3. is `seed` accepted            (400 -> not supported; set send_seed: false)
  4. is response_format json_object accepted
  5. is thinking mode OFF          (reasoning_tokens must be 0)
  . and the baseline latency of n calls + JSON parse success

Usage:
    export E2_CLOUD_KEY=sk-...            # or put it in <project>/.env
    .venv/bin/python scripts/check_cloud.py --n 5
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

import httpx
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ebp.core import load_dotenv  # noqa: E402
from ebp.agents import SYSTEM_PROMPT, parse_action  # noqa: E402

OBS = {"err_um": 6.2, "y_um": 1.8, "sp_um": 8.0, "rpm": 9000.0}


def base_payload(model: str, max_tokens: int, extra_body: dict | None) -> dict:
    p = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(OBS, sort_keys=True)},
        ],
        "temperature": 0.2,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
        "stream": False,
    }
    if extra_body:
        p.update(extra_body)
    return p


async def post(client: httpx.AsyncClient, payload: dict) -> tuple[int, dict | None, str, float]:
    t0 = time.perf_counter()
    try:
        r = await client.post("/chat/completions", json=payload)
    except Exception as exc:  # network error
        return 0, None, repr(exc), (time.perf_counter() - t0) * 1e3
    ms = (time.perf_counter() - t0) * 1e3
    try:
        body = r.json()
    except Exception:
        body = {"raw": r.text[:300]}
    return r.status_code, body, json.dumps(body, ensure_ascii=False)[:400], ms


def err_of(body: dict | None) -> str:
    if not body:
        return ""
    e = body.get("error")
    if isinstance(e, dict):
        return f"{e.get('type')}|{e.get('code')}|{e.get('message')}"[:300]
    return ""


def usage_of(body: dict | None) -> tuple[int, int, int]:
    u = (body or {}).get("usage") or {}
    reasoning = int((u.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
    return int(u.get("prompt_tokens") or 0), int(u.get("completion_tokens") or 0), reasoning


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(ROOT / "config" / "bench.yaml"))
    ap.add_argument("--model", default=None)
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--max-tokens", type=int, default=None)
    args = ap.parse_args()

    load_dotenv()
    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    cloud = dict(cfg["agents"]["cloud"])
    if args.model:
        cloud["model"] = args.model
    if args.max_tokens is not None:
        cloud["max_tokens"] = args.max_tokens

    key_env = cloud.get("api_key_env", "E2_CLOUD_KEY")
    import os

    if not os.environ.get(key_env):
        print(f"[FAIL] 环境变量 {key_env} 为空；请 export {key_env}=... 或写入 {ROOT / '.env'}")
        return 2

    headers = {"Authorization": f"Bearer {os.environ[key_env]}"}
    base = cloud.get("base_url", "https://api.deepseek.com/v1").rstrip("/")
    extra = cloud.get("extra_body")
    print(f"base_url = {base}")
    print(f"model    = {cloud['model']}")
    print(f"extra_body = {extra}")
    print("-" * 72)

    async with httpx.AsyncClient(base_url=base, headers=headers,
                                 timeout=httpx.Timeout(cloud.get("timeout_s", 30.0))) as cli:
        # 1) key + model + extra_body: one real call
        p1 = base_payload(cloud["model"], cloud["max_tokens"], extra)
        code, body, snippet, ms = await post(cli, p1)
        print(f"[1] 基础调用          HTTP {code}  {ms:.0f} ms")
        if code != 200:
            print("    ", err_of(body) or snippet)
        else:
            content = ((body.get("choices") or [{}])[0].get("message") or {}).get("content", "")
            pt, ct, rt = usage_of(body)
            action, note = parse_action(content)
            print(f"     model_echo={body.get('model')!r} content={content[:80]!r}")
            print(f"     tokens in/out={pt}/{ct} reasoning={rt} parse={note} action={action}")

        # 2) seed supported?
        p2 = dict(p1, seed=0)
        code2, body2, snip2, _ = await post(cli, p2)
        seed_ok = code2 == 200
        print(f"[2] 带 seed=0         HTTP {code2}  -> {'支持' if seed_ok else '不支持: ' + (err_of(body2) or snip2)[:120]}")

        # 3) json_object supported?  (only meaningful if 1 failed for a format reason)
        p3 = {k: v for k, v in p1.items() if k != "response_format"}
        code3, body3, snip3, _ = await post(cli, p3)
        print(f"[3] 去掉 response_fmt HTTP {code3}  -> {'JSON 模式可用' if code in (200,) else '见 [1]'}")

        # 4) repeated calls: latency + thinking leakage
        print(f"[4] 连续 {args.n} 次调用（延迟与思考模式检查）")
        lats, bad = [], 0
        for i in range(args.n):
            code, body, snippet, ms = await post(cli, p1)
            if code != 200:
                bad += 1
                print(f"     #{i} HTTP {code} {err_of(body)[:120]}")
                continue
            pt, ct, rt = usage_of(body)
            content = ((body.get("choices") or [{}])[0].get("message") or {}).get("content", "")
            action, note = parse_action(content)
            lats.append(ms)
            if rt:
                print(f"     #{i} 思考模式仍在生成: reasoning_tokens={rt}")
            print(f"     #{i} {ms:6.0f} ms  out_tokens={ct} parse={note}")
        if lats:
            lats.sort()
            print(f"     中位数 {lats[len(lats)//2]:.0f} ms  最小 {lats[0]:.0f}  最大 {lats[-1]:.0f}")

    print("-" * 72)
    ok = (code == 200) and bool(lats) and bad == 0
    print("VERDICT:", "OK — 可跑正式单元（若 [2] 不支持 seed，请在 config 里保持 send_seed: false）" if ok else "FAIL — 先修 [1] 再看")
    print("config 建议:")
    print(f"  model: {cloud['model']}")
    print(f"  send_seed: {str(seed_ok).lower()}")
    print(f"  extra_body: {json.dumps(extra) if extra else '{}'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
