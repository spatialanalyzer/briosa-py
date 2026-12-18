"""TCP fixtures as typed items, over a loopback gRPC peer."""

from __future__ import annotations

import struct
from collections.abc import Awaitable
from typing import Any, cast, get_type_hints

import pytest
from facade_support import succeeded
from google.protobuf.message import Message
from loopback_peer import Peer, delimited, reference

from briosa import (
    BriosaClient,
    BriosaCompatibilityError,
    BriosaOperationError,
    BriosaProtocolError,
    CollectionItemName,
    CollectionObjectName,
    ExecutionDisposition,
    ItemType,
    MpCompletion,
    MpExecutionState,
    ObjectType,
    OperationFailureKind,
    PointName,
    ReplayGuidance,
    RpcStatusCode,
    TcpFixtureUncertainties,
    Transform,
    UncertaintyCovarianceMatrix,
    Vector,
)
from briosa import instrument_operations_pb2 as instruments
from briosa import operation_outcomes_pb2 as outcomes
from briosa import spatial_analyzer_values_pb2 as values
from briosa.wave_b_operations import InstrumentOperations

CONSTRUCT = "ConstructTcpFixture"
ADD = "AddNominalPointToTcpFixture"
CALCULATE = "CalculateTcpFixtureUncertainties"
COVARIANCE = "GetLastSolvedTcpFixtureUncertaintyCovarianceMatrix"

FIXTURE = CollectionItemName(
    collection_name="Parts", item_name="Tool", item_type=ItemType.TCP_FIXTURE
)
IDENTITY = tuple(float(index % 5 == 0) for index in range(16))
SUCCESS = MpCompletion(state=MpExecutionState.SUCCEEDED, mp_result_code=2)


def call(
    client: BriosaClient, rpc: str, fixture: Any, **options: Any
) -> Awaitable[Any]:
    operations = client.instrument_operations
    if rpc == CONSTRUCT:
        return operations.construct_tcp_fixture(fixture, **options)
    if rpc == ADD:
        return operations.add_nominal_point_to_tcp_fixture(
            fixture, "P", Vector(x=0.0, y=0.0, z=0.0), **options
        )
    if rpc == CALCULATE:
        return operations.calculate_tcp_fixture_uncertainties(
            fixture,
            [PointName(collection_name="", group_name="G", target_name="P")],
            tcp_in_working=Transform(values=IDENTITY),
            **options,
        )
    return operations.get_last_solved_tcp_fixture_uncertainty_covariance_matrix(
        fixture, **options
    )


# The request field that names the fixture: new item tag, retired object tag.
FIELDS = {
    CONSTRUCT: ("requested_tcp_fixture_item", 4, "requested_tcp_fixture", 1),
    ADD: ("tcp_fixture_item", 10, "tcp_fixture", 1),
    CALCULATE: ("tcp_fixture_item", 4, "tcp_fixture", 1),
    COVARIANCE: ("tcp_fixture_item", 2, "tcp_fixture", 1),
}
REQUESTS: dict[str, type[Message]] = {
    CONSTRUCT: instruments.ConstructTcpFixtureRequest,
    ADD: instruments.AddNominalPointToTcpFixtureRequest,
    CALCULATE: instruments.CalculateTcpFixtureUncertaintiesRequest,
    COVARIANCE: instruments.GetLastSolvedTcpFixtureUncertaintyCovarianceMatrixRequest,
}


def constructed(
    item: bytes | None = None, legacy: bytes | None = None, code: int = 2
) -> bytes:
    """Encode a construct reply: object result 1, item result 2, execution 1000."""
    execution = succeeded(code)
    execution.output_retrievals.add(
        field_name="resulting_tcp_fixture_item",
        state=outcomes.OUTPUT_RETRIEVAL_STATE_RETRIEVED,
    )
    if code == 4:
        execution.state = outcomes.MP_EXECUTION_STATE_PARTIAL_SUCCESS
    wire = b"" if legacy is None else delimited(1, legacy)
    if item is not None:
        wire += delimited(2, item)
    return (
        wire
        + instruments.ConstructTcpFixtureResult(execution=execution).SerializeToString()
    )


@pytest.mark.parametrize("code", [2, 4])
async def test_a_constructed_fixture_passes_directly_to_every_consumer(
    peer: Peer, client: BriosaClient, code: int
) -> None:
    peer.replies[CONSTRUCT] = [constructed(reference("Output", "New", 40), code=code)]
    observed: list[MpCompletion] = []
    fixture: CollectionItemName = (
        await client.instrument_operations.construct_tcp_fixture(
            FIXTURE,
            point_match_threshold=0.25,
            replace_existing_tcp_fixture=True,
            on_mp_completion=observed.append,
        )
    )
    # The returned name differs from the request and is the one to pass on.
    assert fixture == CollectionItemName(
        collection_name="Output", item_name="New", item_type=ItemType.TCP_FIXTURE
    )
    assert [completion.mp_result_code for completion in observed] == [code]

    assert await call(client, ADD, fixture) is None
    assert isinstance(await call(client, CALCULATE, fixture), TcpFixtureUncertainties)
    assert isinstance(
        await call(client, COVARIANCE, fixture), UncertaintyCovarianceMatrix
    )

    output = reference("Output", "New", 40)
    zeros = b"".join(bytes([tag << 3 | 1]) + bytes(8) for tag in (1, 2, 3))
    point = delimited(1, b"") + delimited(2, b"G") + delimited(3, b"P")
    transform = struct.pack("<16d", *IDENTITY)
    assert peer.mp_requests() == [
        b"\x11"
        + struct.pack("<d", 0.25)
        + b"\x18\x01"
        + delimited(4, reference("Parts", "Tool", 40)),
        delimited(2, b"P")
        + delimited(3, zeros)
        + b"".join(bytes([tag << 3 | 1]) + bytes(8) for tag in range(4, 10))
        + delimited(10, output),
        # 131 bytes: one packed field of 16 doubles.
        b"\x12\x83\x01\x0a\x80\x01"
        + transform
        + delimited(3, point)
        + delimited(4, output),
        delimited(2, output),
    ]


@pytest.mark.parametrize("rpc", FIELDS)
@pytest.mark.parametrize(
    ("kind", "number"),
    [
        (ItemType.TCP_FIXTURE, 40),
        (ItemType.ELLIPSE, 17),
        (ItemType.PLANE, 26),
        (ItemType.ANY, 1),
        (None, None),
    ],
)
async def test_only_the_item_field_is_sent_with_its_own_number(
    peer: Peer, client: BriosaClient, rpc: str, kind: ItemType | None, number: int
) -> None:
    peer.replies[CONSTRUCT] = [constructed(reference("Parts", "Tool", 40))]
    await call(
        client,
        rpc,
        CollectionItemName(collection_name="", item_name="Tool", item_type=kind),
    )
    (wire,) = peer.mp_requests(rpc)
    field, tag, legacy, legacy_tag = FIELDS[rpc]
    request = REQUESTS[rpc].FromString(wire)
    numbers = request.DESCRIPTOR.fields_by_name
    assert (numbers[field].number, numbers[legacy].number) == (tag, legacy_tag)
    assert not request.HasField(legacy)
    assert request.HasField(field)
    item = getattr(request, field)
    # A blank collection is present. An omitted type stays absent, not zero.
    assert item.HasField("collection_name") and item.collection_name == ""
    assert item.HasField("item_type") is (kind is not None)
    assert item.SerializeToString() == reference("", "Tool", number)


def test_the_two_type_domains_use_the_same_numbers_for_different_types() -> None:
    assert int(values.OBJECT_TYPE_PLANE) == 17
    assert int(values.ITEM_TYPE_ELLIPSE) == 17
    assert values.ITEM_TYPE_PLANE == 26
    assert values.ITEM_TYPE_TCP_FIXTURE == 40
    assert not hasattr(ObjectType, "TCP_FIXTURE")


@pytest.mark.parametrize("rpc", FIELDS)
@pytest.mark.parametrize(
    "fixture",
    [
        CollectionObjectName(
            collection_name="Parts", object_name="Tool", object_type=ObjectType.PLANE
        ),
        CollectionItemName(
            collection_name="Parts",
            item_name="Tool",
            item_type=cast(Any, ObjectType.PLANE),
        ),
        CollectionItemName(
            collection_name="Parts", item_name="Tool", item_type=cast(Any, 40)
        ),
    ],
    ids=["object-reference", "object-type", "number"],
)
async def test_object_inputs_are_refused_before_any_call(
    peer: Peer, client: BriosaClient, rpc: str, fixture: Any
) -> None:
    with pytest.raises(TypeError):
        await call(client, rpc, fixture)
    assert peer.mp_requests() == []


@pytest.mark.parametrize(
    ("number", "kind"),
    [
        (40, ItemType.TCP_FIXTURE),
        (17, ItemType.ELLIPSE),
        (26, ItemType.PLANE),
        (1, ItemType.ANY),
    ],
)
async def test_the_returned_type_is_reported_in_the_item_domain(
    peer: Peer, client: BriosaClient, number: int, kind: ItemType
) -> None:
    peer.replies[CONSTRUCT] = [constructed(reference("Parts", "New", number))]
    assert await call(client, CONSTRUCT, FIXTURE) == CollectionItemName(
        collection_name="Parts", item_name="New", item_type=kind
    )


ITEM = reference("Parts", "New", 40)
LEGACY = reference("Parts", "New", 17)


@pytest.mark.parametrize(
    ("item", "legacy", "diagnostic"),
    [
        (None, None, "required-output-missing:resulting_tcp_fixture_item"),
        (None, LEGACY, "legacy-output-present:resulting_tcp_fixture"),
        (ITEM, LEGACY, "legacy-output-present:resulting_tcp_fixture"),
        (ITEM, b"", "legacy-output-present:resulting_tcp_fixture"),
        (b"", None, "required-domain-field-missing:collection_name"),
        (
            reference(None, "New", 40),
            None,
            "required-domain-field-missing:collection_name",
        ),
        (
            reference("Parts", None, 40),
            None,
            "required-domain-field-missing:item_name",
        ),
        (reference("", "New", 40), None, "tcp-fixture-output-invalid"),
        (reference("Parts", " ", 40), None, "tcp-fixture-output-invalid"),
        (reference("Parts", "New", None), None, "tcp-fixture-output-invalid"),
        (reference("Parts", "New", 0), None, "unknown-enum-value:briosa.ItemType"),
        (reference("Parts", "New", 43), None, "unknown-enum-value:briosa.ItemType"),
        (reference("Parts", "New", 791), None, "unknown-enum-value:briosa.ItemType"),
    ],
)
async def test_an_unusable_result_is_refused_without_a_second_construction(
    peer: Peer,
    client: BriosaClient,
    item: bytes | None,
    legacy: bytes | None,
    diagnostic: str,
) -> None:
    # A replay would find the second reply and succeed.
    peer.replies[CONSTRUCT] = [constructed(item, legacy), constructed(ITEM)]
    observed: list[MpCompletion] = []
    with pytest.raises(BriosaProtocolError) as caught:
        await call(client, CONSTRUCT, FIXTURE, on_mp_completion=observed.append)
    assert caught.value.diagnostic_code == diagnostic
    # The step did complete. The caller learns that before the result fails.
    assert observed == [SUCCESS]
    assert len(peer.mp_requests()) == 1
    assert peer.replies[CONSTRUCT] == [constructed(ITEM)]


@pytest.mark.parametrize("code", [2, 4])
@pytest.mark.parametrize(
    "change",
    [
        "missing",
        "duplicate",
        "legacy",
        "not-attempted",
        "failed",
        "diagnostic",
        "empty",
    ],
)
async def test_a_valid_item_needs_one_clean_retrieval_after_completion(
    peer: Peer, client: BriosaClient, code: int, change: str
) -> None:
    reply = instruments.ConstructTcpFixtureResult.FromString(
        constructed(ITEM, code=code)
    )
    rows = reply.execution.output_retrievals
    if change == "missing":
        del rows[:]
    elif change == "duplicate":
        rows.add().CopyFrom(rows[0])
    elif change == "legacy":
        rows[0].field_name = "resulting_tcp_fixture"
    elif change == "not-attempted":
        rows[0].state = outcomes.OUTPUT_RETRIEVAL_STATE_NOT_ATTEMPTED
    elif change == "failed":
        rows[0].state = outcomes.OUTPUT_RETRIEVAL_STATE_FAILED
    else:
        rows[0].diagnostic_code = (
            "" if change == "empty" else "sdk-output-getter-refused"
        )
    peer.replies[CONSTRUCT] = [reply.SerializeToString(), constructed(ITEM)]
    observed: list[MpCompletion] = []
    with pytest.raises(BriosaProtocolError) as caught:
        await call(client, CONSTRUCT, FIXTURE, on_mp_completion=observed.append)
    assert caught.value.diagnostic_code == "tcp-fixture-retrieval-invalid"
    assert [completion.mp_result_code for completion in observed] == [code]
    assert len(peer.mp_requests()) == 1
    assert peer.replies[CONSTRUCT] == [constructed(ITEM)]


def failure(rpc: str, *, completed: bool) -> outcomes.OperationError:
    error = outcomes.OperationError(
        operation_id=f"instrument_operations.{rpc}",
        kind=(
            outcomes.OPERATION_FAILURE_KIND_OUTPUT_RETRIEVAL_FAILURE
            if completed
            else outcomes.OPERATION_FAILURE_KIND_WORKER_FAILURE
        ),
        diagnostic_code="portable-failure",
        worker_generation=1,
        recovery_guidance=outcomes.RECOVERY_GUIDANCE_NONE,
        replay_safety=outcomes.REPLAY_SAFETY_UNSAFE,
        execution_disposition=(
            outcomes.EXECUTION_DISPOSITION_COMPLETED
            if completed
            else outcomes.EXECUTION_DISPOSITION_STARTED_OUTCOME_UNKNOWN
        ),
        replay_guidance=outcomes.REPLAY_GUIDANCE_DO_NOT_REPLAY,
    )
    if completed:
        execution = succeeded()
        execution.output_retrievals.add(
            field_name="resulting_tcp_fixture_item",
            state=outcomes.OUTPUT_RETRIEVAL_STATE_FAILED,
            diagnostic_code="sdk-output-collection-item-type-omitted",
        )
        error.mp_execution.CopyFrom(execution)
    return error


@pytest.mark.parametrize("completed", [True, False], ids=["completed", "unknown"])
@pytest.mark.parametrize("rpc", FIELDS)
async def test_a_failure_keeps_its_evidence_and_is_never_replayed(
    peer: Peer, client: BriosaClient, rpc: str, completed: bool
) -> None:
    peer.replies[rpc] = [failure(rpc, completed=completed)]
    observed: list[MpCompletion] = []
    with pytest.raises(BriosaOperationError) as caught:
        await call(client, rpc, FIXTURE, on_mp_completion=observed.append)
    assert observed == []
    assert len(peer.mp_requests()) == 1
    reported = caught.value.failure
    assert reported.replay_guidance is ReplayGuidance.DO_NOT_REPLAY
    if completed:
        assert caught.value.status_code is RpcStatusCode.DATA_LOSS
        assert reported.kind is OperationFailureKind.OUTPUT_RETRIEVAL_FAILURE
        assert reported.execution_disposition is ExecutionDisposition.COMPLETED
        assert reported.mp_execution is not None
        assert reported.mp_execution.mp_result_code == 2
        (row,) = reported.mp_execution.output_retrievals
        assert row.field_name == "resulting_tcp_fixture_item"
        assert row.diagnostic_code == "sdk-output-collection-item-type-omitted"
    else:
        assert caught.value.status_code is RpcStatusCode.UNAVAILABLE
        assert reported.execution_disposition is (
            ExecutionDisposition.STARTED_OUTCOME_UNKNOWN
        )


async def test_a_revision_zero_server_is_rejected_before_any_lifecycle_call(
    peer: Peer,
) -> None:
    peer.revision = 0
    briosa = BriosaClient(_server_launcher=cast(Any, peer))
    try:
        with pytest.raises(
            BriosaCompatibilityError, match="server-contract-incompatible"
        ):
            await briosa.start()
    finally:
        await briosa.aclose()
    assert peer.calls
    assert {path.split("/")[1] for path, _ in peer.calls} == {"briosa.DiscoveryService"}


def test_the_public_annotations_use_item_references() -> None:
    for name, parameter in {
        "construct_tcp_fixture": "requested_tcp_fixture",
        "add_nominal_point_to_tcp_fixture": "tcp_fixture",
        "calculate_tcp_fixture_uncertainties": "tcp_fixture",
        "get_last_solved_tcp_fixture_uncertainty_covariance_matrix": "tcp_fixture",
    }.items():
        hints = get_type_hints(getattr(InstrumentOperations, name))
        assert hints[parameter] is CollectionItemName
    construct = get_type_hints(InstrumentOperations.construct_tcp_fixture)
    assert construct["return"] is CollectionItemName
