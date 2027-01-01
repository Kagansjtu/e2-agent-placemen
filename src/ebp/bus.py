"""Transport layer for the P2 path plus a store-and-forward spool.

Two interchangeable buses:

* InProcBus  - zero-dependency asyncio pub/sub.  Use it to validate the
               measurement path; every run using it is flagged
               `bus_mode: inproc` in the manifest so it can never be mistaken
               for an MQTT measurement.
* MqttBus    - aiomqtt against a real broker (mosquitto).  This is the bus that
               produces reportable P2 numbers.

Spool is the SQLite write-ahead buffer used for the disconnect/replay test
(no record may be lost while the link is down).
"""
from __future__ import annotations

import asyncio
import json
import sqlite3
from collections import defaultdict
from pathlib import Path
from typing import Any, Awaitable, Callable

import aiomqtt


class InProcBus:
    mode = "inproc"

    def __init__(self) -> None:
        self._subs: dict[str, list[asyncio.Queue]] = defaultdict(list)

    async def publish(self, topic: str, payload: str) -> None:
        for q in list(self._subs.get(topic, [])):
            q.put_nowait(payload)

    async def subscribe(self, topic: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue()
        self._subs[topic].append(q)
        return q

    async def aclose(self) -> None:
        self._subs.clear()


class MqttBus:
    mode = "broker"

    def __init__(self, host: str = "127.0.0.1", port: int = 1883, client_id: str = "ebp") -> None:
        self.host, self.port, self.client_id = host, port, client_id
        self._client: aiomqtt.Client | None = None
        self._subs: dict[str, list[asyncio.Queue]] = defaultdict(list)
        self._reader: asyncio.Task[Any] | None = None

    async def connect(self) -> "MqttBus":
        self._client = aiomqtt.Client(hostname=self.host, port=self.port, identifier=self.client_id)
        await self._client.__aenter__()
        self._reader = asyncio.create_task(self._dispatch())
        return self

    async def _dispatch(self) -> None:
        assert self._client is not None
        async for msg in self._client.messages:
            topic = str(msg.topic)
            payload = msg.payload.decode() if isinstance(msg.payload, (bytes, bytearray)) else str(msg.payload)
            for q in list(self._subs.get(topic, [])):
                q.put_nowait(payload)

    async def publish(self, topic: str, payload: str) -> None:
        assert self._client is not None
        await self._client.publish(topic, payload, qos=1)

    async def subscribe(self, topic: str) -> asyncio.Queue:
        assert self._client is not None
        q: asyncio.Queue = asyncio.Queue()
        self._subs[topic].append(q)
        await self._client.subscribe(topic, qos=1)
        return q

    async def aclose(self) -> None:
        if self._reader is not None:
            self._reader.cancel()
            try:
                await self._reader
            except (asyncio.CancelledError, Exception):
                pass
        if self._client is not None:
            await self._client.__aexit__(None, None, None)
            self._client = None


class Spool:
    """Append-only SQLite spool.  Used to prove zero loss across a disconnect."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._db = sqlite3.connect(self.path)
        self._db.execute(
            """CREATE TABLE IF NOT EXISTS records (
                   seq     INTEGER PRIMARY KEY AUTOINCREMENT,
                   ts_ns   INTEGER NOT NULL,
                   topic   TEXT    NOT NULL,
                   payload TEXT    NOT NULL,
                   sent    INTEGER NOT NULL DEFAULT 0
               )"""
        )
        self._db.commit()

    def append(self, ts_ns: int, topic: str, payload: dict[str, Any]) -> int:
        cur = self._db.execute(
            "INSERT INTO records (ts_ns, topic, payload) VALUES (?,?,?)",
            (ts_ns, topic, json.dumps(payload, sort_keys=True)),
        )
        self._db.commit()
        return int(cur.lastrowid)

    def pending(self, limit: int = 1000) -> list[tuple[int, str, str]]:
        rows = self._db.execute(
            "SELECT seq, topic, payload FROM records WHERE sent = 0 ORDER BY seq LIMIT ?",
            (limit,),
        ).fetchall()
        return [(int(r[0]), str(r[1]), str(r[2])) for r in rows]

    def mark_sent(self, seqs: list[int]) -> None:
        if not seqs:
            return
        self._db.executemany("UPDATE records SET sent = 1 WHERE seq = ?", [(s,) for s in seqs])
        self._db.commit()

    async def flush_async(self, publish: Callable[[str, str], Awaitable[None]], limit: int = 1000) -> int:
        rows = self.pending(limit)
        for seq, topic, payload in rows:
            await publish(topic, payload)
        self.mark_sent([r[0] for r in rows])
        return len(rows)

    def counts(self) -> dict[str, int]:
        total = int(self._db.execute("SELECT COUNT(*) FROM records").fetchone()[0])
        sent = int(self._db.execute("SELECT COUNT(*) FROM records WHERE sent = 1").fetchone()[0])
        return {"total": total, "sent": sent, "pending": total - sent}

    def distinct_payloads(self) -> int:
        return int(self._db.execute("SELECT COUNT(DISTINCT payload) FROM records").fetchone()[0])

    def close(self) -> None:
        self._db.close()
