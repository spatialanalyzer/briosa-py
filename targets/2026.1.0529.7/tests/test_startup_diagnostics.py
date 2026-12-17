"""Startup diagnostics and an opt-in packaged server control-plane check."""

from __future__ import annotations

import asyncio
import gc
import json
import os
import subprocess
import sys
from collections.abc import AsyncIterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import grpc
import pytest
from facade_support import FakeRpcError, RecordingTransport
from test_server_discovery import candidate, install

import briosa as b
from briosa import installation_discovery as discovery
from briosa.client import _SubprocessServer
from briosa.installation_models import Scope
from briosa.transport import map_rpc_error


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("APPLICATION_NOT_FOUND", b.SpatialAnalyzerApplicationState.NOT_RUNNING),
        ("APPLICATION_AMBIGUOUS", b.SpatialAnalyzerApplicationState.AMBIGUOUS),
    ],
)
def test_application_error_uses_the_reported_kind_instead_of_cached_state(
    kind: str, expected: b.SpatialAnalyzerApplicationState
) -> None:
    detail = b.lifecycle_pb2.SpatialAnalyzerSdkLifecycleError(
        rpc="ConnectToSpatialAnalyzer",
        kind=getattr(
            b.lifecycle_pb2, f"SPATIAL_ANALYZER_SDK_LIFECYCLE_FAILURE_KIND_{kind}"
        ),
        diagnostic_code="application-unavailable",
        recovery_guidance=b.lifecycle_pb2.LIFECYCLE_RECOVERY_GUIDANCE_CORRECT_ENVIRONMENT,
    )
    failure = FakeRpcError(
        grpc.StatusCode.FAILED_PRECONDITION,
        (
            (
                "briosa-spatial-analyzer-sdk-lifecycle-error-bin",
                detail.SerializeToString(),
            ),
        ),
    )
    cached = b.SpatialAnalyzerLifecycleState(
        8,
        b.SpatialAnalyzerApplicationState.RUNNING,
        b.SpatialAnalyzerOwnership.SERVER_LAUNCHED,
        3,
        "previous-state",
    )
    error = map_rpc_error(failure, cached)
    assert isinstance(error, b.BriosaSpatialAnalyzerError)
    assert error.kind.name == kind
    assert error.state == b.SpatialAnalyzerLifecycleState(
        0, expected, b.SpatialAnalyzerOwnership.NONE, None, None
    )


@pytest.mark.skipif(os.name != "nt", reason="Windows installation discovery")
@pytest.mark.parametrize(
    ("entries", "aggregate"),
    [
        ((), "server-distribution-not-found"),
        (("invalid",), "server-installation-invalid"),
        (("unprotected", "unprotected"), "server-installation-unprotected"),
        (("unprotected", "invalid"), "server-installation-invalid"),
        (("unprotected", "protected"), None),
    ],
)
def test_elevated_machine_discovery_accounts_for_each_exclusion(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    entries: tuple[str, ...],
    aggregate: str | None,
) -> None:
    monkeypatch.setenv("PROGRAMDATA", str(tmp_path))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "user"))
    monkeypatch.setattr(discovery, "_elevated", lambda: True)
    monkeypatch.setattr(discovery, "_registrations", lambda *_: [])
    products = tmp_path / "Briosa/Packages/products"
    policies: dict[Path, str] = {}
    for index, policy in enumerate(entries):
        path = products / str(index) / "payload/Briosa.Server.exe"
        path.parent.mkdir(parents=True)
        policies[path] = policy

    def read(path: Path, scope: Scope) -> b.BriosaInstallation:
        assert scope == "machine"
        if policies[path] == "invalid":
            raise ValueError("broken receipt")
        return replace(
            candidate(path.parent.parent.name, "0.14.0", 1),
            executable_path=path,
            scope=scope,
        )

    monkeypatch.setattr(discovery, "read_installation", read)
    monkeypatch.setattr(
        discovery, "_protected", lambda path: policies[path] == "protected"
    )
    report = b.discover_installations()
    assert sorted((item.path, item.code) for item in report.diagnostics) == sorted(
        (str(path), "server-installation-" + policy)
        for path, policy in policies.items()
        if policy != "protected"
    )
    assert report.diagnostic_code == aggregate
    if aggregate is None:
        assert report.selected is not None
        assert policies[report.selected.executable_path] == "protected"
    else:
        assert report.selected is None
        with pytest.raises(b.BriosaStartupError) as raised:
            b.resolve_installation()
        assert raised.value.diagnostic_code == aggregate


@pytest.mark.skipif(os.name != "nt", reason="Windows installation discovery")
def test_path_pin_refusal_explains_how_to_pin_a_store_installation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = (
        tmp_path / "private" / "products" / "release" / "payload" / "Briosa.Server.exe"
    )

    def read(executable: Path, scope: Scope) -> b.BriosaInstallation:
        assert scope == "portable"
        return replace(
            candidate("example", "0.14.0", 1), executable_path=executable, scope=scope
        )

    monkeypatch.setattr(discovery, "read_installation", read)
    pinned = b.BriosaServerSelection(executable_path=path, allowed_scopes=("machine",))
    with pytest.raises(b.BriosaStartupError) as raised:
        b.resolve_installation(pinned)
    assert raised.value.diagnostic_code == "server-installation-incompatible"
    assert str(tmp_path) not in str(raised.value)
    for term in ("executable_path", "portable", "allowed_scopes", "installation_id"):
        assert term in str(raised.value)
    assert (
        b.resolve_installation(replace(pinned, allowed_scopes=("portable",))).scope
        == "portable"
    )


@pytest.mark.skipif(os.name != "nt", reason="Windows installation discovery")
def test_elevated_inventory_excludes_the_installer_and_collapses_registration_aliases(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("PROGRAMDATA", str(tmp_path))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "user"))
    monkeypatch.setattr(discovery, "_elevated", lambda: True)
    monkeypatch.setattr(discovery, "_registrations", lambda *_: [])
    monkeypatch.setattr(discovery, "_protected", lambda _: False)
    root = tmp_path / "Briosa/Packages"
    installer = root / "products/manager"
    payload = installer / "payload"
    payload.mkdir(parents=True)
    (payload / "Briosa.Installer.exe").write_bytes(b"inert")
    (installer / "receipt.json").write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "package": {
                    "id": installer.name,
                    "component": "installer",
                    "version": "0.4.1",
                    "runtimeIdentifier": "win-x64",
                },
                "files": {"Briosa.Installer.exe": "a" * 64},
            }
        )
    )
    alone = b.discover_installations()
    assert not alone.diagnostics
    assert alone.diagnostic_code == "server-distribution-not-found"

    server = install(root)
    mixed = b.discover_installations()
    assert mixed.diagnostic_code == "server-installation-unprotected"
    assert len(mixed.diagnostics) == 1

    registered = discovery.read_installation(server, "machine")
    hint = {
        "installationId": registered.installation_id,
        "serverVersion": registered.version,
        "spatialAnalyzerTarget": registered.spatial_analyzer_target,
        "runtimeIdentifier": registered.runtime_identifier,
        "packageId": server.parent.parent.name,
    }
    alias = tmp_path / "BRIOSA/Packages/products" / server.parent.parent.name
    monkeypatch.setattr(
        discovery, "_registrations", lambda *_: [(alias, "machine", hint)]
    )
    report = b.discover_installations()
    assert report.diagnostic_code == "server-installation-unprotected"
    assert len(report.diagnostics) == 1
    server.unlink()
    assert b.discover_installations().diagnostic_code == "server-installation-invalid"


def control_only(**options: Any) -> b.BriosaStartOptions:
    return b.BriosaStartOptions(
        start_spatial_analyzer_sdk=False,
        launch_spatial_analyzer=False,
        connect_to_spatial_analyzer=False,
        **options,
    )


@pytest.mark.parametrize(
    ("code", "diagnostic"),
    [
        (2, "server-configuration-invalid"),
        (3, "server-endpoint-bind-failed"),
        (0, "server-process-exited"),
        (17, "server-process-exited"),
    ],
)
async def test_owned_process_exit_is_classified_without_echoing_values(
    code: int, diagnostic: str
) -> None:
    class ExitingLauncher:
        async def launch(self, *args: Any, **kwargs: Any) -> _SubprocessServer:
            child = await asyncio.create_subprocess_exec(
                sys.executable,
                "-c",
                f"raise SystemExit({code})",
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            await child.wait()
            return _SubprocessServer(
                child, "in-memory", candidate("private", "0.14.0", 1)
            )

    client = b.BriosaClient(
        _server_launcher=ExitingLauncher(),
        _transport_factory=lambda _: RecordingTransport(),
    )
    try:
        with pytest.raises(b.BriosaStartupError) as raised:
            await client.start(control_only())
        assert raised.value.diagnostic_code == diagnostic
        assert str(raised.value) == f"Briosa startup failed ({diagnostic})."
    finally:
        await client.aclose()


@pytest.fixture
async def release_closed_channels() -> AsyncIterator[None]:
    yield
    # A failed startup can retain the closed channel via an exception traceback.
    # Release it while its own event loop can still receive gRPC callbacks.
    gc.collect()


@pytest.mark.usefixtures("release_closed_channels")
@pytest.mark.parametrize("exit_code", [2, 3, None])
async def test_silent_endpoint_does_not_mask_owned_process_exit(
    exit_code: int | None,
) -> None:
    connected = asyncio.Event()
    writers: list[asyncio.StreamWriter] = []

    def accept(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        writers.append(writer)
        connected.set()

    listener = await asyncio.start_server(accept, "127.0.0.1", 0)
    port = listener.sockets[0].getsockname()[1]
    child = await asyncio.create_subprocess_exec(
        sys.executable,
        "-c",
        "import sys; sys.stdin.read(1); sys.exit(int(sys.argv[1]))",
        str(exit_code or 0),
        stdin=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    owned = _SubprocessServer(
        child, f"127.0.0.1:{port}", candidate("private", "0.14.0", 1)
    )

    class Launcher:
        async def launch(self, *args: Any, **kwargs: Any) -> _SubprocessServer:
            return owned

    client = b.BriosaClient(_server_launcher=Launcher())
    try:
        start = asyncio.create_task(
            client.start(control_only(startup_timeout=1 if exit_code is None else 5))
        )
        await asyncio.wait_for(connected.wait(), 4)
        if exit_code is not None:
            assert child.stdin is not None
            child.stdin.write(b"x")
            await child.stdin.drain()
        with pytest.raises(b.BriosaStartupError) as raised:
            await start
        assert (
            raised.value.diagnostic_code
            == {
                2: "server-configuration-invalid",
                3: "server-endpoint-bind-failed",
                None: "startup-timeout",
            }[exit_code]
        )
        assert owned.has_exited
    finally:
        await client.aclose()
        await owned.close()
        listener.close()
        for writer in writers:
            writer.close()
        await asyncio.wait_for(listener.wait_closed(), 5)


@pytest.mark.parametrize("success", [True, False])
async def test_discovery_answer_after_owned_process_exit_cannot_establish_startup(
    success: bool,
) -> None:
    transport = RecordingTransport()
    info = transport.server_info()
    child = await asyncio.create_subprocess_exec(
        sys.executable,
        "-c",
        "import sys; sys.stdin.read(1); sys.exit(3)",
        stdin=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
    )
    owned = _SubprocessServer(
        child,
        "in-memory",
        replace(
            candidate(
                "private", info.version.briosa_version, info.compatibility.revision
            ),
            source_revision=info.version.source_revision,
        ),
    )

    class Launcher:
        async def launch(self, *args: Any, **kwargs: Any) -> _SubprocessServer:
            return owned

    class CompetingServer(RecordingTransport):
        async def get_server_snapshot(self, timeout: float | None = None) -> Any:
            assert child.stdin is not None
            child.stdin.write(b"x")
            await child.stdin.drain()
            await child.wait()
            if not success:
                raise FakeRpcError(grpc.StatusCode.UNIMPLEMENTED, ())
            return await super().get_server_snapshot(timeout)

    client = b.BriosaClient(
        _server_launcher=Launcher(), _transport_factory=lambda _: CompetingServer()
    )
    try:
        with pytest.raises(b.BriosaStartupError, match="server-endpoint-bind-failed"):
            await client.start(control_only(startup_timeout=5))
    finally:
        await client.aclose()
        await owned.close()


@pytest.mark.skipif(
    not os.environ.get("BRIOSA_TEST_SERVER_EXE"), reason="opt-in packaged server"
)
@pytest.mark.usefixtures("release_closed_channels")
@pytest.mark.parametrize(("total", "accepted"), [(200, False), (1000, True)])
async def test_lone_file_limit_uses_the_owned_servers_effective_total(
    total: int, accepted: bool, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("Briosa__Logging__File__MaxTotalSizeMiB", str(total))
    monkeypatch.setenv("Briosa__Desktop__Mode", "Disabled")
    monkeypatch.setenv("Briosa__Telemetry__Enabled", "false")
    executable = Path(os.environ["BRIOSA_TEST_SERVER_EXE"])
    options = control_only(
        server_selection=b.BriosaServerSelection(
            executable_path=executable,
            allow_prerelease=True,
            spatial_analyzer_executable_path=tmp_path / "Spatial Analyzer64.exe",
        ),
        logging=b.BriosaLoggingOptions(
            max_file_size_mib=500, file_directory=str(tmp_path), console_enabled=False
        ),
        startup_timeout=30,
    )
    client = b.BriosaClient()
    try:
        if accepted:
            await client.start(options)
            assert not (await client.get_server_snapshot(timeout=5)).ready_for_mp
        else:
            with pytest.raises(b.BriosaStartupError) as raised:
                await client.start(options)
            assert raised.value.diagnostic_code == "server-configuration-invalid"
    finally:
        await client.aclose()
