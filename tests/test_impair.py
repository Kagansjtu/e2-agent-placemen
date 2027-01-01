import socket
import threading
import time

import pytest

from ebp.impair import ImpairRelay


def _echo_server():
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(4)
    port = srv.getsockname()[1]

    def serve():
        conn, _ = srv.accept()
        try:
            while True:
                d = conn.recv(4096)
                if not d:
                    break
                conn.sendall(d)
        finally:
            conn.close()

    threading.Thread(target=serve, daemon=True).start()
    return srv, port


def _connect_through(relay_port: int, target_port: int) -> socket.socket:
    s = socket.create_connection(("127.0.0.1", relay_port), timeout=5)
    s.sendall(f"CONNECT 127.0.0.1:{target_port} HTTP/1.1\r\nHost: x\r\n\r\n".encode())
    buf = b""
    while b"\r\n\r\n" not in buf:
        chunk = s.recv(1024)
        assert chunk, "relay closed before CONNECT response"
        buf += chunk
    assert b"200" in buf.split(b"\r\n")[0]
    return s


def test_relay_adds_one_rtt_per_round_trip():
    srv, echo_port = _echo_server()
    relay = ImpairRelay(rtt_ms=60.0, loss=0.0, hold_ms=0.0)
    rport = relay.start()
    try:
        s = _connect_through(rport, echo_port)
        t0 = time.perf_counter()
        s.sendall(b"ping")
        assert s.recv(16) == b"ping"
        rtt_ms = (time.perf_counter() - t0) * 1000.0
        assert 45.0 <= rtt_ms <= 250.0, rtt_ms
        st = relay.stats()
        assert st["kind"] == "userspace-tcp-relay" and st["rtt_ms"] == 60.0
        assert st["chunks"] >= 2 and st["held"] == 0
        s.close()
    finally:
        relay.stop()
        srv.close()


def test_relay_holds_chunks_when_loss_is_certain():
    srv, echo_port = _echo_server()
    relay = ImpairRelay(rtt_ms=0.0, loss=1.0, hold_ms=120.0)
    rport = relay.start()
    try:
        s = _connect_through(rport, echo_port)
        t0 = time.perf_counter()
        s.sendall(b"ping")
        assert s.recv(16) == b"ping"
        rtt_ms = (time.perf_counter() - t0) * 1000.0
        assert rtt_ms >= 220.0, rtt_ms          # both directions held once
        assert relay.stats()["held"] >= 2
        s.close()
    finally:
        relay.stop()
        srv.close()


def test_relay_rejects_non_connect_methods():
    relay = ImpairRelay(rtt_ms=1.0, loss=0.0)
    rport = relay.start()
    try:
        s = socket.create_connection(("127.0.0.1", rport), timeout=5)
        s.sendall(b"GET / HTTP/1.1\r\nHost: x\r\n\r\n")
        resp = s.recv(64)
        assert b"405" in resp
        s.close()
    finally:
        relay.stop()
