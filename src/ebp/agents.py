"""Agent implementations under test (A0 rule / A1 local LLM / A2 cloud LLM).

All three implement the same interface so that the harness, and therefore the
measurement path, is identical; only the decision leg changes.  That is what
makes the latency numbers comparable across agents.

Observation schema (dict):
    {"err_um": float, "y_um": float, "sp_um": float, "rpm": float}
Action schema (dict):
    {"feed_override": float}          in [-1, 1]
"""
from __future__ import annotations

import asyncio
import json
import math
import os
import re
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

SYSTEM_PROMPT = (
    "You are a process controller on a CNC machine tool. Given the current "
    "thermal error observation, return a feed-override correction. "
    'Reply with strict JSON only: {"feed_override": <number in [-1,1]>}. '
    "No prose, no units, no markdown."
)

# --------------------------------------------------------------------------- #
# Output-length manipulation: the P3 x-axis
# --------------------------------------------------------------------------- #
#
# A max_tokens cap does not set how long the model writes.  With the base
# prompt the reply is a 10-token JSON object whether the cap is 16 or 64
# (void run 20270101T091144381Z-fcf6d6a7-s0, protocol.md v1.2 notes).  To move
# the *measured* output length we append one instruction asking for a
# deterministic padding array 1..K.  Both arms of the P3 comparison carry the
# same instruction skeleton and the same cap; only K differs, so prompt
# length and max_tokens are held constant and N_out is the only intended
# difference.  With pad_k <= 0 the prompt is byte-identical to SYSTEM_PROMPT,
# so the base runs (A2 3x3) remain comparable.


def system_prompt(pad_k: int = 0) -> str:
    if pad_k <= 0:
        return SYSTEM_PROMPT
    return SYSTEM_PROMPT + (
        ' Additionally include a field "pad": a JSON array listing the integers '
        f"1 to {pad_k} in ascending order, one entry per element, no ellipsis."
    )



@dataclass
class AgentResult:
    action: dict[str, float]
    out_tokens: int = 0
    prompt_tokens: int = 0
    ok: bool = True
    note: str = ""


class Agent(Protocol):
    name: str

    async def decide(self, obs: dict[str, float]) -> AgentResult: ...


# --------------------------------------------------------------------------- #
# parsing
# --------------------------------------------------------------------------- #

_NUM = re.compile(r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?")


def parse_action(text: str) -> tuple[dict[str, float] | None, str]:
    """Tolerant parse of a model reply.  Returns (action, note).

    A parse failure is data, not an exception: the harness records it as
    ok=False so that 'invalid action rate' is reported next to the latencies.
    """
    if not text:
        return None, "empty"
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?|```$", "", cleaned, flags=re.MULTILINE).strip()
    try:
        obj = json.loads(cleaned)
        if isinstance(obj, dict) and "feed_override" in obj:
            v = float(obj["feed_override"])
            if math.isfinite(v):
                return {"feed_override": max(-1.0, min(1.0, v))}, "json"
        if isinstance(obj, (int, float)):
            return {"feed_override": max(-1.0, min(1.0, float(obj)))}, "json_scalar"
    except Exception:
        pass
    m = _NUM.search(cleaned)
    if m:
        return {"feed_override": max(-1.0, min(1.0, float(m.group(0))))}, "regex"
    return None, "unparseable"


# --------------------------------------------------------------------------- #
# A0: deterministic rule agent
# --------------------------------------------------------------------------- #


@dataclass
class RuleAgent:
    """Baseline floor: threshold/P law, no model, no allocation."""

    name: str = "A0-rule"
    gain_per_um: float = 0.02
    sleep_s: float = 0.0

    def describe(self) -> dict[str, Any]:
        return {
            "kind": "rule",
            "name": self.name,
            "gain_per_um": self.gain_per_um,
            "sleep_s": self.sleep_s,
        }

    async def decide(self, obs: dict[str, float]) -> AgentResult:
        if self.sleep_s > 0:
            await asyncio.sleep(self.sleep_s)
        u = max(-1.0, min(1.0, self.gain_per_um * float(obs.get("err_um", 0.0))))
        return AgentResult({"feed_override": round(u, 6)}, note="rule")


# --------------------------------------------------------------------------- #
# A1: local LLM through Ollama
# --------------------------------------------------------------------------- #


@dataclass
class LocalLLMAgent:
    name: str = "A1-local-llm"
    model: str = "qwen2.5:7b-instruct-q4_K_M"
    base_url: str = os.environ.get("E2_OLLAMA_URL", "http://127.0.0.1:11434")
    max_tokens: int = 16
    temperature: float = 0.2
    seed: int = 0
    keep_alive: str = "30m"
    timeout_s: float = 60.0
    pad_k: int = 0                 # >0: append the pad-array instruction (P3 arm)
    _client: httpx.AsyncClient | None = field(default=None, init=False, repr=False)

    def describe(self) -> dict[str, Any]:
        return {
            "kind": "local",
            "name": self.name,
            "model": self.model,
            "base_url": self.base_url,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "seed": self.seed,
            "keep_alive": self.keep_alive,
            "timeout_s": self.timeout_s,
            "pad_k": self.pad_k,
        }

    def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout_s)
        return self._client

    async def warmup(self, n: int = 3) -> list[float]:
        """Discarded calls: model load, KV cache, page-in.  Never reported."""
        obs = {"err_um": 5.0, "y_um": 7.0, "sp_um": 6.0, "rpm": 8000.0}
        out = []
        for i in range(n):
            t0 = time.perf_counter_ns()
            await self.decide(obs, seed=self.seed + i)
            out.append((time.perf_counter_ns() - t0) / 1e6)
        return out

    async def decide(self, obs: dict[str, float], seed: int | None = None) -> AgentResult:
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt(self.pad_k)},
                {"role": "user", "content": json.dumps(obs, sort_keys=True)},
            ],
            "stream": False,
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": self.temperature,
                "num_predict": self.max_tokens,
                "seed": self.seed if seed is None else seed,
            },
        }
        r = await self._http().post("/api/chat", json=payload)
        r.raise_for_status()
        data = r.json()
        text = (data.get("message") or {}).get("content", "")
        action, note = parse_action(text)
        out_t = int(data.get("eval_count") or 0)
        in_t = int(data.get("prompt_eval_count") or 0)
        if action is None:
            return AgentResult({"feed_override": 0.0}, out_t, in_t, ok=False, note=note)
        return AgentResult(action, out_t, in_t, ok=True, note=note)

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None


# --------------------------------------------------------------------------- #
# A2: cloud LLM through an OpenAI-compatible endpoint
# --------------------------------------------------------------------------- #


@dataclass
class CloudLLMAgent:
    name: str = "A2-cloud-llm"
    model: str = os.environ.get("E2_CLOUD_MODEL", "deepseek-flash")
    base_url: str = os.environ.get("E2_CLOUD_BASE", "https://api.deepseek.com/v1")
    api_key_env: str = "E2_CLOUD_KEY"
    max_tokens: int = 16
    temperature: float = 0.2
    seed: int = 0
    send_seed: bool = False       # most providers ignore or reject `seed`; see scripts/check_cloud.py
    extra_body: dict[str, Any] | None = None   # provider-specific switches, e.g. {"thinking": {"type": "disabled"}}
    timeout_s: float = 30.0
    max_retries: int = 2
    pad_k: int = 0                 # >0: append the pad-array instruction (P3 arm)
    proxy: str | None = None       # explicit HTTP proxy (N1 relay); None = direct
    _client: httpx.AsyncClient | None = field(default=None, init=False, repr=False)

    def describe(self) -> dict[str, Any]:
        return {
            "kind": "cloud",
            "name": self.name,
            "model": self.model,
            "base_url": self.base_url,
            "api_key_env": self.api_key_env,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
            "send_seed": self.send_seed,
            "extra_body": self.extra_body,
            "timeout_s": self.timeout_s,
            "max_retries": self.max_retries,
            "pad_k": self.pad_k,
            "proxy": self.proxy,
            "prompt_chars": len(system_prompt(self.pad_k)),
        }

    def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout_s,
                headers={"Authorization": f"Bearer {os.environ.get(self.api_key_env, '')}"},
                proxy=self.proxy,
            )
        return self._client

    async def warmup(self, n: int = 3) -> list[float]:
        """Discarded calls: TLS/connection setup, provider-side cache.  Never reported."""
        obs = {"err_um": 5.0, "y_um": 7.0, "sp_um": 6.0, "rpm": 8000.0}
        out = []
        for _ in range(n):
            t0 = time.perf_counter_ns()
            await self.decide(obs)
            out.append((time.perf_counter_ns() - t0) / 1e6)
        return out

    async def decide(self, obs: dict[str, float]) -> AgentResult:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt(self.pad_k)},
                {"role": "user", "content": json.dumps(obs, sort_keys=True)},
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "response_format": {"type": "json_object"},
            "stream": False,
        }
        if self.send_seed:
            payload["seed"] = self.seed
        if self.extra_body:
            payload.update(self.extra_body)
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                r = await self._http().post("/chat/completions", json=payload)
                if r.status_code in (429, 500, 502, 503, 504):
                    raise httpx.HTTPStatusError("retryable", request=r.request, response=r)
                r.raise_for_status()
                data = r.json()
                text = data["choices"][0]["message"].get("content", "")
                usage = data.get("usage") or {}
                action, note = parse_action(text)
                out_t = int(usage.get("completion_tokens") or 0)
                in_t = int(usage.get("prompt_tokens") or 0)
                reasoning = int((usage.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0)
                if reasoning:
                    # thinking mode left on: the latency is no longer a small controller
                    # agent's latency.  Keep the sample but make it visible in note_counts.
                    note = f"{note}|reasoning_tokens={reasoning}"
                if action is None:
                    return AgentResult({"feed_override": 0.0}, out_t, in_t, ok=False, note=note)
                return AgentResult(action, out_t, in_t, ok=True, note=note)
            except Exception as exc:  # noqa: BLE001 - retried, then surfaced to harness
                last_exc = exc
                await asyncio.sleep(0.5 * (2**attempt))
        raise RuntimeError(f"cloud agent failed after retries: {last_exc!r}")

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None


def make_agent(kind: str, cfg: dict[str, Any] | None = None) -> Agent:
    cfg = dict(cfg or {})
    if kind == "rule":
        return RuleAgent(**cfg)
    if kind == "local":
        return LocalLLMAgent(**cfg)
    if kind == "cloud":
        return CloudLLMAgent(**cfg)
    raise ValueError(f"unknown agent kind: {kind}")
