# Briosa Python client

`briosa-2024-1-0508-5` is the asynchronous Python client for the open-source
[Briosa](https://github.com/spatialanalyzer/briosa) SpatialAnalyzer bridge. It
provides idiomatic lifecycle and MP APIs while keeping generated protobuf and
gRPC types private.

The package does not include SpatialAnalyzer, the SA SDK, or a license. It
targets SpatialAnalyzer `2024.1.0508.5` exactly and Python 3.10 or later. The
complete protocol identity is pinned in [`protocol.lock.json`](https://github.com/spatialanalyzer/briosa-py/blob/a810a278cc5b9987673dc344d96bf26ea55a0022/targets/2024.1.0508.5/protocol.lock.json).

## Client 0.7.0 and Server 0.14.0

Upgrade both ends of the connection for the same SpatialAnalyzer release.
Client 0.7.0 targets the corrected Server 0.14.0 build. The client
requires compatibility major 4, revision 1 or later, at installation
selection and live discovery. It rejects `0.14.0-dev.2`, which declares
revision 0, and every earlier server. Client 0.7.0 requires Python 3.10
or later.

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
  See [Strict relationship collections are lists](#strict-relationship-collections-are-lists).
- `get_geom_relationship_criteria_name_list` and
  `get_objects_from_points_to_objects_map_point_list` also declare the lists
  they already return, so the same annotation change applies.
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

The inputs listed here take `CollectionItemName` in Client 0.7.0. In
Client 0.6.0 they took `CollectionObjectName`, whose `ObjectType` lacks
choices such as `EVENT` and `TCP_FIXTURE`. Method and parameter names
stay the same.

Besides the [TCP fixture methods](#tcp-fixtures), 91 inputs on 86 methods
change:

| Methods | Parameters | Usual `ItemType` |
| --- | --- | --- |
| `delete_dimension`, `get_dimension_value` | `dimension_name` | `DIMENSION` |
| `delete_event` | `event_name` | `EVENT` |
| `rename_event` | `original_event_name`, `new_event_name` | `EVENT` |
| `delete_scale_bar`, `get_scale_bar_stats` | `scale_bar_name` | `SCALE_BAR` |
| `delete_chart` | `chart_name` | `CHART` |
| `add_item_to_sa_report_at_location`, `append_items_to_sa_report`, `delete_sa_report`, `output_sa_report_to_excel`, `output_sa_report_to_pdf` | `report_name` | `SA_REPORT` |
| `add_item_to_sa_report_at_location`, `quick_report` | `item_name` | The item's own type |
| `append_items_to_sa_report` | `items_to_report` | Each item's own type |
| `combine_sa_reports` | `output_sa_report_name` | `SA_REPORT` |
| `make_new_sa_report` | `new_sa_report_name` | `SA_REPORT` |
| `make_new_sa_report` | `sa_report_template`, still optional | `SA_REPORT_TEMPLATE` |
| `delete_sa_report_template` | `report_template_name` | `SA_REPORT_TEMPLATE` |
| `generate_update_templated_report` | `report_template` | `SA_REPORT_TEMPLATE` |
| `show_hide_relationship_watch` | `relationship_name` | `RELATIONSHIP` |
| `show_hide_relationship_watch` | `relationship_watch_window_properties` | `ANY` |
| `instrument_operations.locate_instrument_best_fit_nominal_geometry` | `geometry_relationships` | `RELATIONSHIP` |
| `set_relationship_report_options` | `relationship_name` | `RELATIONSHIP` |
| [43 relationship methods](https://github.com/spatialanalyzer/briosa/blob/5f4016bb5dd92feaa25e6e9592989b8930768702/targets/2024.1.0508.5/docs/operations/typed-item-inputs.md#relationships) | `relationship_name` | `RELATIONSHIP` |
| [23 calibration appliance node methods](https://github.com/spatialanalyzer/briosa/blob/5f4016bb5dd92feaa25e6e9592989b8930768702/targets/2024.1.0508.5/docs/operations/typed-item-inputs.md#calibration-appliance-nodes) on `robot_calibration_appliance_node_operations` | `calibration_appliance_node`, `calibration_appliance_node_to_add`, `calibration_appliance_node_to_delete` | `CALIBRATION_APPLIANCE_NODE` |

For `show_hide_relationship_watch`, use `ItemType.RELATIONSHIP` for
`relationship_name`. This target defines no item type for the watch window.
For `relationship_watch_window_properties`, use `ItemType.ANY` or omit
`item_type`. The server sends `Any` in both cases.

These inputs keep `CollectionObjectName`, because the review of the MP
arguments did not confirm them as items:

- `relationship_name` on `construct_vector_group_from_relationship`,
  `geom_relationship_ignore_input_points`,
  `get_relationship_fit_constraints_scalar_type`,
  `get_relationship_outlier_rejection_scalar_type`,
  `set_geom_relationship_nominal_avg_point`,
  `set_pipe_relationship_weights` and
  `set_relationship_outlier_rejection_scalar_type`.
- `calibration_appliance_node` on `get_calibration_appliance_node_data` and
  `set_calibration_appliance_node_data`.
- The report, template, item and table names of `define_report_template` and the
  custom table methods.

Frames, point groups, pipes and geometry are objects and don't change either.

In an async function with a started client named `briosa`:

```python
from briosa import CollectionItemName, ItemType

await briosa.rename_event(
    CollectionItemName(
        collection_name="Job", item_name="Fit 1", item_type=ItemType.EVENT
    ),
    CollectionItemName(
        collection_name="Job", item_name="Final fit", item_type=ItemType.EVENT
    ),
)
```

An item that another call returns, such as the event from
`get_ith_event_from_event_ref_list`, can be passed on as it is.

When you upgrade:

- Replace `CollectionObjectName` with `CollectionItemName`, `object_name` with
  `item_name` and `object_type` with `item_type`. Choose the `ItemType` by its
  name. The two types number their choices differently, so never convert a
  number. An object reference or an `ObjectType` raises `TypeError` before
  any call, even in a list whose other entries are items.
- Set `item_type` explicitly. If you omit it, the server uses `Any`.
- Upgrade the server too. Client 0.7.0 requires compatibility major 4,
  revision 1 or later, at installation selection and live discovery. It
  rejects `0.14.0-dev.2`, which declares revision 0, and every earlier server.

Portable tests cover every changed input on this target. No licensed run has
used them through this client. The server change is tracked in
[briosa#627](https://github.com/spatialanalyzer/briosa/issues/627).

### TCP fixtures

`ObjectType` has no TCP fixture choice. Use `ItemType.TCP_FIXTURE`.

| Method on `briosa.instrument_operations` | What changes |
| --- | --- |
| `construct_tcp_fixture` | `requested_tcp_fixture` and the returned value |
| `add_nominal_point_to_tcp_fixture` | `tcp_fixture` |
| `calculate_tcp_fixture_uncertainties` | `tcp_fixture` |
| `get_last_solved_tcp_fixture_uncertainty_covariance_matrix` | `tcp_fixture` |

In an async function with a started client named `briosa`, construct a fixture
and pass the returned reference to the next call. Its name can differ from the
one you requested.

```python
from briosa import CollectionItemName, ItemType, Vector

fixture = await briosa.instrument_operations.construct_tcp_fixture(
    CollectionItemName(
        collection_name="Fixtures", item_name="Tool", item_type=ItemType.TCP_FIXTURE
    ),
    point_match_threshold=0.25,
)
await briosa.instrument_operations.add_nominal_point_to_tcp_fixture(
    fixture, "P1", Vector(x=0.0, y=0.0, z=0.0)
)
```

**A fixture can exist even if `construct_tcp_fixture` raises.** Inspect
the job without repeating construction, even after an upgrade or rollback.
The client never retries the call.

- **Server failure.** If the SDK omits the fixture type after construction,
  the server returns `DATA_LOSS`. The same can happen with Client 0.6.0
  on a 4.1 server when the object result cannot represent a TCP fixture.
  Both cases raise `BriosaOperationError` without calling `on_mp_completion`.
  Read the exception's `failure.mp_execution`. In these cases
  `failure.execution_disposition` is `ExecutionDisposition.COMPLETED` and
  `failure.replay_guidance` is `ReplayGuidance.DO_NOT_REPLAY`. Other
  failures can report different values.
- **Invalid success reply.** A missing or incomplete item or a result in
  the older object form raises `BriosaProtocolError` in Client 0.7.0.
  A valid completion reaches `on_mp_completion`, if supplied, before
  the client tries to read the item.

Portable tests cover these calls on this target. No licensed run has
constructed a fixture through this client. The server change is tracked in
[briosa#626](https://github.com/spatialanalyzer/briosa/issues/626).

## Package Identity

The distribution is named `briosa-2024-1-0508-5`, while application code keeps
the stable `briosa` import package. To install Client 0.7.0 from PyPI,
run this command in a fresh virtual environment.

```powershell
python -m pip install briosa-2024-1-0508-5==0.7.0
```

For a `0.14.0-dev.2` server, which declares revision 0, use `==0.6.0`.
For Server 0.13.1, use `==0.5.3` instead. The two SpatialAnalyzer
distributions share the `briosa` import name. Use a separate virtual
environment for each target. There is no runtime target selector.

## Usage

```python
import asyncio

from briosa import BriosaClient


async def main() -> None:
    async with BriosaClient() as briosa:
        working_directory = await briosa.get_working_directory()
        print(working_directory)


if __name__ == "__main__":
    asyncio.run(main())
```

Construction is dormant. Entering the async context, or calling `start()`,
locates and launches the matching local Briosa server, starts a disconnected SA
SDK generation, launches SpatialAnalyzer, connects the SDK, and verifies MP
readiness. `BriosaStartOptions` can select a control-plane-only startup or
connect to an eligible application that is already running.

Application and SDK state, launch, connect, stop, and recovery methods remain
available for diagnosis and explicit control. `stop()`, `aclose()`, and async
context exit stop the owned server and SDK but never close SpatialAnalyzer.

`BriosaStartOptions.startup_timeout` bounds the whole `start()`. Omitted, it is
`120.0` seconds, which covers the server's default worst case of about 100
seconds for a start that launches SpatialAnalyzer, with a 20-second margin.

With Server 0.14.0, an omitted budget follows the server's own
lifecycle settings. Once the client has verified the server, the budget becomes
the server's published startup allowance for the phases you selected plus 20
seconds, counted from the start of `start()` and never less than 120 seconds. A
server whose bounds are raised therefore raises the client budget with them.
For guidance on sizing an explicit budget, see
the [public API contract](https://github.com/spatialanalyzer/briosa-py/blob/c744b523393952f008cdb0c58e1142f24b679956/targets/2024.1.0508.5/docs/public-api-contract.md#startup-and-lifecycle-time-budgets)
for this client. An explicit `startup_timeout`, even `120.0`, is always
used as given.

Only constructing `BriosaStartOptions` without passing `startup_timeout`
leaves the budget automatic: the client records which arguments the constructor
received, never which value it holds. A value you pass is explicit however you
obtained it, including `BriosaStartOptions().startup_timeout` and the default
that `inspect.signature()` and `dataclasses.fields()` show. Reading the omitted
default gives a plain `float`, `120.0`; a value you pass reads back as you
passed it, so an explicit `120` reads back as the `int` `120`, as in 0.5.0.
`dataclasses.replace()` and `copy.replace()` pass every current value, so their
result has an explicit budget; build new options to keep the automatic one.
Copies and pickles keep the choice. Subclasses of `BriosaStartOptions` keep
the 0.5.0 behaviour and do not take the server's published startup
allowance. Equality and hashing
compare values as in 0.5.0, so omitted options equal, and hash like, options
with an explicit `120.0`; a cache keyed only by an options object can therefore
return the result computed for the other.

With a server that publishes lifecycle bounds, the client also reads the clock
and the startup's cancellation before it takes ownership of the session, before
it reports success, and for each request it sends during startup after the
request is built and immediately before it is sent. A startup whose budget has
run out, or that was cancelled, therefore sends no further request and never
reports success, even if the event loop was too busy to run its timer. A
request that fails once the budget has run out raises `BriosaStartupError`
with `startup-timeout`, with that failure as its `__cause__`; one that fails
earlier keeps its own error, including a `TimeoutError` of its own. If such a
startup fails after the client took ownership of the session, that session
admits no MP command for the rest of its life, whatever later state reads
report; call `stop()` and then `start()` to begin a new one. If cleaning up
after a failed startup also fails, the startup's error is still the one
raised, with a note naming what could not be closed. That cleanup runs after
the startup budget has ended, so the budget never interrupts it, and finishes
before `start()` returns.
The client schedules a ten-second timeout for each close. Cleanup can
take longer than twenty seconds if the event loop is blocked.
If a close is still pending when its timeout fires, the client cancels it and
adds a note that it was abandoned.

Lifecycle methods send no deadline unless you pass `timeout`. If the budget
expires while the server is starting or connecting the SDK, read the SDK state
before retrying: the server finishes a step it has accepted, so the abandoned
start may still produce a ready generation.

The client retains lifecycle generations and supplies guards automatically.
Typed lifecycle failures, compatibility failures, task cancellation, ambiguous
MP completion, and replay guidance remain distinct. MP operations are never
automatically replayed.

See the [Briosa documentation](https://briosa.dev/api/python)
for the client API overview. The target-specific source and locked protocol define
this package's exact API.

## Reading relationship data

This example uses Client 0.6.0 or later. Clients 0.5.2 and 0.5.3 support
only the strict read and do not accept the new keyword argument.

Server 0.14.0 reports `fixture_pending` in `validation_status` for this operation.
[Probe 60](https://github.com/spatialanalyzer/briosa/blob/5f4016bb5dd92feaa25e6e9592989b8930768702/targets/2024.1.0508.5/docs/testing/evidence/probe-session-8-2024.1.0508.5-2026-12-16.md#probe-60)
covered one plane fit through gRPC, CLI and MCP on Server 0.14.0-dev.2.
The Python client still needs a licensed check. A filter that keeps only
operations with no recorded gap omits the strict read too. The status
does not change admission.

By default, `await client.get_relationship_associated_data(relationship)` returns
`RelationshipAssociatedData`. If the server refuses to return point groups,
point clouds and objects, the call raises `BriosaOperationError` with
`OperationFailureKind.OUTPUT_RETRIEVAL_FAILURE`. Passing
`allow_partial_results=False` keeps this behavior.

The [Server 0.14.0 contract](https://github.com/spatialanalyzer/briosa/blob/52fa80ae90d438445c5a9d9b1d7e988d4055ec97/docs/architecture/client-library-behavioral-contract.md#opting-in-to-incomplete-relationship-data)
lets you keep the relationship type and individual points when all three
lists are unavailable. To opt in for one call, pass a `CollectionItemName`
to a started client and set `allow_partial_results=True`.

```python
result = await client.get_relationship_associated_data(
    relationship, allow_partial_results=True
)
for row in result.output_retrievals:
    print(row.field_name, row.state, row.diagnostic_code)
if result.point_groups is None:
    print("Point groups unavailable")
else:
    print("Point group count", len(result.point_groups))
```

With `True`, the result is always a `RelationshipAssociatedDataRead` on success.
For `point_groups`, `point_clouds` and `objects`, `None` means unavailable and
`()` means the server retrieved an empty list. The incomplete result requires
MP code 2, a nonblank relationship type, at least one point, a nonblank
target name on every point and refusals from all three other list getters.
A getter fault still fails the call. MP code 4 requires complete outputs and
keeps its usual completion and observer behavior. The client never retries
or issues a fallback read.

### Strict relationship collections are lists

A strict read returns `individual_points`, `point_groups`, `point_clouds` and
`objects` as new lists, and a retrieved empty collection is `[]`. Client 0.5.3
returned the same lists but declared the fields as tuples. Client 0.6.0
declares `list[PointName]` for the points and `list[CollectionObjectName]` for
the other three. The returned values do not change, but a type checker can
report code written against the old declarations. Libraries that read the
annotations at runtime also see the new types.

The `nominal_points` and `actual_points` fields returned by
`get_points_to_points_relationship_associated_data` also use `list[PointName]`
in Client 0.6.0. Client 0.5.3 also returned separate lists.

`get_geom_relationship_criteria_name_list` now declares `list[str]`, and
`get_objects_from_points_to_objects_map_point_list` now declares
`list[CollectionObjectName]`. Both return a list directly, as they did in
Client 0.5.3, which declared tuples. If you annotated one of these results
as a tuple, make the same annotation change as for a strict collection below.

- If you annotated a strict collection as a tuple, change the annotation to a
  list, or to `Sequence` if you only read it. If you need a tuple, convert it,
  for example with `tuple(result.objects)`.
- If you construct `RelationshipAssociatedData` or
  `PointsToPointsRelationshipAssociatedData` yourself, pass lists.
  Both constructors store the supplied collections without converting them, so
  existing code that passes tuples runs as before. A result holding tuples
  does not compare equal to one holding lists.
- The result is frozen, so you cannot assign its fields, but you can change the
  lists themselves. A result holding lists cannot be hashed. `hash()` raises
  `TypeError`, as it did for strict reads in 0.5.3. To use the data in a set or
  as a dictionary key, build a key from tuples of the collections you need.

`RelationshipAssociatedDataRead`, returned with `allow_partial_results=True`,
still uses tuples and `None`.

## Caller restrictions

With Server 0.14.0, Client 0.6.0 and later can identify a caller
restriction in `BriosaOperationError.failure.policy_denial`. For
`PolicyDenialRule.CALLER_PROFILE`, read `caller_admission_profile`. For
`PolicyDenialRule.CALLER_FLAG`, read `caller_denied_flag`. The server’s own
settings use `admission_profile` and `denied_flag`. Absent fields are `None`,
and unrecognized flags map to `OperationRiskFlag.UNKNOWN`. Either caller rule
can name the affected option in `request_option_field`. The client reads
these details without sending a restriction header.

When you load a `PolicyDenialDetails` pickle from Client 0.5.1, 0.5.2 or
0.5.3, both caller fields default to `None`. The new fields appear at the end of
`repr()` and `dataclasses.astuple()` and participate in equality and hashing.
This guarantee covers Briosa's own type. For a subclass decorated with
`@dataclass(frozen=True, slots=True)`, load older pickles with the client
version that wrote them before migrating the values. Loading them directly
in this build can leave fields unset even if the subclass adds no fields.
If it adds fields, their values can end up in the caller fields.

## New in 0.5.3

Version 0.5.3 improves diagnostics for early server exits, path pins,
installation protection and SDK application lookup failures. The operations
and their inputs are unchanged. The enum corrections and input changes
under [New in 0.5.2](#new-in-052) still apply. If you are upgrading from
0.5.1 or earlier, read that section as well. The omissions described under
[Relationship lists](#relationship-lists) require Server 0.13.1 or later.

### Startup failures of the owned server

After launching the server, the client calls `GetServerInfo` and
`ListCapabilities`. If it detects an exit before accepting both replies,
`BriosaStartupError.diagnostic_code` now follows the server's exit code.

| Exit code | Meaning | Diagnostic code |
| --- | --- | --- |
| 2 | Invalid configuration | `server-configuration-invalid` |
| 3 | Endpoint or port could not be bound | `server-endpoint-bind-failed` |
| Any other | Other early exit | `server-process-exited` |

Python 0.5.0 through 0.5.2 report `server-process-exited` when they
detect an early exit. If your code handles that value, handle the two
new codes as well.

Version 0.5.2 checked for an exit only between discovery attempts. If
another program held the chosen port and never answered, the client
could report `startup-timeout` even after its server had exited. Version
0.5.3 watches the owned process throughout discovery. An answer that
arrives after that process exits cannot establish a session. If the
process keeps running and the listener never answers, the client still
reports `startup-timeout` when the budget expires.

These limits apply to the new codes.

- Server 0.13.0 uses exit code 2 for invalid logging or telemetry settings
  and does not use exit code 3. An occupied port therefore still produces
  `server-process-exited` with that server.
- Server 0.13.1 uses exit code 3 for endpoint bind failures.
- If the exit code is unavailable, the client reports `server-process-exited`.
- The diagnostic names the cause only. It carries no setting, path, port or
  server error output.

For `BriosaLoggingOptions`, `max_total_size_mib` must be at least
`max_file_size_mib`. The client checks the pair when you set both, as before.
If you set only one limit, the server checks it against the other limit in
its own configuration, and a conflict now produces
`server-configuration-invalid`. Server 0.13.0 reports that conflict with exit
code 2.

### Installation scope and protection

- An `executable_path` pin always has scope `portable`, even inside a store.
  The client checks the executable first. A missing executable gives
  `server-installation-invalid` without scope guidance. If `allowed_scopes`
  excludes `portable`, an otherwise valid pin still gives
  `server-installation-incompatible`. Starting with 0.5.3, that error
  explains the scope requirement and suggests `installation_id` for a
  store installation. The message contains no path. Excluding a scope
  alone produces no diagnostic during automatic installation discovery.
- Path pins bypass the protection check. Only elevated automatic discovery
  of machine installations applies it. An `installation_id` pin keeps the
  store scope and, in elevated discovery, that check.
- In elevated automatic discovery, each otherwise valid installation that
  fails the protection check now gets a `server-installation-unprotected`
  diagnostic in the discovery report. If that check alone excludes every
  candidate, discovery and startup report the same code. Version 0.5.2
  dropped those installations without a diagnostic and, in that case,
  reported `server-distribution-not-found` at startup. An empty search
  still reports
  `server-distribution-not-found`. A damaged installation still reports
  `server-installation-invalid`, including when every other candidate is
  unprotected.
- A package store can also hold the Briosa Installer's own product. Discovery
  now recognizes that product by its receipt and skips it. Version 0.5.2
  reported it as `server-installation-invalid`, so a store that held the
  Installer and no server reported that code where 0.5.3 reports
  `server-distribution-not-found`. A server product whose executable is
  missing is still invalid.

### Application state on SDK application errors

When an SDK lifecycle call fails with `APPLICATION_NOT_FOUND` or
`APPLICATION_AMBIGUOUS`, the client derives `BriosaSpatialAnalyzerError.state`
from the failure kind. Its `application_state` is `NOT_RUNNING` or
`AMBIGUOUS` respectively, with `NONE` ownership and no application generation.
The client sets `state.state_revision` to `0` and `state.diagnostic_code`
to `None`. Read the diagnostic from the exception's `diagnostic_code`.

Version 0.5.2 attached the client's last known
application state when it had one, which could still show a running
application and a generation that had gone away. A state you read earlier
can be stale, so read the application state again before acting on it.
Server 0.13.0 does not report the ambiguous kind from Connect or Reconnect.

## New in 0.5.2

### Enum corrections

Pass the enum declared for each argument. A member of a different enum
raises `TypeError` before the client sends a request, even if both enums
have a member named `NONE`.

Version 0.5.1 could silently send a different value for the eight choices
below. Version 0.5.2 sends each choice exactly as specified on both targets.
If you used an affected choice, check the result before deciding whether
to repeat an operation.

| Enum | Affected choices | Sent by 0.5.1 |
| --- | --- | --- |
| `ExportVectorNameFormat` | `GROUP_VECTOR`, `VECTOR` | `COLLECTION_GROUP_VECTOR` |
| `ExportTargetNameFormat` | `GROUP_TARGET`, `TARGET` | `COLLECTION_GROUP_TARGET` |
| `ObjectType`, `ItemType` | `SURFACE` | `POLY_SURFACE` |
| `AsciiFileFormat` | `TRANSFORMATION_MATRIX_TIMESTAMP` | `FRAME_NAME_TRANSFORMATION_MATRIX_TIMESTAMP` |
| `SystemString` | `TIME` | `DATE_AND_TIME` |

### Other corrections

- `get_gdt_options()` returns the seven settings the server supplies.
  When absent, `distance_between_mode` and `evaluation_method` are `None`.
- You can omit the template in `make_new_sa_report`.
- On the operations listed under
  [Optional inputs and licensed checks](#optional-inputs-and-licensed-checks),
  the client now leaves `optional_group_name_suffix`, `point_suffix` and
  `scale_image_percent` unset when you omit them. On
  `lr_apdis_activate_mcm_calibration`, this also applies to `calibration_name`
  and `calibration_id`. Version 0.5.1 sent `""` for the suffixes and calibration
  name, `100` for the picture scale and `-1` for the calibration ID. Pass those
  values explicitly to keep the old behavior.
- The client checks the types and required members of input values before
  sending a request. Typed errors and read-only logging settings retain their
  details across copies and Python processes.
- A completion observer's own exception reaches the caller. The operation
  has already completed. Check its outcome before taking further action.
- If entering an `async with` block fails, the client cleans up the session
  that entry started. Cancelling one caller preserves other callers' results.
  If you call `start()` directly, call `stop()` after inspecting a failed session.

### Relationship lists

Server 0.13.1 first supported omitting these lists.
With Server 0.13.0, continue to supply all the lists described here.

To change only the point groups on an existing relationship, use
`await client.set_relationship_associated_data(relationship, point_groups=[group])`.
Supply at least one of `individual_points`, `point_groups`, `point_clouds`
and `objects`. Leaving an argument out or passing `None` omits its list.
An empty iterable sends an empty list, which the server rejects even when
`ignore_empty_arguments` is `True` (the default). The original positional
order still works when supplying all four lists.

See the [shared client behavior](https://github.com/spatialanalyzer/briosa/blob/main/docs/architecture/client-library-behavioral-contract.md#reviewed-fixed-defaults)
for the rules on required inputs.

## New in 0.5.1 (Server 0.10.1)

Client 0.5.1 adds the values below, which arrive with Server 0.10.1 and later.
Against Server 0.10.0, which sends none of these values, each one is `None` or
`UNKNOWN`. The attributes added to `OperationFailure`,
`BriosaOperationCapability` and `BriosaServerSnapshot` are keyword-only and stay
out of `repr()`, equality and hashing. What 0.5.1 guarantees an application
written for 0.5.0, and the known differences, follow the list.

- **Typed denial detail.** A `POLICY_DENIED` failure carries
  `BriosaOperationError.failure.policy_denial`, a `PolicyDenialDetails` that
  says which policy step denied the call: `rule` (`PolicyDenialRule`), the
  `denied_flag` for a flag denial (an `OperationRiskFlag`, `UNKNOWN` for a flag
  this client doesn't know), the `admission_profile` for a profile denial, and
  the `request_option_field` the server attributed the denial to. That field is
  the protobuf field name of the request option, never a value you sent. The
  detail is present only on policy denials, never changes the failure's kind,
  disposition, or guidance, and is `None` against Server 0.10.0.

  ```python
  try:
      await briosa.save_as(job_file)
  except BriosaOperationError as error:
      denial = error.failure.policy_denial
      if denial is not None and denial.rule is PolicyDenialRule.FLAG:
          print(f"Denied by the {denial.denied_flag} flag")
  ```

- **Denied capabilities.** In `list_capabilities(include_denied=True)`, each
  denied `BriosaOperationCapability` carries the same detail in
  `policy_denial`. It never changes `admission`.
- **Request options.** Each `BriosaOperationCapability` has `request_options`:
  `None` when the server doesn't describe them (Server 0.10.0), and an empty
  tuple when none apply. Each `OperationRequestOption` gives the protobuf
  `field_name`, its `effect` (operator UI or work left running), the
  `condition` that turns it on, the `enabling_enum_values`, what `omission`
  does, and the `admission` and `policy_denial` for a request that turns on
  that option alone. The server still decides every actual call, and the client
  never pre-validates a request from this description.
- **Unknown values.** A rule, effect, condition, or omission that this client
  doesn't recognize is `UNKNOWN`. It is metadata only: it never admits anything
  and never fails discovery.
- **Lifecycle bounds.** `BriosaServerSnapshot.lifecycle_bounds` is a
  `BriosaLifecycleBounds` with the server's published wait allowances, each a
  `datetime.timedelta` or `None` when unavailable: `start_sdk`,
  `launch_spatial_analyzer`, `connect_spatial_analyzer`, `recover_sdk`,
  `stop_sdk`, `close_owned_spatial_analyzer`, `startup_with_launch` and
  `startup_without_launch`. `host_graceful_shutdown` is a
  `GracefulShutdownBound` whose `kind` is `UNAVAILABLE`, `FINITE` (with a
  `duration`), or `UNBOUNDED`; a missing bound is unavailable, never unbounded.
  Each allowance covers only the server's own work, and none promises that a
  response arrives or a process exits within it. `lifecycle_bounds` is `None`
  against Server 0.10.0.
- **Configured interaction mode.** `BriosaServerSnapshot.configured_interaction_mode`
  is the SpatialAnalyzer interaction mode the server is configured to set after
  each Connect (`Briosa:SpatialAnalyzer:InteractionMode`), as a
  `ConfiguredSpatialAnalyzerInteractionMode`. It is the server's configuration,
  never SpatialAnalyzer's live mode, which has no getter and can change at any
  time. It is `UNKNOWN` against Server 0.10.0.
- **Startup budget.** An omitted `startup_timeout` follows the server's
  published startup allowance, as described under Usage. An explicit value is
  always used as given.
- **Server selection.** Client 0.5.1 selects and accepts Server 0.10.0, 0.10.1,
  0.10.2, 0.11.0, 0.12.0, and 0.13.0 alike (choosing the newest eligible
  installation for its target on a fresh automatic start unless an explicit
  version or path is pinned), and still checks the running server against the
  installation it selected.
- **Startup-budget expiry on Python 3.10.** Startup-budget expiry raises
  `BriosaStartupError` with diagnostic code `startup-timeout` on every supported
  Python version. On Python 3.10, this exception also derives from
  `asyncio.TimeoutError`, preserving the handler used with client 0.5.0. It
  pickles and copies with the same message and code; a pickle of it loads on
  Python 3.11 and later as plain `BriosaStartupError`.

**Upgrading from 0.5.0 to 0.5.1.** These guarantees describe the changes
in 0.5.1. For the 0.5.2 corrections, see [New in 0.5.2](#new-in-052). For
the 0.5.3 startup and discovery reporting, see [New in 0.5.3](#new-in-053).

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

<a name="contract-major-3-050"></a>
## Upgrading to 0.5.0 (Server 0.10.x)

0.5.0 is a breaking release. Clients 0.5.0 and 0.5.1 work with Server 0.10.0,
0.10.1, 0.10.2, 0.11.0, 0.12.0, and 0.13.0 for the same exact SA release
(starting with Server 0.10.0; Client 0.5.0 is built against protocol checkpoint
`0.10.0-dev.1`) and do not work with Server 0.9.x and earlier; clients 0.4.x
and earlier do not work with Server 0.10.0 or later (published Client 0.4.0
rejects Server 0.13.0 before launch). If you must stay on Server 0.9.x, use
Client 0.4.0. Starting with Server 0.10.1, a server patch release changes the
third number and keeps working with clients that supported the preceding
release on that server line. A server minor release changes the second number.
It can add features while keeping the same clients, as Server 0.11.0, Server
0.12.0, and Server 0.13.0 do, or it can require a client upgrade. Each
release's notes state which client versions work with it; see the
[Briosa versioning guide](https://github.com/spatialanalyzer/briosa/blob/main/docs/versioning.md).
The
[Server 0.10.0 change record](https://github.com/spatialanalyzer/briosa/blob/main/docs/development/contract-major-3.md)
and the
[shared client behavior specification](https://github.com/spatialanalyzer/briosa/blob/main/docs/architecture/client-library-behavioral-contract.md)
are authoritative; this section lists what changes for Python callers.

### Results and typed failures

- **Partial success.** An MP that returns code 4 (PARTIAL SUCCESS) did its
  work, but not all of its intended effect. The method returns its outputs as
  usual when all of them are retrieved, and never retries. To see how a call
  completed, pass the keyword-only `on_mp_completion` that every MP method
  takes. It receives one `MpCompletion` with `state`
  (`MpExecutionState.SUCCEEDED` or `PARTIAL_SUCCESS`) and its `mp_result_code`
  (2 or 4), before the method returns:

  ```python
  completions: list[MpCompletion] = []
  directory = await briosa.get_working_directory(on_mp_completion=completions.append)
  if completions[0].state is MpExecutionState.PARTIAL_SUCCESS:
      ...
  ```

  The client checks every MP success, whether or not you pass an observer:
  the execution details must pair `SUCCEEDED` with MP code 2 or
  `PARTIAL_SUCCESS` with code 4. Anything else, including a missing code, is
  `BriosaProtocolError` (`mp-completion-invalid`). The observer runs before the
  outputs are mapped, so it hears of a success even when the outputs then fail
  to map. If the observer raises, its exception reaches the caller unchanged,
  including a `grpc.RpcError` raised by the observer. The MP operation has
  already completed. The client never retries it and returns no mapped outputs.

  A failed call reports no completion. Its `BriosaOperationError.failure`
  carries `mp_execution` (an `MpExecutionDetails`), which keeps
  `PARTIAL_SUCCESS` distinct. After code 4, the call fails when an output can't
  be retrieved, and `mp_execution` keeps `PARTIAL_SUCCESS` with code 4:

  - `OUTPUT_RETRIEVAL_FAILURE` when a getter returned no usable value, or when
    the worker couldn't deliver the result, for example an oversized value;
  - `SDK_CALL_FAULTED` when a getter raised.

  Both have disposition `COMPLETED` and replay guidance `DO_NOT_REPLAY`.
  `mp_execution.output_retrievals` gives each output's state as the server
  reports it. It doesn't always identify the getter: an undeliverable result, or
  a getter fault without per-output evidence, marks every output `FAILED`.

  Four operations report code 4 as an ordinary `MP_FAILURE` with code 4:
  `construct_point_from_survey_target_center`, `open_sa_file`,
  `open_template_file` and `set_report_options_for_object`. The SA 2024
  documentation says code 4 leaves the work undone for
  `construct_point_from_survey_target_center` and
  `set_report_options_for_object`. It doesn't list code 4 for the two open-file
  operations, which report it as a failure by maintainer decision
  (spatialanalyzer/briosa#351): reporting a discarded open job as a success
  would be worse than a false failure.
- **SDK call faults.** `OperationFailureKind.SDK_CALL_FAULTED` reports that an
  SDK call threw during the MP sequence. The execution disposition gives the
  phase: `NOT_STARTED` (nothing ran), `STARTED_OUTCOME_UNKNOWN` (reconcile
  before any replay) or `COMPLETED` (an output getter failed after MP success).
  It is never folded into `INTERNAL` or a retrieval failure.
- **Modal dialogs.** A watchdog timeout or readiness failure caused by an open
  SpatialAnalyzer dialog reports diagnostic `sa-modal-dialog-open`, with
  recovery guidance `OPERATOR_INTERVENTION_REQUIRED` for operations. Replacing
  the worker doesn't clear the dialog: an operator must close it. The client
  never retries. Unattended stations can set the server option
  `Briosa:SpatialAnalyzer:InteractionMode` to `Silent` (the default is
  `Unchanged`). SpatialAnalyzer keeps the mode across restarts and has no getter
  for it, and the client never sets it.
- **Lifecycle caller kinds.** `SpatialAnalyzerSdkLifecycleFailureKind` and
  `SpatialAnalyzerLifecycleFailureKind` gain `CALLER_CANCELLED` and
  `CALLER_DEADLINE_EXCEEDED`. They describe the caller's own interruption,
  never a state conflict. gRPC rarely delivers them: cancelling a call raises
  `asyncio.CancelledError`, and a `timeout` raises `BriosaTransportError` with
  `transport-deadline-exceeded`.
- **Wire-order enums.** Every enum value is appended in wire order. An unknown
  value is still a protocol error, except in discovery (below).

### Discovery and admission

- `BriosaServerSnapshot` reports the server's `admission_profile` and an opaque
  `policy_fingerprint`; compare the fingerprint only for equality.
- Each `BriosaOperationCapability` carries `risk_flags` (an ordered set; empty
  means no reviewed risk), `duration_class`, `validation_status` and
  `admission`. A value added by a later compatible server release maps to
  `UNKNOWN`.
- The snapshot's operations are the admitted ones only. The client takes
  admission from the server and never pre-validates a call or its options; the
  server decides. Validation status is informational.
- `await briosa.list_capabilities(include_denied=True)` is a diagnostic listing
  that also returns each denied operation with its denial reason in
  `admission`. It never makes an operation callable.
- The packaged `standard` profile no longer admits device sessions, device
  configuration, motion, code execution, external IO, file deletion or
  operator UI. The seven device-configuration setters need `Profile=device` or
  `full`, `Flags:device_config=allow`, or a per-operation `allow` override;
  interactive operations need the explicit opt-in, `Flags:interactive_ui=allow`
  or a per-operation `allow` override. Facades for denied and exclusive
  operations remain, and a denied call fails with `POLICY_DENIED` and
  `NOT_STARTED`. See the
  [admission profile migration](https://github.com/spatialanalyzer/briosa/blob/main/docs/development/admission-profile-migration.md).

### Request defaults and arguments

- **Ten defaults flip**, because the server now denies the old values:
  `measure_immediately=True` on `measure_single_point_here`,
  `configure_and_measure`, `measure_existing_single_point`,
  `measure_existing_single_point_and_compare` and
  `measure_existing_single_point_manual_guide`; `auto_start=True` on
  `auto_measure_points`; `wait_for_complete=True` on
  `auto_measure_specified_geometry`; `acknowledge_arrival=True` on both robot
  moves; and `prompt_on_missing_components=False` on `direct_cad_access`.
- **Now optional, left unset when omitted:** the `template_chart_name` of
  `create_chart_from_vector_group` (now keyword-only), the `profile_file_name`
  of `set_user_interface_profile`, and the `starting_condition_geometry` of the
  three fit operations.
- **Now required, with no default:** the relationship `tolerance` and
  `constraint` of the four `make_*_relationship` operations (pass
  `ToleranceVectorOptions.NO_LIMITS` for none); the six joints of
  `move_robot_machine_to_joint_pose_six_dof`; `set_automatically` of
  `set_instrument_weather_setting`; the `scale_factor` of `scale_objects` and of
  both instrument scale-factor setters; the model-link `configuration` (whose
  members lose their defaults); the robot `parameter_name` and
  `parameter_value` of `set_robot_machine_parameter`; the
  `observation_index` and `vector_index` of the three destructive index
  operations; and the names and patterns of `delete_folder`, `delete_variable`,
  `delete_variables_wildcard_match`, `delete_vector_by_name` and
  `delete_robot_calibration`, and the `tag_name` of `remove_report_tag`.
- **Weather values:** `temperature`, `pressure` and `relative_humidity` lose
  their 0 default. Omitted, they stay unset; the server rejects that when
  `set_automatically` is false.
- **Lists:** the callout notes and both `quick_align` lists stay optional and
  are sent empty when omitted or `None` (briosa-py#44). The four
  `feature_inspection_auto_filter` lists and the quick fit's
  `other_objects_to_transform` are required, because the server rejects them
  empty. USMN `excluded_groups` stays optional; the server skips its setter for
  an empty list.
- **Inputs the server requires are required**, with no fill-in: no identity
  transform, default settings value, empty list or default choice. Omitting one
  fails with `TypeError` before any call. These lose their default or `None`:
  - **Transforms:** `calculate_tcp_fixture_uncertainties` (`tcp_in_working`);
    `construct_ellipsoid` (`transform_in_working_coordinates`);
    `construct_frame` (`transform_in_working_coordinates`);
    `construct_frame_from_transform_in_world`
    (`transform_in_world_coordinates`);
    `set_calibration_appliance_node_measurement_offset_transform`
    (`measurement_offset_transform`);
    `set_robot_calibration_measurement_offset_in_tool_frame`
    (`measurement_frame`); `set_robot_calibration_tool_frame` (`tool_frame`);
    `set_robot_machine_base_transform` (`destination_transform`).
  - **Settings:** `auto_filter_clouds_to_nominal_geometry_2d`
    (`filter_proximity_settings_2d`);
    `auto_filter_clouds_to_nominal_geometry_3d`
    (`filter_proximity_settings_3d`);
    `auto_filter_points_to_nominal_geometry_3d`
    (`filter_proximity_settings_3d`); `do_relationship_fit` (`motion_to_allow`);
    `make_groups_to_objects_relationship` (`projection_options`);
    `make_point_clouds_to_objects_relationship` (`projection_options`);
    `make_points_to_objects_relationship` (`projection_options`);
    `move_collections_by_minimizing_relationships` (`motion_to_allow`);
    `relationship_watch_window_template` (`options`).
  - **Tolerances:** `build_target` (`tolerance`);
    `make_frame_to_frame_relationship` (`orientation_tolerance`,
    `position_tolerance`);
    `set_object_to_object_direction_relationship_tolerances`
    (`angle_between_vectors_tolerances`,
    `mutual_perpendicular_length_tolerances`).
  - **Lists:** `auto_filter_points_groups_clouds_to_surface_faces` (`points`,
    `groups`, `clouds`); `create_points_to_objects_map` (`points`, `groups`);
    `set_points_to_points_relationship_associated_data` (`nominal_points`,
    `actual_points`); `set_relationship_associated_data` (`individual_points`,
    `point_groups`, `point_clouds`, `objects`).
  - **Choices:** `auto_filter_points_groups_clouds_to_surface_faces`
    (`offset_direction`); `collimation` (`tilt_mode`, `baseline_method`);
    `construct_points_from_surfaces_on_uv_grid` (`edge_point_mode`);
    `create_point_callout` (`desired_coordinate_system`);
    `feature_inspection_auto_filter` (`offset_direction`);
    `locate_instruments_usmn` (`show_usmn_dialog`);
    `make_collection_item_name_ref_list_wildcard_selection` (`item_type`);
    `make_collection_object_name_ref_list_by_type` (`object_type`);
    `make_collection_object_name_ref_list_by_type_and_color` (`object_type`);
    `make_collection_object_name_ref_list_runtime_select` (`object_type`);
    `make_collection_object_name_ref_list_wildcard_selection` (`object_type`);
    `make_collection_object_name_runtime_select` (`object_type`);
    `make_dynamic_circle_relationship` (`construction_mode`);
    `make_dynamic_ellipse_relationship` (`construction_mode`);
    `make_dynamic_line_relationship` (`construction_mode`);
    `make_dynamic_plane_relationship` (`construction_mode`);
    `make_dynamic_point_relationship` (`construction_mode`); `set_gdt_options`
    (`distance_between_mode`, `evaluation_method`);
    `set_target_computation_options` (`computation_method`).
  - **Names, points and vectors:** `auto_correspond_with_proximity_trigger`
    (`deviation_vector_group_name`); `collimation` (`scale_point_1`,
    `scale_point_2`, `not_measured_by_moving_instrument`,
    `as_measured_by_moving_instrument`); `construct_cross_section_cloud`
    (`reference_object`); `construct_point_from_cloud_point_runtime_select`
    (`constructed_point_name`); `construct_points_shifted_in_working_frame`
    (`shift_vector`); `construct_points_subset_with_greatest_spacing`
    (`group_for_subset`); `enable_disable_datum_alignment_for_feature_check`
    (`alignment`); `get_gradient_at_projected_point_on_surface_edge`
    (`edge_offset_direction`); `make_dynamic_point_relationship`
    (`third_reference_geometry`); `relationship_watch_window_template`
    (`watch_window_template_name`); `set_observation_collimation_shot_options`
    (`targeted_instrument`).
  - **Option members:** every member of `FilterProximitySettings` (below);
    the `udp_network_transmit_settings` of
    `RelationshipWatchWindowTemplateOptions` (pass
    `RelationshipWatchWindowUdpSettings()` to leave UDP off); and the `objects`,
    `geometry_relationships`, `auxiliary_object` and
    `auxiliary_geometry_relationship` of both GD&T annotation options, which are
    now keyword-only. `ReportOutputOptions` needs exactly one destination.
  Pass `ProjectionOptions.DEFAULT` to keep the reviewed projection defaults. A
  newly required input that follows every positional parameter and precedes
  every optional input in MP order is positional; the others are required
  keywords, so no existing positional parameter moves.
- **Proximity settings.** All eleven `FilterProximitySettings` members are
  required, with no default: the six distances (`surface_inclusion_proximity`,
  `edge_exclusion_proximity`, `planar_inclusion_proximity`,
  `planar_exclusion_proximity`, `radial_inclusion_proximity`,
  `geometry_extraction_tolerance`), the two Booleans (`project_to_plane`,
  `assert_plane_boundaries`) and the three proximity modes. The server reads the
  distances and Booleans without checking presence, so an absent one would
  reach SA as 0 or false, and a distance is a length in the SA job's units.
  Client 0.4 filled in 0.1, 0.1, 0.5, 0.1, 0.1 and 0.01, `True` and `False`, and
  `BOTH` for each mode. Pass the values your job needs instead.
- An argument you leave unset is never sent as an empty value, 0 or false, and
  the client doesn't pre-validate empty values. The server rejects them before
  dispatch with `VALIDATION` and `NOT_STARTED`. See the
  [argument defaults migration](https://github.com/spatialanalyzer/briosa/blob/main/docs/development/argument-defaults-migration.md).

### Removed operations

Nine operations are gone with their value types. The first eight failed on both
exact targets in licensed probe sessions:

- **Returned MP code -1** (each depends on an SDK argument the exporter marks
  `NOT_SUPPORTED`): `mirror_objects` (with `MirrorFramePlane`),
  `delete_cloud_points_by_x_y_z_range`, `construct_circles_lines_from_surfaces`
  (with `CircleLineMode`) and `set_callout_view_properties`. Nothing replaces
  them. There is no X Y Z box delete; the radial delete has different
  semantics, and a licensed session validated it on both targets for one cloud
  and one point.
- **Reached MP success (code 2) but returned no usable list:**
  `make_callout_view_ref_list_wildcard_selection` (its result is marked
  `NOT_SUPPORTED` and the list getter returned nothing),
  `add_collection_instruments_to_ref_list_wildcard_selection` (reading the
  input list back returned nothing, and the MP documents no return argument)
  and `make_collection_vector_group_name_ref_list_runtime_select` (its getter
  returned nothing). To select callout views,
  `make_collection_item_name_ref_list_wildcard_selection` with the callout-view
  item type uses a different MP step, and that item type has not been observed
  on a licensed run. Callers can build an instrument list directly, and nothing
  replaces the vector-group runtime select.
- **Stalled the worker with no MP result:**
  `construct_polygonized_surface_from_point_clouds` (with
  `MeshOrientationType`); its mesh-orientation setter is absent from the
  committed interop. Nothing replaces it.
- `make_vector_name_ref_list_runtime_select` is the exception: it was removed
  unverified rather than shown not to work, because no operator could complete
  the selection on either target in licensed probe session 3. It can return in
  a later compatible server release once a licensed session verifies it.

### Lifecycle

- A server accepts a Start, Connect, Reconnect or Recover and then finishes it
  under its own bounds, even after the caller stops waiting. After a cancelled
  or timed-out lifecycle call, refresh state with
  `get_spatial_analyzer_sdk_state()` before deciding what to do: the startup you
  abandoned may still produce a ready generation. Call `get_server_snapshot()`
  to reopen MP calls on it.
- Treat `sdk-lifecycle-transition-in-progress` (`STATE_CONFLICT`,
  `REFRESH_STATE`) as "refresh and retry later". Stop a generation you own
  only after the accepted transition has ended.
- After a launch timeout, the server may still bring SpatialAnalyzer to
  `RUNNING`. Refresh application state before launching again, and treat
  `application-lifecycle-transition-in-progress` the same way.

### Fixed

- `locate_instrument_group_to_surface_quick_fit` returned a bare `TypeError`
  after every successful fit. It now maps `maximum_absolute_error` to
  `FitErrorResult.maximum_error` (briosa-py#45).
- `get_robot_machine_model_link_parameters` raised `TypeError` after every
  successful call; it now returns its nested result.
- Eight facades sent one argument twice and never sent another.
  `set_vector_group_to_vector_group_fit_weights` sent each gap as its fit
  weight, and `construct_point_group_from_point_cloud` sent the `sub_sampling`
  flag as `sub_sampling_distance`. The other six failed every call before
  dispatch: `construct_frame_known_origin_object_direction_object_direction`,
  the three `construct_points_at_projection_on_surfaces_*` operations, and
  `get_ith_callout_position_in_callout_view` and
  `set_ith_callout_position_in_callout_view`.
- A result that doesn't match its result type now fails as
  `BriosaProtocolError` (`operation-result-field-drift` or
  `operation-result-invalid`), never as a bare `TypeError`.
- `get_working_directory` is an ordinary MP operation now. A missing directory
  is `required-output-missing:directory`, like any other missing output.
- `get_relationship_ref_list_variable` and
  `get_report_items_reference_list_variable` are annotated
  `list[CollectionItemName]`, the type they return; they said
  `list[CollectionObjectName]`.
- A negative enum number now fails like any other unknown value. Client 0.4
  counted it from the end of the member list, so a lifecycle state or typed
  failure could report a member the server never sent. An operation error
  that carries one, including in its MP execution details, fails as
  `typed-error-malformed`; a lifecycle state or lifecycle error raises
  `BriosaProtocolError` (`unknown-enum-value`).

## Server selection

Applications select a server independently of their protocol generation pin.
On Windows x64, discovery reads Registry64 installation hints, committed
canonical stores, explicit search roots, and supported local layouts. It validates
receipts and manifests, filters by exact SA target and server compatibility,
and selects the highest compatible stable release. No internet access is needed.

Client 0.7.0 uses the `0.14.0-dev.4` protocol checkpoint from Briosa
source `5f4016bb`. It requires the exact SA target and compatibility
major 4, revision 1 or later, at selection and at live discovery.
`0.14.0-dev.2`, Server 0.13.1 and earlier are rejected before launch,
even with a path or version pin.
For a prerelease, opt in and use the full version including its suffix.
A local `0.14.0-dev.3` build also declares revision 1. It has only the
TCP fixture changes and lacks the other 91 item inputs. See
[Item references after Client 0.6.0](#item-references-after-client-060).
Client 0.6.0 uses the `0.14.0-dev.2` protocol checkpoint and requires
compatibility major 4, revision 0 or later.
Client 0.5.3 uses the earlier `0.10.1-dev.1` protocol checkpoint and
selects Servers 0.10.0 through 0.13.1. It rejects Server 0.14.0.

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
limit of 120 s (see the
[Server 0.13.0 release notes](https://github.com/spatialanalyzer/briosa/releases/tag/v0.13.0)).

Starting with Server 0.12.0 (published 2026-12-04), on both targets the server
reads the connected SpatialAnalyzer version after establishing that the
activated SDK matches the target. If the reading matches, you can leave the
connected SpatialAnalyzer fields in Control Center **Connection setup** empty.
If the server reads a different release, it refuses Connect even when a
matching value was saved. If it cannot recognize the version text, it requires
an independently verified matching version and an evidence reference. Server
0.10.x and 0.11.x require that connected-version evidence before reporting
ready.

With automatic selection a published 0.5.x client chooses Server 0.13.1
when it is the newest eligible installation for its target. Clients 0.4.x
work with Server 0.9.x.

Starting with Server 0.10.1, a server patch release changes the third number
and keeps working with clients that supported the preceding release on that
server line. A server minor release changes the second number. It can add
features while keeping the same clients, as Server 0.11.0, Server 0.12.0, and
Server 0.13.0 do, or it can require a client upgrade. Each release's notes
state which client versions work with it; see the
[Briosa versioning guide](https://github.com/spatialanalyzer/briosa/blob/main/docs/versioning.md).
Protocol and source pins remain exact build inputs; startup verifies the
running server against its selected installation.

The three robot methods Get Robot Machine Parameter, Start Robot Machine
Interface, and Stop Robot Machine Interface now take a collection/instrument
identity for the MP argument named Machine ID. Supply an instrument ID rather
than a machine ID; other robot methods retain their existing types.

A full server queue returns an overload error with NotStarted, no recovery
action, and MayReplay guidance. The client preserves these separate facts and
never retries automatically. The 64 KiB inbound limit may also produce a
transport size error without typed detail. See the
[authoritative migration guide](https://github.com/spatialanalyzer/briosa/blob/main/docs/development/runtime-redesign-migration.md).

A missing or incompatible explicit choice fails without selecting another
installation. The choice is fixed for the session, including worker recovery.
Prereleases require explicit opt-in. Conflicting manifests for the same release
precedence produce an ambiguity error; identical copies prefer machine, user,
then portable scope and a stable path order. Elevated automatic discovery admits
only protected machine installations. Starting with 0.5.3, each otherwise
valid path excluded by the protection check gets
`server-installation-unprotected`. If that check alone excludes every
candidate, startup reports the same code.

An `executable_path` pin always has scope `portable`, even inside a store.
Include `"portable"` in `allowed_scopes` to allow a path pin. To pin a
committed store installation, use `installation_id` and its store scope.
Path pins bypass the protection check used in elevated automatic discovery.

While checking the launched server with `GetServerInfo` and
`ListCapabilities`, client 0.5.3 reports `server-configuration-invalid`
for exit code 2 and `server-endpoint-bind-failed` for exit code 3.
Other early exits, including unclassified failures on older servers,
produce `server-process-exited`.
Python 0.5.2 could report `startup-timeout` when a different listener
kept discovery waiting after the owned server exited.
Server 0.13.0 uses exit code 2 for invalid logging or telemetry settings and
does not use exit code 3. Server 0.13.1 uses code 3 for bind
failures. Exit-code mapping ends when the client accepts both replies.
A transport failure during a later step, such as starting the SDK, can
raise `BriosaTransportError`.
See [New in 0.5.3](#new-in-053). For
`BriosaLoggingOptions`, `max_total_size_mib` must be at least
`max_file_size_mib`. If you set only one limit, the server checks it against
the other limit in its own configuration.

The optional selection settings include an executable path or installation ID,
an exact version, minimum version (inclusive), maximum version (exclusive),
excluded versions, search roots, allowed scopes, and an SA executable path.
Search roots name package stores with a committed `products` directory.
Read-only discovery returns candidates, the selected identity, and rejection codes
without starting Briosa, the SDK, or SA. Detailed paths belong to explicitly
requested diagnostics; installer **Verify/Repair** provides full payload checks.

`BRIOSA_SERVER_PATH` is ignored by default in client 0.2. Use a direct selection
option in new applications. Existing scripts can opt in to the legacy environment
override; an invalid override fails without fallback. Direct selectors take
precedence. Published 0.1.0/0.1.1 packages retain their original behavior.

Custom stores can be registered through the Installer's **Register existing
installations** action or `packages register` command. Alternatively provide a
search root or executable path per application. No machine-wide active server is
selected. Installing several SA releases does not establish concurrent execution:
the server still verifies the activated SDK and connected SA independently.

The [shared selection contract](https://github.com/spatialanalyzer/briosa/blob/main/docs/architecture/installation-selection-and-compatibility.md)
owns these rules and the [compatibility matrix](https://github.com/spatialanalyzer/briosa/blob/main/compatibility/matrix.json)
distinguishes tested pairs from declared forward compatibility.

To pin an installed Server 0.14.0, use this example in an async function
with a new `BriosaClient` named `briosa`. Close the client with
`await briosa.aclose()` when you finish.

```python
from briosa import BriosaServerSelection, BriosaStartOptions, discover_installations

selection = BriosaServerSelection(version="0.14.0")
report = discover_installations(selection)  # no process launch
await briosa.start(BriosaStartOptions(server_selection=selection))
```

Use `executable_path`, `installation_id`, `minimum_version`, `maximum_version_exclusive`,
`excluded_versions`, `search_roots`, `allowed_scopes`, `allow_prerelease`,
`spatial_analyzer_executable_path`, and `use_legacy_environment_override` as needed.
Pass paths as `pathlib.Path` values. Use a separate environment for each exact-target package.

## Development

Run these commands from `targets/2024.1.0508.5/`. Each target builds and
packages independently. Use a separate Python environment for each target.

```powershell
python -m venv .venv
./.venv/Scripts/python -m pip install -e ".[dev]"
./.venv/Scripts/python -m ruff format --check .
./.venv/Scripts/python -m ruff check .
./.venv/Scripts/python -m mypy
./.venv/Scripts/python -m pytest
./eng/Test-Conformance.ps1 `
  -ArtifactPath C:\path\to\briosa-client-conformance-0.9.2-sa-2024.1.0508.5-win-x64.zip `
  -ExpectIncompatible `
  -PythonExecutable ./.venv/Scripts/python.exe
./eng/Test-Conformance.ps1 `
  -ArtifactPath C:\path\to\briosa-client-conformance-0.10.0-sa-2024.1.0508.5-win-x64.zip `
  -LockPath published-server-conformance.lock.json -ExpectIncompatible `
  -PythonExecutable ./.venv/Scripts/python.exe
./eng/Test-Conformance.ps1 `
  -ArtifactPath C:\path\to\briosa-client-conformance-0.13.1-sa-2024.1.0508.5-win-x64.zip `
  -LockPath previous-conformance.lock.json -ExpectIncompatible `
  -PythonExecutable ./.venv/Scripts/python.exe
./eng/Test-CurrentServerConformance.ps1 -SourceTarget C:\path\to\briosa\targets\2024.1.0508.5
./.venv/Scripts/python -m build
./.venv/Scripts/python eng/test_package_identity.py
./.venv/Scripts/python eng/test_package_consumer.py
```

Unit tests normally use fake server and transport boundaries. To include the
logging override tests against a trusted Server 0.14.0 build for this target,
set `BRIOSA_TEST_SERVER_EXE` to its absolute server executable path before
running the tests. These checks start only the local control plane.
The shared conformance suite
runs the real client and server against a portable fake SDK/application host.
Neither path requires SpatialAnalyzer nor a license. Set
`BRIOSA_CONFORMANCE_DIAGNOSTICS_DIRECTORY` to a folder to keep a failed
scenario's diagnostics, including its server logs; the Server 0.9.2 runner
ignores it.

## Protocol regeneration

```powershell
./.venv/Scripts/python eng/import_protocol_artifact.py `
  C:\path\to\briosa-protocol-0.14.0-dev.4-sa-2024.1.0508.5.zip `
  --update --source-channel source_commit_bootstrap

./.venv/Scripts/python eng/import_protocol_artifact.py `
  C:\path\to\briosa-protocol-0.14.0-dev.4-sa-2024.1.0508.5.zip
```

Never edit generated `*_pb2.py`, `*_pb2.pyi`, `*_pb2_grpc.py`,
`protocol_identity.py`, or `protocol.lock.json` files by hand.
## Server Logging

Pass optional typed `logging` settings through `BriosaStartOptions`:

```python
from briosa import BriosaLoggingOptions, BriosaLogLevel, BriosaStartOptions

await briosa.start(BriosaStartOptions(
    logging=BriosaLoggingOptions(
        minimum_level=BriosaLogLevel.DEBUG,
        console_enabled=False,
        max_file_size_mib=20,
        retained_file_count=10,
    ),
))
```

The remaining controls are `category_levels`, `file_enabled`, `file_directory`,
`max_age_days`, and `max_total_size_mib`. Omitted settings preserve server
configuration. Options validate at construction; custom directories must be
absolute Windows paths. See the [shared startup contract](https://github.com/spatialanalyzer/briosa/blob/main/docs/architecture/client-library-behavioral-contract.md#server-logging-startup-controls)
and [server observability guide](https://github.com/spatialanalyzer/briosa/blob/main/targets/2024.1.0508.5/docs/operations/server-observability.md).

## Compatibility and validation

The 0.7.0 conformance checks reject the published Server 0.9.2, 0.10.0
and 0.13.1 packages before launch. The matching server is built from the
source revision in `protocol.lock.json`. The same checks exercise the wheel.
Exact SA target, runtime identity, capabilities, and readiness still gate MP
calls.

Portable conformance covers lifecycle, identity mismatch, denied capabilities
with the admission profile and denial reasons, typed MP and output failure, SDK
call faults, partial success, deadlines, cancellation, an abandoned lifecycle
Connect, watchdog recovery, SDK loss, and owned-process cleanup. With Server
0.14.0 it also covers the typed denial detail, request options,
published lifecycle bounds, and a result at the server's 1 MiB worker response
budget, which the fixture checks by the UTF-8 length and SHA-256 of the text it
received. Unit tests also
check every changed default, omission and requiredness rule on the built
request, and map a fully populated response for every operation. The harness
disables Control Center auto-launch and
restores the prior setting afterward. These checks use a fake SDK, without a
SpatialAnalyzer installation or license.

For the 0.5.3 changes, unit tests check each exit code with a controlled
child process, a listener that never answers and an answer that arrives
after the owned process has exited. They also check the discovery
diagnostics and the application state on SDK application errors. The opt-in
check described under Development starts a compatible server with a lone
file-size override against a conflicting and a compatible total limit.
The unit tests use a controlled child process for exit code 3. A separate
check with the Server 0.13.1 candidate on this target confirmed the bind
failure diagnostic when another listener held the port without answering.
These startup checks leave the SDK and SpatialAnalyzer stopped.

Check the [migration table](#item-references-after-client-060) for the
relationship inputs that changed. Some methods already took an item, such
as `get_relationship_associated_data`. Others still require an object,
including `get_relationship_fit_constraints_scalar_type`.

### Optional inputs and licensed checks

Omit `optional_group_name_suffix`, `point_suffix`, `scale_image_percent`,
`calibration_name` and `calibration_id` on the operations below, or pass
`None`, to leave their fields unset. Explicit values, including `""`, `0`,
`100` and `-1`, are sent unchanged.

- `construct_point_groups_from_vector_groups` and
  `construct_points_at_intersection_of_principal_object_axes_and_surfaces`
  accept omitted suffixes.
- `create_picture_callout` has an unverified image scale when omitted.
  An opt-in licensed check needs a disposable callout view with a picture.
  Compare an omitted scale with an explicit 100 percent in separate callouts.
- Both selectors on `lr_apdis_activate_mcm_calibration` remain at risk.
  No licensed hardware test has run. On an authorized test station with
  a Nikon Metrology Laser Radar and a known test calibration, have the
  operator record the active calibration. In a scratch job, exercise
  selection by name alone and by ID alone, then omission of both selectors.
  Check the returned name and independently inspect the active calibration
  after each call. Stop on an uncertain result and let the operator reconcile
  the instrument state before proceeding or restoring the original selection.

Broader licensed runtime coverage and protected runtime CI remain outstanding.
Enterprise Artifactory integration is also unverified. This package remains v0.x;
portable results do not imply v1.0 readiness or validation on physical instruments.

### SA 2024 differences

The facade implements the reviewed 987-operation SA 2024 surface. It omits later
commands and the three scan operations whose SDK bindings are unavailable in
this release. See the authoritative [compatibility record](https://github.com/spatialanalyzer/briosa/blob/v0.6.1/targets/2024.1.0508.5/docs/development/sa2024-compatibility.md)
for the complete command and field differences.

- Run Crib Sheet, Project Objects, and Stop Projection are available. Their
  instrument-dependent runtime validation remains outstanding.
- Surface-face construction takes seven explicit Boolean selectors (planes,
  cylinders, spheres, cones, lines, points, circles).
- Direct CAD Access requires an explicit surface compatibility mode; both QDAS
  operations require the caller's date/time stamp.
- General relationship statistics return Max Deviation without an inferred
  absolute-value guarantee. Cone properties omit cut length; points-to-objects
  statistics omit average deviation; feature-check reporting omits the later
  failed-vectors-only option.
- Enhanced Cloud and the three later system-string choices are absent. Reserved
  wire values stay reserved; remaining choices retain their original numbers.
- Instrument names retain the exact value supplied by the caller. The server
  validates against the 185 reviewed 2024 literals, including `PMT Arm 4m 7 dof`.
