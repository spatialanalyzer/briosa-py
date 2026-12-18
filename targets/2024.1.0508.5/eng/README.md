# Engineering workflows

`import_protocol_artifact.py` verifies one schema-3 Briosa protocol ZIP and its
adjacent checksum. `--update` regenerates the direct `src/briosa/*_pb2.py`,
`.pyi`, and `*_pb2_grpc.py` transport files plus the exact identity and lock.
Verification mode regenerates in a temporary directory and fails on identity,
toolchain, file-list, or generated-byte drift.

```powershell
./.venv/Scripts/python eng/import_protocol_artifact.py `
  C:\path\to\briosa-protocol-0.14.0-dev.4-sa-2024.1.0508.5.zip `
  --update --source-channel source_commit_bootstrap
```

Generated transport modules are private implementation details. Handwritten
public dataclasses, enums, lifecycle orchestration, and exceptions live beside
them but never expose a generated value.

`Test-Conformance.ps1` verifies the immutable package named by
`conformance.lock.json`, then runs the shared Briosa scenario runner against the
public-API-only `tools/client_conformance.py` fixture. The package supplies the
real Briosa server plus a portable fake SDK/application host, so lifecycle,
compatibility, capability, failure, interruption, worker-loss, recovery, and
cleanup behavior can run in ordinary Windows CI without SpatialAnalyzer or a
license.


Run all commands from this exact-target directory. `Test-Conformance.ps1` runs
headlessly with `Briosa__Desktop__Mode=Disabled` for its child processes and restores
the caller's prior value. When the packaged runner accepts `-OptionalScenario`
(Server 0.10.1 and later) and its contract lists `large-result`, the script
requests that optional scenario, except on the rejection path, and records the
requested optional IDs in the evidence under `scenarios` and `optionalScenarios`.
The fixture reports the UTF-8 length and SHA-256 of the large working directory
it received, never the value. Set `BRIOSA_CONFORMANCE_DIAGNOSTICS_DIRECTORY` to
keep a failed scenario's diagnostics; the Server 0.9.2 runner ignores it. The package consumer check installs the actual local
package and validates the stable public namespace/import without launching SA.

`tests/test_server_discovery.py` covers the shared Installer discovery contract
using isolated user and machine stores. These portable tests do not launch SA.

The importer also copies the server-owned installation selection fixtures.
Runtime compatibility is independent of the generation artifact build.
`Test-Conformance.ps1 -LockPath <lock> -EvidencePath <new-report.json>` runs
another exact, hash-verified server fixture and retains portable evidence.
For Client 0.7.0, pass `-ExpectIncompatible` for the default lock (Server
0.9.2), `published-server-conformance.lock.json` (Server 0.10.0) and
`previous-conformance.lock.json` (Server 0.13.1). Each must fail at
installation selection before launch.

`Test-CurrentServerConformance.ps1` builds the server from the exact source
pinned in `protocol.lock.json` and writes its own conformance lock.
`Test-PackageCompatibility.ps1` tests the installed wheel against all four
servers. With `BRIOSA_CONFORMANCE_DIAGNOSTICS_DIRECTORY` set, each
server generation saves its diagnostics in its own subfolder.

The server's retained-client checks call `Test-PublishedClientConformance.ps1`.
Pass `-RequiredContractMajor` from the tested package's inventory entry.
For example, use `3` for a published 0.5.x package even when running it
from this checkout. Pass `-MinimumContractRevision` only for a package that
requires a later revision. Published packages up to 0.6.0 keep the default
revision 0. `Test-PackageCompatibility.ps1` supplies major `4` and minimum
revision `1` for the new local package. The published-client script verifies
the package digest and identity, creates an isolated consumer, and runs the
public-API fixture without referencing client runtime source. JSON evidence identifies local versus public
package origin and records fake-SDK validation separately from licensed SA work.
