"""Ownership and deadlines across public lifecycle calls."""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from facade_support import ReadyLauncher, RecordingTransport
from test_client import application_lifecycle_failure
from virtual_clock import VirtualClockLoop, run_virtual

from briosa import (
    BriosaClient,
    BriosaLifecycleError,
    BriosaSpatialAnalyzerError,
    BriosaStartOptions,
    BriosaTransportError,
    RpcStatusCode,
    SpatialAnalyzerSdkRecoveryMode,
    lifecycle_pb2,
)
from briosa.client import _SubprocessServer
from briosa.installation_models import BriosaInstallation


class InertLauncher:
    """Exercise the real process wrapper without a server or SDK."""

    def __init__(self, transport: RecordingTransport) -> None:
        self.info = transport.server_info()
        self.server: _SubprocessServer | None = None

    async def launch(self, *args: Any, **kwargs: Any) -> _SubprocessServer:
        version = self.info.version
        installation = BriosaInstallation(
            installation_id="example",
            executable_path=Path(sys.executable),
            version=version.briosa_version,
            source_revision=version.source_revision,
            spatial_analyzer_target=version.spatial_analyzer_target,
            runtime_identifier="win-x64",
            contract_major=self.info.compatibility.major,
            contract_revision=self.info.compatibility.revision,
            manifest_sha256="0" * 64,
            scope="portable",
        )
        process = await asyncio.create_subprocess_exec(
            sys.executable,
            "-c",
            "import time; time.sleep(120)",
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        self.server = _SubprocessServer(process, "in-memory", installation)
        return self.server


class FailedLaunch(RecordingTransport):
    def __init__(self, *, fail_close: bool = False, fail_stop: bool = False) -> None:
        super().__init__()
        self.fail_close = fail_close
        self.fail_stop = fail_stop
        self.closed = False
        self.stopped: list[int] = []

    async def launch_application(self, *args: Any, **kwargs: Any) -> Any:
        raise application_lifecycle_failure()

    async def stop_sdk(
        self, expected_generation: int, timeout: float | None = None
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState:
        self.stopped.append(expected_generation)
        if self.fail_stop:
            raise BriosaTransportError(
                RpcStatusCode.UNAVAILABLE, "transport-unavailable"
            )
        return self._sdk_state()

    async def close(self) -> None:
        self.closed = True
        if self.fail_close:
            raise OSError("private detail")


@pytest.mark.parametrize(
    ("fail_close", "fail_stop"), [(False, False), (True, False), (True, True)]
)
async def test_failed_entry_releases_the_owned_process_before_propagation(
    fail_close: bool,
    fail_stop: bool,
) -> None:
    transport = FailedLaunch(fail_close=fail_close, fail_stop=fail_stop)
    launcher = InertLauncher(transport)
    try:
        with pytest.raises(BriosaSpatialAnalyzerError) as raised:
            async with BriosaClient(
                _server_launcher=launcher, _transport_factory=lambda _: transport
            ):
                pytest.fail("entered after failed launch")
        assert raised.value.diagnostic_code == "sa-launch-failed"
        assert launcher.server is not None and launcher.server.has_exited
        assert transport.closed
        assert transport.stopped == [1]
        notes = getattr(raised.value, "__notes__", [])
        assert len(notes) == int(fail_close) + int(fail_stop)
        assert all("private detail" not in note for note in notes)
    finally:
        if launcher.server is not None:
            await launcher.server.close()


async def test_cancelled_entry_still_closes_after_the_pending_start_fails() -> None:
    entered = asyncio.Event()
    release = asyncio.Event()

    class PendingLaunch(FailedLaunch):
        async def launch_application(self, *args: Any, **kwargs: Any) -> Any:
            entered.set()
            await release.wait()
            raise OSError("startup interrupted")

    transport = PendingLaunch()
    client = BriosaClient(
        _server_launcher=ReadyLauncher(), _transport_factory=lambda _: transport
    )
    entry = asyncio.create_task(client.__aenter__())
    try:
        await asyncio.wait_for(entered.wait(), 5)
        entry.cancel()
        await asyncio.sleep(0)
        release.set()
        with pytest.raises(asyncio.CancelledError):
            await entry
        assert transport.closed
        assert transport.stopped == [1]
    finally:
        release.set()
        await client.aclose()


async def test_explicit_failed_start_keeps_the_session_for_diagnosis() -> None:
    transport = FailedLaunch()
    client = BriosaClient(
        _server_launcher=ReadyLauncher(), _transport_factory=lambda _: transport
    )
    try:
        with pytest.raises(BriosaSpatialAnalyzerError):
            await client.start()
        assert not transport.closed
        state = await client.get_spatial_analyzer_sdk_state()
        assert state.sdk_generation == 1
    finally:
        await client.stop()
    assert transport.closed


class BlockedStop(RecordingTransport):
    def __init__(self) -> None:
        super().__init__()
        self.entered = asyncio.Event()
        self.release = asyncio.Event()
        self.stops = 0

    async def stop_sdk(
        self, expected_generation: int, timeout: float | None = None
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState:
        self.stops += 1
        self.entered.set()
        await self.release.wait()
        return self._sdk_state()


@pytest.mark.parametrize("cancel_waiter", [False, True])
async def test_final_close_joins_shared_cleanup_even_after_caller_cancellation(
    cancel_waiter: bool,
) -> None:
    transport = BlockedStop()
    launcher = InertLauncher(transport)
    client = BriosaClient(
        _server_launcher=launcher, _transport_factory=lambda _: transport
    )
    await client.start()
    first = asyncio.create_task(client.aclose())
    try:
        await asyncio.wait_for(transport.entered.wait(), 5)
        if cancel_waiter:
            first.cancel()
            with pytest.raises(asyncio.CancelledError):
                await first
        with pytest.raises(BriosaLifecycleError, match="client-finally-closed"):
            await client.start()
        second = asyncio.create_task(client.aclose())
        await asyncio.sleep(0)
        assert not second.done()
        assert launcher.server is not None and not launcher.server.has_exited
        transport.release.set()
        await second
        assert launcher.server.has_exited
        await client.aclose()
        assert transport.stops == 1
    finally:
        transport.release.set()
        await asyncio.gather(first, return_exceptions=True)
        await client.aclose()
        if launcher.server is not None:
            await launcher.server.close()


class DelayedState(RecordingTransport):
    def __init__(self, delay: float) -> None:
        super().__init__()
        self.delay = delay
        self.reads: list[float | None] = []
        self.transitions: list[tuple[str, int, float | None]] = []

    async def get_sdk_state(
        self, timeout: float | None = None, **kwargs: Any
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState:
        self.reads.append(timeout)
        await asyncio.sleep(self.delay)
        return self._sdk_state()

    async def stop_sdk(
        self, expected_generation: int, timeout: float | None = None
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState:
        self.transitions.append(("stop", expected_generation, timeout))
        return self._sdk_state()

    async def recover_sdk(
        self, expected_generation: int, timeout: float | None = None
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState:
        self.transitions.append(("recover", expected_generation, timeout))
        return self._sdk_state()


@pytest.mark.parametrize("action", ["stop", "recover"])
@pytest.mark.parametrize(
    ("delay", "budget"), [(2.0, 5.0), (5.0, 5.0), (8.0, 5.0), (2.0, None)]
)
def test_generation_read_and_transition_share_one_deadline(
    action: str, delay: float, budget: float | None
) -> None:
    async def exercise(loop: VirtualClockLoop) -> None:
        transport = DelayedState(delay)
        client = BriosaClient(
            _server_launcher=ReadyLauncher(), _transport_factory=lambda _: transport
        )
        await client.start(
            BriosaStartOptions(
                start_spatial_analyzer_sdk=False,
                launch_spatial_analyzer=False,
                connect_to_spatial_analyzer=False,
            )
        )

        async def transition() -> None:
            if action == "stop":
                await client.stop_spatial_analyzer_sdk(timeout=budget)
            else:
                await client.recover_spatial_analyzer_sdk(
                    SpatialAnalyzerSdkRecoveryMode.REPLACE_WITHOUT_REPLAY,
                    timeout=budget,
                )

        try:
            if budget is not None and delay >= budget:
                with pytest.raises(BriosaTransportError) as caught:
                    await transition()
                assert caught.value.status_code is RpcStatusCode.DEADLINE_EXCEEDED
                assert caught.value.diagnostic_code == "transport-deadline-exceeded"
                assert not transport.transitions
            else:
                await transition()
                remaining = None if budget is None else budget - delay
                assert transport.transitions == [(action, 1, remaining)]
            assert transport.reads == [budget]
        finally:
            await client.aclose()

    run_virtual(exercise, now=100.0)
