from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from briosa import (
    BriosaCompatibilityError,
    BriosaInstallation,
    BriosaServerSelection,
    discover_installations,
    discovery_pb2,
    version_coordinates_pb2,
)
from briosa._installation_policy import (
    LEGACY_REVISION,
    LEGACY_VERSION,
    select_installation,
)
from briosa.installation_discovery import read_installation
from briosa.protocol_identity import SPATIAL_ANALYZER_TARGET
from briosa.transport import _validate_compatibility, validate_installation


def test_shared_selection_vectors() -> None:
    data = json.loads(
        (Path(__file__).parent / "fixtures/selection-cases.json").read_text()
    )
    names = {
        "executablePath": "executable_path",
        "allowPrerelease": "allow_prerelease",
        "version": "version",
        "installationId": "installation_id",
        "minimumVersion": "minimum_version",
        "maximumVersionExclusive": "maximum_version_exclusive",
        "excludedVersions": "excluded_versions",
        "allowedScopes": "allowed_scopes",
    }
    for case in data["cases"]:
        options = BriosaServerSelection(
            **{names[k]: v for k, v in case["options"].items()}
        )
        candidates = tuple(
            BriosaInstallation(
                c["id"],
                Path(c["path"]),
                c["version"],
                c["sourceRevision"],
                c["target"],
                c["rid"],
                c["major"],
                c["revision"],
                c["manifestSha256"],
                c["scope"],
            )
            for c in case["candidates"]
        )
        selected, code = select_installation(
            candidates,
            options,
            case["target"],
            case["requiredMajor"],
            case["minimumRevision"],
        )
        assert (selected.installation_id if selected else None) == case["selectedId"], (
            case["name"]
        )
        assert code == case.get("error"), case["name"]


def install(root: Path) -> Path:
    identity = f"briosa-0.7.0-sa-{SPATIAL_ANALYZER_TARGET}-win-x64"
    product = root / "products" / identity
    payload = product / "payload"
    payload.mkdir(parents=True)
    manifest = json.dumps(
        {
            "schemaVersion": 3,
            "artifactName": identity,
            "briosaVersion": "0.7.0",
            "sourceRevision": "a" * 40,
            "spatialAnalyzerTarget": SPATIAL_ANALYZER_TARGET,
            "runtimeIdentifier": "win-x64",
            "protocolPackage": "briosa",
            "spatialAnalyzerBundled": False,
            "compatibility": {"major": 1, "revision": 0},
        }
    ).encode()
    (payload / "manifest.json").write_bytes(manifest)
    for name in ("Briosa.Server.exe", "Briosa.Worker.exe"):
        (payload / name).write_text("inert")
    (product / "receipt.json").write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "package": {
                    "id": identity,
                    "component": "server",
                    "version": "0.7.0",
                    "spatialAnalyzerTarget": SPATIAL_ANALYZER_TARGET,
                    "runtimeIdentifier": "win-x64",
                },
                "files": {
                    "manifest.json": hashlib.sha256(manifest).hexdigest(),
                    "Briosa.Server.exe": "a" * 64,
                    "Briosa.Worker.exe": "a" * 64,
                },
            }
        )
    )
    return payload / "Briosa.Server.exe"


def test_receipt_manifest_identity_is_verified(tmp_path: Path) -> None:
    path = install(tmp_path)
    assert read_installation(path, "user").version == "0.7.0"
    manifest = path.parent / "manifest.json"
    value = json.loads(manifest.read_text())
    value["sourceRevision"] = "b" * 40
    manifest.write_text(json.dumps(value))
    with pytest.raises(ValueError, match="file evidence"):
        read_installation(path, "user")


def test_missing_worker_is_not_a_distribution(tmp_path: Path) -> None:
    path = install(tmp_path)
    (path.parent / "Briosa.Worker.exe").unlink()
    with pytest.raises(FileNotFoundError):
        read_installation(path, "user")


def test_invalid_explicit_selection_never_falls_back(tmp_path: Path) -> None:
    report = discover_installations(
        BriosaServerSelection(executable_path=tmp_path / "missing/Briosa.Server.exe")
    )
    assert report.selected is None
    assert report.diagnostic_code in (
        "server-installation-invalid",
        "server-platform-unsupported",
    )


def snapshot() -> tuple[Any, Any]:
    return (
        discovery_pb2.GetServerInfoResponse(
            version=version_coordinates_pb2.VersionCoordinates(
                briosa_version="0.14.0",
                source_revision="a" * 40,
                protocol_package="briosa",
                spatial_analyzer_target=SPATIAL_ANALYZER_TARGET,
            ),
            compatibility=discovery_pb2.CompatibilityContract(major=4, revision=1),
            target_isolation_mode=discovery_pb2.TARGET_ISOLATION_MODE_SINGLE_TENANT,
        ),
        discovery_pb2.ListCapabilitiesResponse(
            protocol_package="briosa",
            spatial_analyzer_target=SPATIAL_ANALYZER_TARGET,
        ),
    )


def test_contract_compatibility_and_selected_identity_are_separate() -> None:
    server, capabilities = snapshot()
    _validate_compatibility(server, capabilities)
    installation = BriosaInstallation(
        "id",
        Path("path"),
        "0.14.0",
        "a" * 40,
        SPATIAL_ANALYZER_TARGET,
        "win-x64",
        4,
        1,
        "hash",
        "user",
    )
    validate_installation(server, installation)
    server.version.source_revision = "b" * 40
    _validate_compatibility(server, capabilities)
    with pytest.raises(BriosaCompatibilityError):
        validate_installation(server, installation)
    for previous_major in (1, 2, 3):
        server.compatibility.major = previous_major
        with pytest.raises(BriosaCompatibilityError):
            _validate_compatibility(server, capabilities)


def test_missing_contract_is_rejected_including_legacy_build() -> None:
    server, capabilities = snapshot()
    server.ClearField("compatibility")
    with pytest.raises(BriosaCompatibilityError):
        _validate_compatibility(server, capabilities)
    server.version.briosa_version = LEGACY_VERSION
    server.version.source_revision = LEGACY_REVISION
    with pytest.raises(BriosaCompatibilityError, match="server-contract-incompatible"):
        _validate_compatibility(server, capabilities)
    server.version.source_revision = "a" * 40
    with pytest.raises(BriosaCompatibilityError):
        _validate_compatibility(server, capabilities)


def candidate(
    identifier: str, version: str, revision: int, major: int = 4
) -> BriosaInstallation:
    return BriosaInstallation(
        identifier,
        Path(f"C:/Briosa/{identifier}/Briosa.Server.exe"),
        version,
        "a" * 40,
        SPATIAL_ANALYZER_TARGET,
        "win-x64",
        major,
        revision,
        "b" * 64,
        "user",
    )


@pytest.mark.parametrize(("version", "revision"), [("0.14.0", 1), ("0.14.1", 2)])
def test_selection_accepts_revision_one_and_later(version: str, revision: int) -> None:
    only = candidate("only", version, revision)
    assert select_installation((only,), BriosaServerSelection()) == (only, None)


def test_revision_zero_fails_selection_and_live_discovery() -> None:
    old = candidate("old", "0.14.0-dev.2", 0)
    current = candidate("current", "0.14.0-dev.3", 1)
    for options in (
        BriosaServerSelection(allow_prerelease=True),
        BriosaServerSelection(allow_prerelease=True, version=old.version),
        BriosaServerSelection(allow_prerelease=True, installation_id="old"),
        BriosaServerSelection(
            allow_prerelease=True, executable_path=old.executable_path
        ),
    ):
        assert select_installation((old,), options) == (
            None,
            "server-installation-incompatible",
        )
    assert select_installation(
        (old, current), BriosaServerSelection(allow_prerelease=True)
    ) == (current, None)
    server, capabilities = snapshot()
    server.version.briosa_version = old.version
    server.compatibility.revision = 0
    with pytest.raises(BriosaCompatibilityError, match="server-contract-incompatible"):
        _validate_compatibility(server, capabilities)


@pytest.mark.parametrize(
    ("version", "revision"), [("0.10.0", 0), ("0.10.1", 1), ("0.13.1", 3)]
)
def test_previous_major_fails_selection_and_live_discovery(
    version: str, revision: int
) -> None:
    previous = candidate("previous", version, revision, major=3)
    current = candidate("current", "0.14.0", 1)
    choices = (previous, current)
    assert select_installation(choices, BriosaServerSelection()) == (current, None)
    assert select_installation(choices, BriosaServerSelection(version=version)) == (
        None,
        "server-installation-incompatible",
    )
    server, capabilities = snapshot()
    server.version.briosa_version = version
    server.compatibility.major = 3
    server.compatibility.revision = revision
    with pytest.raises(BriosaCompatibilityError, match="server-contract-incompatible"):
        _validate_compatibility(server, capabilities)


def test_readme_version_pin_selects_the_stable_server() -> None:
    stable = candidate("stable", "0.14.0", 1)
    prerelease = candidate("preview", "0.14.0-dev.3", 1)
    newer = candidate("newer", "0.14.1", 1)
    selection = BriosaServerSelection(version="0.14.0")
    assert select_installation((prerelease, newer, stable), selection) == (stable, None)
    assert select_installation((prerelease, newer), selection) == (
        None,
        "server-installation-incompatible",
    )


def test_selection_keeps_choosing_by_version_across_revisions() -> None:
    older = candidate("older", "0.14.0", 1)
    newer = candidate("newer", "0.14.1", 2)
    assert select_installation((older, newer), BriosaServerSelection()) == (
        newer,
        None,
    )
    assert select_installation(
        (older, newer), BriosaServerSelection(maximum_version_exclusive="0.14.1")
    ) == (older, None)


@pytest.mark.parametrize(("version", "revision"), [("0.14.0", 1), ("0.14.1", 2)])
def test_live_discovery_accepts_revision_one_and_later_and_matches_the_manifest(
    version: str, revision: int
) -> None:
    server, capabilities = snapshot()
    server.version.briosa_version = version
    server.compatibility.revision = revision
    _validate_compatibility(server, capabilities)
    selected = candidate("selected", version, revision)
    validate_installation(server, selected)
    # A live revision that differs from the selected manifest is still rejected.
    other = candidate("selected", version, 3 - revision)
    with pytest.raises(
        BriosaCompatibilityError, match="server-installation-identity-mismatch"
    ):
        validate_installation(server, other)
