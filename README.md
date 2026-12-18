# Briosa Python clients

[Documentation](https://briosa.dev/) | [API Reference](https://briosa.dev/api/python) | [First MP Command](https://briosa.dev/docs/getting-started/first-request)

Independent exact-target clients for the [Briosa SpatialAnalyzer bridge](https://github.com/spatialanalyzer/briosa).

| SpatialAnalyzer target | Product guide | Client version |
| --- | --- | --- |
| 2024.1.0508.5 | [SA 2024](targets/2024.1.0508.5/README.md) | 0.7.0 |
| 2026.1.0529.7 | [SA 2026](targets/2026.1.0529.7/README.md) | 0.7.0 |

## Client 0.7.0 and Server 0.14.0

Upgrade both ends of the connection for the same SpatialAnalyzer release.
Client 0.7.0 targets the corrected Server 0.14.0 build. The client
requires compatibility major 4, revision 1 or later, at installation
selection and live discovery. It rejects `0.14.0-dev.2`, which declares
revision 0, and every earlier server. Both packages pin the
`0.14.0-dev.4` protocol checkpoint from Briosa source `5f4016bb`.
Client 0.7.0 requires Python 3.10 or later.

Client 0.7.0 takes `CollectionItemName` for 95 inputs on 90 methods and
returns it from `construct_tcp_fixture`. Read
[Item references after Client 0.6.0](#item-references-after-client-060)
before you upgrade. When you upgrade from Client 0.5.3, also apply the
changes under [Client 0.6.0 and Server 0.14.0](#client-060-and-server-0140).

To test a local `0.14.0-dev.4` server, set `server_selection` in
`BriosaStartOptions` to
`BriosaServerSelection(version="0.14.0-dev.4", allow_prerelease=True)`.
The version selects that build. The opt-in alone allows other versions.

## Client 0.6.0 and Server 0.14.0

Client 0.6.0 was published for Server 0.14.0 at the `0.14.0-dev.2`
protocol checkpoint, which declares compatibility major 4, revision 0.
It accepts revision 0 and later within major 4 and rejects Server 0.13.1
and earlier. Its `CollectionObjectName` inputs cannot name an event, a TCP
fixture or another item type that `ObjectType` lacks. Use Client 0.7.0 for
those inputs. For Servers 0.10.0 through 0.13.1, use Client 0.5.3. Both
clients require Python 3.10 or later.

To test `0.14.0-dev.2` locally with Client 0.6.0, use
`BriosaServerSelection(version="0.14.0-dev.2", allow_prerelease=True)`.

Client 0.6.0 made these changes, and Client 0.7.0 keeps them.

- Supply all coordinates in `Vector`, both the collection name and numeric ID
  in `CollectionMachineId` and `CollectionInstrumentId`, all eleven fields in
  `FilterProximitySettings` and the scale in `WorldTransform`. Keep intended
  zeros and `False` explicit. Supply `scale_factor=1.0` for unit scale.
  Instrument and machine collection names must be nonblank. If the server
  rejects a name, check `failure.diagnostic_code` for
  `request-validation-failed`. Python's `OperationFailure` does not expose
  the field path or constraint from the raw gRPC response.
- `get_relationship_associated_data` stays strict by default. Use
  `allow_partial_results=True` only when your application can use the type
  and individual points without the other three lists. Check the retrieval
  rows. `None` marks an unavailable list and `()` a retrieved empty one.
- `RelationshipAssociatedData` and `PointsToPointsRelationshipAssociatedData`
  now declare the lists they already return. If you annotated these collections
  as tuples, use `list` or a read-only `Sequence` instead.
- `get_geom_relationship_criteria_name_list`,
  `get_objects_from_points_to_objects_map_point_list` and, for SA 2026,
  `filter_clouds_to_vector_groups_resolve_clouds` also declare the lists they
  already return, so the same annotation change applies.
- Check `failure.policy_denial` on `BriosaOperationError` for caller
  restrictions. The caller's profile and risk flag are separate from
  the server's own admission decisions.
- A refused call marked `NOT_STARTED` with `sdk-recovery-required` can carry
  `WORKER_REPLACEMENT` and `MAY_REPLAY`. Check the SDK lifecycle state and
  respect `OPERATOR_INTERVENTION_REQUIRED`. The lifecycle owner can request
  generation-checked recovery with `SpatialAnalyzerSdkRecoveryMode.REPLACE_WITHOUT_REPLAY`.
  Reconcile any earlier `STARTED_OUTCOME_UNKNOWN` separately. Recovery
  never retries the interrupted call.

## Item references after Client 0.6.0

The previous development checkpoint `0.14.0-dev.3` also advertises
revision 1 but contains only the four TCP fixture changes. A revision
check cannot tell it from the complete contract, so Client 0.7.0 does
not reject it. Use Server 0.14.0, the complete `0.14.0-dev.4` protocol
or a server built from the final revision 1 sources. Do not mix the two
checkpoints.

Client 0.7.0 uses `CollectionItemName` instead of
`CollectionObjectName` for dimensions, events, scale bars, reports, charts,
relationships, calibration appliance nodes and TCP fixtures. This changes 95
inputs on 90 methods and the result of `construct_tcp_fixture`. Method and
parameter names stay the same. A few related inputs stay objects.

Client 0.7.0 requires compatibility major 4, revision 1 or later, and rejects
Server `0.14.0-dev.2`. See the changed methods and migration steps for
[SA 2024](targets/2024.1.0508.5/README.md#item-references-after-client-060) and
[SA 2026](targets/2026.1.0529.7/README.md#item-references-after-client-060).

A TCP fixture can already exist when `construct_tcp_fixture` raises
`BriosaOperationError` or `BriosaProtocolError`. A server that cannot
retrieve the type, or cannot return a TCP fixture to Client 0.6.0 as an
object, reports the completed call in the operation error's `failure`.
Inspect the job without repeating the call, even after a rollback.
See the [2024](targets/2024.1.0508.5/README.md#tcp-fixtures) and
[2026](targets/2026.1.0529.7/README.md#tcp-fixtures) recovery guidance.

## Published clients

**Upgrade from 0.5.1 or earlier for the enum corrections.** Clients 0.5.0
and 0.5.1 could silently send a different choice for eight values, including
`ObjectType.SURFACE`. Versions 0.5.2 and 0.5.3 send each choice as specified.
Check prior results before repeating an operation.
Each product guide lists the affected values and the changes to optional
arguments under “New in 0.5.2”. Server 0.13.0 still requires all relationship
lists and, for the 2026 product, bounding points for geometry extraction.

**New in 0.5.3.** The client now watches the server it launches until it
accepts the replies to `GetServerInfo` and `ListCapabilities`. If it detects
an exit during these startup checks, the client reports
`server-configuration-invalid` for exit code 2,
`server-endpoint-bind-failed` for exit code 3 and `server-process-exited`
for other early exits. Python 0.5.2 could miss an exit while waiting for
another listener on the same port and report `startup-timeout` instead.

Server 0.13.0 uses exit code 2 for invalid logging or telemetry settings.
Server 0.13.1 uses exit code 3 for an endpoint bind failure
and accepts single-list relationship updates. With Server 0.13.0, Python
0.5.3 reports `server-process-exited` if it detects an exit caused by a
busy port during the startup checks.

The client checks an `executable_path` pin before applying `allowed_scopes`.
A missing executable gives `server-installation-invalid`. If an otherwise
valid pin is rejected because `allowed_scopes` excludes `portable`, the
error suggests `installation_id` for a store installation. Excluding a
scope alone produces no diagnostic during automatic installation discovery.
Elevated discovery now reports machine installations that fail the
protection check. The client skips the Installer's own product
when scanning a package store and derives application state from the SDK
lookup failure. See “New in 0.5.3” in each product guide for details.
The operations and their inputs are unchanged.

Choose the package for your exact SA installation. Clients 0.5.0 through 0.5.3 work
with Server 0.10.0, 0.10.1, 0.10.2, 0.11.0, 0.12.0, 0.13.0, and 0.13.1 for the same
exact SA release and do not work with Server 0.9.x and earlier; clients 0.4.x
and earlier do not work with Server 0.10.0 or later (published Client 0.4.0
rejects Server 0.13.0 before launch; use Client 0.4.0 with Server 0.9.x).
Client 0.5.0 was tested with Server 0.10.0. Client 0.5.1 was tested with Server
0.10.0 and with the Server 0.10.1 protocol checkpoint `0.10.1-dev.1`. The
[Server 0.13.0 release notes](https://github.com/spatialanalyzer/briosa/releases/tag/v0.13.0)
record the tests of clients 0.5.0 and 0.5.1 at that server release.

No client package changed when Server 0.11.0, 0.12.0 or 0.13.0
shipped. Server 0.13.0 (published 2026-12-08) leaves the
public protocol unchanged from Server 0.12.0. Server 0.13.0 adds
`Briosa.Cli.exe` to the SpatialAnalyzer 2024.1.0508.5 Windows package. Tests of
the 2024 CLI used both a fake server and the packaged Briosa Server with a fake
worker and a simulated SpatialAnalyzer application. Licensed CLI testing on that
target is still pending. On both targets, Server 0.13.0 builds its
protocol descriptors at start-up; this took about one second longer in an
unsigned SA 2026.1.0529.7 before-and-after measurement on one machine (with
signed-package start-up medians of about two seconds recorded for each target
separately in the release notes), well within the clients' default start-up
limit of 120 s.

Starting with Server 0.12.0 (published 2026-12-04), on both targets the server
reads the connected SpatialAnalyzer version after establishing that the
activated SDK matches the target. If the reading matches, you can leave the
connected SpatialAnalyzer fields in Control Center **Connection setup** empty.
If the server reads a different release, it refuses Connect even when a
matching value was saved. If it cannot recognize the version text, it requires
an independently verified matching version and an evidence reference. Server
0.10.x and 0.11.x require that connected-version evidence before reporting
ready.

Starting with Server 0.10.1, a server patch release changes the third number
and keeps working with clients that supported the preceding release on that
server line. A server minor release changes the second number. It can add
features while keeping the same clients, as Server 0.11.0, Server 0.12.0, and
Server 0.13.0 do, or it can require a client upgrade. Each release's notes
state which client versions work with it; see the
[Briosa versioning guide](https://github.com/spatialanalyzer/briosa/blob/main/docs/versioning.md).

On each target, CI checks that the source client and the installed wheel
reject Server 0.9.2 and 0.13.1 before launch. The wheel check also covers
Server 0.10.0. Both use the matching server built from the pinned source
for the full conformance suite.
Each product guide lists the
additions that arrive with Server 0.10.1 under "New in 0.5.1 (Server 0.10.1)"
and the 0.5.0 breaking changes under "Upgrading to 0.5.0 (Server 0.10.x)".
Client package versions are independent of the Briosa server version. See
[Releasing](RELEASING.md) for registry publishing and validation.

Package names include the SA target; application namespaces/imports remain stable.
See each product guide for installation and examples. Run development commands
from the chosen `targets/<exact-sa-release>/` directory. CI validates both products.

SpatialAnalyzer, its SDK, and a license are required separately for real work.
Portable checks do not establish licensed runtime validation. Broader licensed
runtime CI and enterprise Artifactory verification remain outstanding before v1.0
promotion.

The 0.3.0 API naming changes are described in the [MP argument migration guide](docs/mp-argument-name-migration.md).

The default `BriosaStartOptions.startup_timeout` is `120.0` seconds in both
products. It is sized from the server's default lifecycle bounds. With Server
0.10.1 and later, an omitted budget follows the server's published startup
allowance and is never less than 120 seconds; against Server 0.10.0 it stays at
120 seconds. An explicit value is always used as given. If a startup against
a server that publishes lifecycle bounds fails after the client took ownership
of the session, that session admits no MP command for the rest of its life,
whatever later state reads report; call `stop()` and then `start()` to begin a
new one. See
[startup and lifecycle time budgets](docs/public-api-contract.md#startup-and-lifecycle-time-budgets).

**Upgrading from 0.5.0 to 0.5.1.** These guarantees describe the changes
in 0.5.1. For 0.5.2 and 0.5.3, see the upgrade notes in each product guide.

- Every public name and signature of 0.5.0 is still there; client 0.5.1 only
  adds names, and keyword-only parameters with defaults.
- Against Server 0.10.0, ordinary use behaves as with 0.5.0, with two
  differences, both on Python 3.10 only: a startup timeout is now a
  `BriosaStartupError` that is also an `asyncio.TimeoutError`, so
  `type(e) is asyncio.TimeoutError` is no longer true; and a `stop()` during a
  hung startup now closes the client's resources on the first call.
- Objects of Briosa's own value types that 0.5.0 pickled load in 0.5.1.
- `repr()`, equality and hashing of those types are unchanged.
- Subclasses of `BriosaStartOptions` behave as in 0.5.0: a subclass's startup
  always uses its own `startup_timeout`, never the server's published startup
  allowance.

Not guaranteed; known differences from 0.5.0:

- `dataclasses.fields()`, `astuple()` and `asdict()` on `OperationFailure`,
  `BriosaOperationCapability` and `BriosaServerSnapshot` include the fields
  0.5.1 added: `OperationFailure` goes from 9 fields to 10,
  `BriosaOperationCapability` from 8 to 10 and `BriosaServerSnapshot` from 8
  to 10, so code that unpacks an exact number of values needs updating.
- Your own subclass of one of those three types that adds fields, or that
  declares a field or property with the name of a field 0.5.1 added, may need
  changes, and pickles of such subclasses written by 0.5.0 are not guaranteed
  to load correctly.
- A subclass of one of those three types can define a read-only property
  named like a field added in 0.5.1. Constructing an instance with the
  inherited initializer raises `AttributeError`.
- Field changes can affect 0.5.0 pickles of `@dataclass(slots=True)`
  subclasses of those three types. Positional restoration can put a subclass
  value into a field added in 0.5.1 and leave a subclass field unset. Reading
  an unset field raises `AttributeError`.
- On 64-bit CPython, `BriosaStartOptions` and its subclasses occupy one
  additional pointer-sized slot.
- On Python 3.10, `get_type_hints(BriosaStartOptions.__init__)["logging"]`
  displays `BriosaLoggingOptions | None`. Version 0.5.0 displayed
  `typing.Optional[BriosaLoggingOptions]`. The two compare equal.
- On an event loop that disallows application-defined attributes, abandoning
  a close can replace the startup error with an attribute-assignment error
  and leave the unfinished close uncancelled and untracked.
- With an eager task factory and a subclass that permits a nonpositive
  timeout, 0.5.0 could enter the launcher before timing out. Version 0.5.1
  times out before launch.
- Client 0.5.0 can't load a `BriosaServerSnapshot` pickled by 0.5.1, or an
  `OperationFailure` or `BriosaOperationCapability` pickled by 0.5.1 that
  carries a policy denial detail or request options.
