"""OPC UA bench server: the controller-side endpoint of the measurement path.

Variables (all writable, float):
    spindle_rpm, spindle_temp_c, thermal_err_um, feed_override,
    trigger, action, trigger_wait

`trigger` is the bench-side command index; the agent side watches it and
timestamps the moment the new value becomes visible.  `action` carries the
agent's decision back into the controller.
"""
from __future__ import annotations

from typing import Any

from asyncua import Client, Server, ua

NS_URI = "urn:ebp:bench"
DEFAULT_ENDPOINT = "opc.tcp://127.0.0.1:4841/ebp/"

VARS: dict[str, float] = {
    "spindle_rpm": 0.0,
    "spindle_temp_c": 25.0,
    "thermal_err_um": 0.0,
    "feed_override": 0.0,
    "trigger": 0.0,
    "action": 0.0,
}


class BenchServer:
    def __init__(
        self,
        endpoint: str = DEFAULT_ENDPOINT,
        ns: str = NS_URI,
        initial: dict[str, float] | None = None,
    ) -> None:
        self.endpoint = endpoint
        self.ns = ns
        self.initial = dict(initial or VARS)
        self._server: Server | None = None
        self._nodes: dict[str, Any] = {}

    async def start(self) -> "BenchServer":
        server = Server()
        await server.init()
        server.set_endpoint(self.endpoint)
        idx = await server.register_namespace(self.ns)
        obj = await server.nodes.objects.add_object(idx, "Bench")
        for name, val in self.initial.items():
            node = await obj.add_variable(idx, name, float(val))
            await node.set_writable()
            self._nodes[name] = node
        await server.start()
        self._server = server
        return self

    async def stop(self) -> None:
        if self._server is not None:
            await self._server.stop()
            self._server = None
            self._nodes.clear()

    async def write(self, name: str, value: float) -> None:
        await self._nodes[name].write_value(float(value))

    async def read(self, name: str) -> float:
        return float(await self._nodes[name].read_value())

    def node(self, name: str) -> Any:
        return self._nodes[name]

    async def __aenter__(self) -> "BenchServer":
        return await self.start()

    async def __aexit__(self, *exc: Any) -> None:
        await self.stop()


class BenchClient:
    def __init__(self, url: str = DEFAULT_ENDPOINT) -> None:
        self.url = url
        self._client: Client | None = None
        self._bench: Any = None
        self._nodes: dict[str, Any] = {}
        self._nsi: int = 0

    async def connect(self) -> "BenchClient":
        self._client = Client(self.url)
        await self._client.connect()
        self._nsi = await self._client.get_namespace_index(NS_URI)
        self._bench = await self._client.nodes.objects.get_child_from_string(
            f"{self._nsi}:Bench"
        )
        self._nodes = {
            name: await self._bench.get_child_from_string(f"{self._nsi}:{name}")
            for name in VARS
        }
        return self

    async def disconnect(self) -> None:
        if self._client is not None:
            await self._client.disconnect()
            self._client = None
            self._nodes = {}

    async def write(self, name: str, value: float) -> None:
        await self._nodes[name].write_value(float(value))

    async def read(self, name: str) -> float:
        return float(await self._nodes[name].read_value())

    def node(self, name: str) -> Any:
        return self._nodes[name]

    async def __aenter__(self) -> "BenchClient":
        return await self.connect()

    async def __aexit__(self, *exc: Any) -> None:
        await self.disconnect()
