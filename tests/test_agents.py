import asyncio
import json
from pathlib import Path

import pytest

from ebp.agents import CloudLLMAgent, LocalLLMAgent, RuleAgent, parse_action
from ebp.bus import Spool


def test_parse_action_strict_and_dirty():
    action, note = parse_action('{"feed_override": 0.42}')
    assert action == {"feed_override": 0.42} and note == "json"

    action, note = parse_action('```json\n{"feed_override": -1.7}\n```')
    assert action == {"feed_override": -1.0}  # clamped

    action, note = parse_action("feed_override = 0.35")
    assert action == {"feed_override": 0.35} and note == "regex"

    action, note = parse_action("I cannot comply.")
    assert action is None and note == "unparseable"

    action, note = parse_action("")
    assert action is None and note == "empty"


async def test_rule_agent_is_deterministic_and_bounded():
    a = RuleAgent()
    obs = {"err_um": 10.0, "y_um": 2.0, "sp_um": 12.0, "rpm": 8000.0}
    r1 = await a.decide(obs)
    r2 = await a.decide(dict(obs))
    assert r1.action == r2.action == {"feed_override": 0.2}
    assert r1.ok and r1.note == "rule"

    big = await a.decide({**obs, "err_um": 10_000.0})
    assert big.action["feed_override"] == 1.0


async def test_local_agent_rejects_missing_server():
    a = LocalLLMAgent(base_url="http://127.0.0.1:9", timeout_s=1.0)
    with pytest.raises(Exception):
        await a.decide({"err_um": 1.0})
    await a.aclose()


def test_cloud_agent_requires_key_env_only_at_call_time():
    a = CloudLLMAgent(api_key_env="EBP_TEST_MISSING_KEY")
    assert a.base_url.startswith("http")


def test_spool_loses_nothing_and_marks_sent(tmp_path: Path):
    sp = Spool(tmp_path / "spool.sqlite")
    for i in range(500):
        sp.append(i * 1000, "bench/telemetry", {"i": i, "v": float(i)})
    assert sp.counts() == {"total": 500, "sent": 0, "pending": 500}

    published: list[tuple[str, str]] = []

    async def fake_publish(topic: str, payload: str) -> None:
        published.append((topic, payload))

    n = asyncio.run(sp.flush_async(fake_publish, limit=1000))
    assert n == 500
    assert sp.counts() == {"total": 500, "sent": 500, "pending": 0}
    assert sp.distinct_payloads() == 500
    assert json.loads(published[-1][1])["i"] == 499
    # replay after the link comes back: nothing left, nothing duplicated
    assert asyncio.run(sp.flush_async(fake_publish)) == 0
    sp.close()


# --------------------------------------------------------------------------- #
# P3 output-length arm: pad prompt + effective-config manifest
# --------------------------------------------------------------------------- #


def test_pad_prompt_is_byte_identical_when_disabled():
    from ebp.agents import SYSTEM_PROMPT, system_prompt

    assert system_prompt(0) == SYSTEM_PROMPT
    assert system_prompt(-1) == SYSTEM_PROMPT
    assert system_prompt(1).startswith(SYSTEM_PROMPT)
    assert system_prompt(1) != SYSTEM_PROMPT


def test_pad_prompt_only_k_changes_between_arms():
    from ebp.agents import system_prompt

    p1, p60 = system_prompt(1), system_prompt(60)
    assert "1 to 1" in p1 and "1 to 60" in p60
    # identical instruction skeleton: swapping K is the only text difference
    assert p60.replace("1 to 60", "1 to 1") == p1


def test_describe_exposes_effective_config_without_secrets():
    a = CloudLLMAgent(max_tokens=256, pad_k=60,
                      extra_body={"thinking": {"type": "disabled"}})
    d = a.describe()
    assert d["max_tokens"] == 256 and d["pad_k"] == 60
    assert d["extra_body"] == {"thinking": {"type": "disabled"}}
    assert d["api_key_env"] == "E2_CLOUD_KEY"
    assert "key" not in {k.lower() for k in d}  # the value itself is never read in


def test_local_describe_records_pad_k():
    d = LocalLLMAgent(pad_k=1, max_tokens=256).describe()
    assert d["kind"] == "local" and d["pad_k"] == 1 and d["max_tokens"] == 256
