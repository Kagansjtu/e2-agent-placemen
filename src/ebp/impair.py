"""Userspace network impairment for fault factor N1 (protocol §5.2 D / §5.4).

Why this exists
---------------
Protocol §5.4 prescribes kernel-level dummynet (`pf` / `dnctl`) for N1 and only
allows an application-layer fallback when pf is unavailable.  On the bench host
pf needs root and cannot be driven from a non-interactive run, so this module
is the fallback: a local HTTP CONNECT relay that sits between the agent and
its model endpoint.

What it emulates, and what it does not
-------------------------------------
* delay  : a chunk that starts a burst (idle for more than `burst_gap_ms`) is
           forwarded `rtt_ms / 2` later; chunks that belong to the same burst
           follow it at their own spacing.  One request/response pair therefore
           pays one full `rtt_ms` per round trip, like a propagation delay,
           instead of `rtt_ms` per TCP segment.
* loss   : a random `loss` fraction of chunks is held back an extra
           `hold_ms` before forwarding (a retransmission-like stall).  There
           is no congestion-window collapse and no connection drop, so the
           tail it produces is a *lower* bound of a real lossy link.

The manifest must record ``fault_injection: "userspace-tcp-relay"`` so that a
reader can tell these cells apart from a pf-injected run.
"""
from __future__ import annotations

import queue
import random
import socket
import threading
import time
from dataclasses import dataclass, field


@dataclass
class RelayStats:
    connections: int = 0
    chunks: int = 0
    held: int = 0
    bytes_forwarded: int = 0
    down_s: float = 0.0
    up_s: float = 0.0

    def as_dict(self) -> dict:
        return {
            "connections": self.connections,
            "chunks": self.chunks,
            "held": self.held,
            "held_ratio": (self.held / self.chunks) if self.chunks else 0.0,
            "bytes_forwarded": self.bytes_forwarded,
        }


def _recv_headers(conn: socket.socket, limit: int = 65536) -> bytes:
    buf = b""
    while b"\r\n\r\n" not in buf and len(buf) < limit:
        chunk = conn.recv(4096)
        if not chunk:
            break
        buf += chunk
    return buf


class ImpairRelay:
    """HTTP CONNECT relay that delays every chunk and holds a fraction of them."""

    def __init__(
        self,
        rtt_ms: float = 50.0,
        loss: float = 0.01,
        hold_ms: float = 200.0,
        burst_gap_ms: float = 2.0,
        host: str = "127.0.0.1",
        port: int = 0,
        seed: int = 0,
    ) -> None:
        self.rtt_ms = float(rtt_ms)
        self.loss = float(loss)
        self.hold_ms = float(hold_ms)
        self.burst_gap_s = float(burst_gap_ms) / 1000.0
        self.one_way_s = self.rtt_ms / 2000.0
        self.hold_s = self.hold_ms / 1000.0
        self.seed = int(seed)
        self._host = host
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind((host, port))
        self._sock.listen(64)
        self.port = self._sock.getsockname()[1]
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._stats = RelayStats()
        self._open: set[socket.socket] = set()
        self._threads: list[threading.Thread] = []
        self._accept_thread: threading.Thread | None = None

    # -- lifecycle -------------------------------------------------------- #

    def start(self) -> int:
        self._accept_thread = threading.Thread(target=self._accept_loop, daemon=True)
        self._accept_thread.start()
        return self.port

    def stop(self) -> None:
        self._stop.set()
        try:
            self._sock.close()
        except OSError:
            pass
        with self._lock:
            socks = list(self._open)
        for s in socks:
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                s.close()
            except OSError:
                pass
        for t in self._threads:
            t.join(timeout=1.0)

    @property
    def url(self) -> str:
        return f"http://{self._host}:{self.port}"

    def stats(self) -> dict:
        with self._lock:
            d = self._stats.as_dict()
        d.update({
            "kind": "userspace-tcp-relay",
            "rtt_ms": self.rtt_ms,
            "loss": self.loss,
            "hold_ms": self.hold_ms,
            "burst_gap_ms": self.burst_gap_s * 1000.0,
            "port": self.port,
        })
        return d

    # -- internals -------------------------------------------------------- #

    def _accept_loop(self) -> None:
        while not self._stop.is_set():
            try:
                conn, _addr = self._sock.accept()
            except OSError:
                break
            with self._lock:
                self._open.add(conn)
                self._stats.connections += 1
            t = threading.Thread(target=self._handle, args=(conn,), daemon=True)
            self._threads.append(t)
            t.start()

    def _handle(self, conn: socket.socket) -> None:
        upstream: socket.socket | None = None
        try:
            head = _recv_headers(conn)
            if not head:
                return
            first = head.split(b"\r\n", 1)[0].decode("latin1")
            parts = first.split()
            if len(parts) < 2 or parts[0].upper() != "CONNECT":
                conn.sendall(b"HTTP/1.1 405 Method Not Allowed\r\n\r\n")
                return
            target = parts[1]
            host, _, port_s = target.rpartition(":")
            port = int(port_s) if port_s else 443
            upstream = socket.create_connection((host, port), timeout=15.0)
            upstream.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            conn.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            with self._lock:
                self._open.add(upstream)
            rng = random.Random(self.seed ^ hash(host))
            pumps = [
                threading.Thread(target=self._pump, args=(conn, upstream, rng, True), daemon=True),
                threading.Thread(target=self._pump, args=(upstream, conn, rng, False), daemon=True),
            ]
            for p in pumps:
                p.start()
            for p in pumps:
                p.join()
        except OSError:
            return
        finally:
            for s in (conn, upstream):
                if s is None:
                    continue
                with self._lock:
                    self._open.discard(s)
                try:
                    s.close()
                except OSError:
                    pass

    def _pump(self, src: socket.socket, dst: socket.socket, rng: random.Random,
              upstream_dir: bool) -> None:
        q: "queue.Queue[tuple[float, bytes] | None]" = queue.Queue()

        def reader() -> None:
            last_arrival = 0.0
            last_due = 0.0
            try:
                while not self._stop.is_set():
                    data = src.recv(65536)
                    if not data:
                        break
                    now = time.monotonic()
                    # a burst (back-to-back segments of one write) pays the
                    # one-way delay once, not once per segment
                    delay = self.one_way_s if (now - last_arrival) > self.burst_gap_s else 0.0
                    last_arrival = now
                    with self._lock:
                        self._stats.chunks += 1
                        if rng.random() < self.loss:
                            delay += self.hold_s
                            self._stats.held += 1
                    due = max(now + delay, last_due)
                    last_due = due
                    q.put((due, data))
            except OSError:
                pass
            q.put(None)

        def writer() -> None:
            while True:
                item = q.get()
                if item is None:
                    break
                due, data = item
                wait = due - time.monotonic()
                if wait > 0:
                    time.sleep(wait)
                try:
                    dst.sendall(data)
                except OSError:
                    break
                with self._lock:
                    self._stats.bytes_forwarded += len(data)
                    if upstream_dir:
                        self._stats.up_s += len(data)
                    else:
                        self._stats.down_s += len(data)
            try:
                dst.shutdown(socket.SHUT_WR)
            except OSError:
                pass

        rt = threading.Thread(target=reader, daemon=True)
        wt = threading.Thread(target=writer, daemon=True)
        rt.start()
        wt.start()
        rt.join()
        wt.join()
