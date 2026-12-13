"""Startup diagnostics and an opt-in packaged server control-plane check."""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any

import grpc
import pytest
from facade_support import FakeRpcError, RecordingTransport
from test_server_discovery import candidate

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
            candidate(path.parent.parent.name, "0.13.0", 3),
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
            candidate("example", "0.13.0", 3), executable_path=executable, scope=scope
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
                child, "in-memory", candidate("private", "0.13.0", 3)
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


@pytest.mark.skipif(
    not os.environ.get("BRIOSA_TEST_SERVER_EXE"), reason="opt-in packaged server"
)
@pytest.mark.parametrize(("total", "accepted"), [(200, False), (1000, True)])
async def test_lone_file_limit_uses_the_owned_servers_effective_total(
    total: int, accepted: bool, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("Briosa__Logging__File__MaxTotalSizeMiB", str(total))
    monkeypatch.setenv("Briosa__Desktop__Mode", "Disabled")
    monkeypatch.setenv("Briosa__Telemetry__Enabled", "false")
    executable = Path(os.environ["BRIOSA_TEST_SERVER_EXE"])
    options = control_only(
        server_selection=b.BriosaServerSelection(executable_path=executable),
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
