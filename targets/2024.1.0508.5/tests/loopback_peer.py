"""A portable Briosa gRPC server for tests, with hand-encoded item references.

The public client, its production transport and the generated stubs run
unchanged. Only the owned server process is replaced. The peer records raw
request bytes and returns raw replies, so the expectations don't depend on the
client's own mapping.
"""

from __future__ import annotations

import gc
from collections.abc import AsyncIterator
from typing import Any, cast

import grpc
import pytest_asyncio
from facade_support import RecordingTransport, populated

from briosa import BriosaClient, discovery_pb2
from briosa import operation_outcomes_pb2 as outcomes
from briosa.operation_protocol import operation_method, response_type


def delimited(tag: int, body: bytes) -> bytes:
    """Encode a short length-delimited field without the generated classes."""
    assert tag < 16 and len(body) < 128
    return bytes([tag << 3 | 2, len(body)]) + body


def reference(collection: str | None, name: str | None, kind: int | None) -> bytes:
    """Both reference messages use tags 1 and 2 for names and 3 for the type."""
    wire = b""
    if collection is not None:
        wire += delimited(1, collection.encode())
    if name is not None:
        wire += delimited(2, name.encode())
    if kind is not None:
        wire += b"\x18" + (bytes([kind]) if kind < 128 else b"\x97\x06")
    return wire


CONTROL_SERVICES = {
    "briosa.DiscoveryService",
    "briosa.SpatialAnalyzerLifecycle",
    "briosa.SpatialAnalyzerSdkLifecycle",
}
FAILURE_STATUS = {
    outcomes.EXECUTION_DISPOSITION_NOT_STARTED: grpc.StatusCode.INVALID_ARGUMENT,
    outcomes.EXECUTION_DISPOSITION_STARTED_OUTCOME_UNKNOWN: (
        grpc.StatusCode.UNAVAILABLE
    ),
    outcomes.EXECUTION_DISPOSITION_COMPLETED: grpc.StatusCode.DATA_LOSS,
}
Reply = bytes | outcomes.OperationError


class Peer(grpc.GenericRpcHandler):  # type: ignore[type-arg]
    """A portable Briosa server that records every call it receives."""

    has_exited = False

    def __init__(self) -> None:
        self.revision = 1
        self.calls: list[tuple[str, bytes]] = []
        self.replies: dict[str, list[Reply]] = {}
        self._state = RecordingTransport()
        self._server = grpc.aio.server()
        self._server.add_generic_rpc_handlers((self,))
        port = self._server.add_insecure_port("127.0.0.1:0")
        self.target = f"127.0.0.1:{port}"

    async def open(self) -> None:
        await self._server.start()

    async def close(self) -> None:
        await self._server.stop(None)

    async def launch(self, *_: object, **__: object) -> Peer:
        return self

    def mp_requests(self, rpc: str | None = None) -> list[bytes]:
        """Return the recorded MP requests, leaving out startup and lifecycle."""
        return [
            wire
            for path, wire in self.calls
            if path.split("/")[1] not in CONTROL_SERVICES
            and rpc in (None, path.split("/")[2])
        ]

    def service(self, details: Any) -> Any:
        path: str = details.method

        async def answer(request: bytes, context: Any) -> bytes:
            self.calls.append((path, request))
            return await self._answer(path, context)

        return grpc.unary_unary_rpc_method_handler(answer)

    async def _answer(self, path: str, context: Any) -> bytes:
        _, service, rpc = path.split("/")
        if service == "briosa.DiscoveryService":
            if rpc == "GetServerInfo":
                info = self._state.server_info()
                info.compatibility.CopyFrom(
                    discovery_pb2.CompatibilityContract(major=4, revision=self.revision)
                )
                return info.SerializeToString()
            return (await self._state.list_capabilities()).SerializeToString()
        reply_type = cast(Any, response_type(operation_method(service, rpc)))
        if service == "briosa.SpatialAnalyzerLifecycle":
            application = self._state._application_state()
            return cast(bytes, reply_type(state=application).SerializeToString())
        if service == "briosa.SpatialAnalyzerSdkLifecycle":
            sdk = self._state._sdk_state()
            return cast(bytes, reply_type(state=sdk).SerializeToString())
        queued = self.replies.get(rpc)
        if not queued:
            return populated(reply_type).SerializeToString()
        reply = queued.pop(0)
        if isinstance(reply, bytes):
            return reply
        await context.abort(
            FAILURE_STATUS[reply.execution_disposition],
            trailing_metadata=(
                ("briosa-operation-error-bin", reply.SerializeToString()),
            ),
        )
        raise AssertionError("abort returned")


@pytest_asyncio.fixture
async def peer() -> AsyncIterator[Peer]:
    server = Peer()
    await server.open()
    try:
        yield server
    finally:
        await server.close()
        # Release a channel that a failed startup kept in its traceback while
        # this event loop can still receive gRPC callbacks.
        gc.collect()


@pytest_asyncio.fixture
async def client(peer: Peer) -> AsyncIterator[BriosaClient]:
    briosa = BriosaClient(_server_launcher=cast(Any, peer))
    await briosa.start()
    try:
        yield briosa
    finally:
        await briosa.aclose()
