"""Serialized GetRelationshipAssociatedData calls through the public client."""

from collections.abc import AsyncIterator
from typing import Any, cast

import grpc
import pytest
import pytest_asyncio
from facade_support import FakeRpcError, RecordingTransport, started_client, succeeded

from briosa import (
    BriosaClient,
    BriosaOperationError,
    BriosaProtocolError,
    CollectionItemName,
    ExecutionDisposition,
    ItemType,
    MpCompletion,
    MpExecutionState,
    OperationFailureKind,
    OutputRetrievalDetails,
    OutputRetrievalState,
    RelationshipAssociatedData,
    RelationshipAssociatedDataRead,
    ReplayGuidance,
    RpcStatusCode,
)
from briosa import operation_outcomes_pb2 as outcomes
from briosa import relationship_operations_pb2 as wire
from briosa import spatial_analyzer_values_pb2 as values

PATH = "/briosa.RelationshipOperations/GetRelationshipAssociatedData"
NAME = CollectionItemName(
    collection_name="C", item_name="R", item_type=ItemType.RELATIONSHIP
)
FIELDS = (
    "relationship_type",
    "individual_points",
    "point_groups",
    "point_clouds",
    "objects",
)
REFUSED = "sdk-output-getter-refused"
FAILURE = "sdk-output-retrieval-failed"
SUCCESS = MpCompletion(state=MpExecutionState.SUCCEEDED, mp_result_code=2)


@pytest_asyncio.fixture
async def session() -> AsyncIterator[tuple[BriosaClient, RecordingTransport]]:
    transport = RecordingTransport()
    client = await started_client(transport)
    try:
        yield client, transport
    finally:
        await client.aclose()


def reply(
    *, refused: bool = False, code: int = 2
) -> wire.GetRelationshipAssociatedDataResult:
    result = wire.GetRelationshipAssociatedDataResult(execution=succeeded(code))
    if code == 4:
        result.execution.state = outcomes.MP_EXECUTION_STATE_PARTIAL_SUCCESS
    result.associated_data.relationship_type = "Plane Fit"
    for target in ("B", "A", "B"):
        result.associated_data.individual_points.add(
            collection_name="C", group_name="G", target_name=target
        )
    for name in FIELDS:
        row = result.execution.output_retrievals.add(
            field_name=name, state=outcomes.OUTPUT_RETRIEVAL_STATE_RETRIEVED
        )
        if refused and name in FIELDS[2:]:
            row.state = outcomes.OUTPUT_RETRIEVAL_STATE_FAILED
            row.diagnostic_code = REFUSED
    return result


def queue(
    transport: RecordingTransport, result: wire.GetRelationshipAssociatedDataResult
) -> None:
    transport.queue(
        PATH,
        wire.GetRelationshipAssociatedDataResult.FromString(result.SerializeToString()),
    )


def flags(transport: RecordingTransport) -> list[bool | None]:
    sent = []
    for path, message, _ in transport.requests:
        assert path == PATH
        request = wire.GetRelationshipAssociatedDataRequest.FromString(
            message.SerializeToString()
        )
        assert request.relationship_name == values.CollectionItemName(
            collection_name="C", item_name="R", item_type=values.ITEM_TYPE_RELATIONSHIP
        )
        sent.append(
            request.allow_partial_results
            if request.HasField("allow_partial_results")
            else None
        )
    return sent


async def test_opt_in_is_local_and_distinguishes_unavailable_from_empty(
    session: tuple[BriosaClient, RecordingTransport],
) -> None:
    client, transport = session
    for result in (reply(), reply(refused=True), reply(), reply(), reply()):
        queue(transport, result)
    observed: list[MpCompletion] = []
    read = client.get_relationship_associated_data
    first: RelationshipAssociatedData = await read(NAME)
    partial: RelationshipAssociatedDataRead = await read(
        NAME, allow_partial_results=True, on_mp_completion=observed.append
    )
    strict: RelationshipAssociatedData = await read(NAME, allow_partial_results=False)
    complete: RelationshipAssociatedDataRead = await read(
        NAME, allow_partial_results=True
    )
    last: RelationshipAssociatedData = await read(relationship_name=NAME)
    assert flags(transport) == [None, True, False, True, None]
    assert observed == [SUCCESS]
    assert isinstance(first, RelationshipAssociatedData)
    assert first == strict == last
    assert isinstance(partial, RelationshipAssociatedDataRead)
    assert partial.relationship_type == complete.relationship_type == "Plane Fit"
    assert partial.individual_points == complete.individual_points
    assert [p.target_name for p in partial.individual_points] == ["B", "A", "B"]
    assert partial.point_groups is partial.point_clouds is partial.objects is None
    assert complete.point_groups == complete.point_clouds == complete.objects == ()
    assert complete.output_retrievals == tuple(
        OutputRetrievalDetails(field_name=name, state=OutputRetrievalState.RETRIEVED)
        for name in FIELDS
    )
    assert partial.output_retrievals == complete.output_retrievals[:2] + tuple(
        OutputRetrievalDetails(
            field_name=name, state=OutputRetrievalState.FAILED, diagnostic_code=REFUSED
        )
        for name in FIELDS[2:]
    )


@pytest.mark.parametrize("code", [2, 4])
@pytest.mark.parametrize("value", ["", " "])
@pytest.mark.parametrize("opt_in", [False, True])
async def test_all_retrieved_preserves_blank_values(
    session: tuple[BriosaClient, RecordingTransport],
    code: int,
    value: str,
    opt_in: bool,
) -> None:
    client, transport = session
    response = reply(code=code)
    response.associated_data.relationship_type = value
    response.associated_data.individual_points[0].target_name = value
    queue(transport, response)
    result = await client.get_relationship_associated_data(
        NAME, allow_partial_results=opt_in
    )
    assert result.relationship_type == value
    assert result.individual_points[0].target_name == value


@pytest.mark.parametrize("value", ["\x1c", "\ufeff"])
async def test_nonblank_values_follow_server_whitespace_rules(
    session: tuple[BriosaClient, RecordingTransport],
    value: str,
) -> None:
    client, transport = session
    response = reply(refused=True)
    response.associated_data.relationship_type = value
    response.associated_data.individual_points[1].target_name = value
    queue(transport, response)
    result = await client.get_relationship_associated_data(
        NAME, allow_partial_results=True
    )
    assert result.relationship_type == value
    assert result.individual_points[1].target_name == value
    assert result.objects is None


@pytest.mark.parametrize("opt_in", [False, True])
async def test_complete_mp4_keeps_values_and_observer(
    session: tuple[BriosaClient, RecordingTransport],
    opt_in: bool,
) -> None:
    client, transport = session
    response = reply(code=4)
    data = response.associated_data
    data.ClearField("individual_points")
    data.point_groups.add(
        collection_name="C", object_name="G", object_type=values.OBJECT_TYPE_POINT_GROUP
    )
    data.point_clouds.add(
        collection_name="C", object_name="Cloud", object_type=values.OBJECT_TYPE_CLOUD
    )
    for name in ("Z", "X", "Z"):
        data.objects.add(
            collection_name="C", object_name=name, object_type=values.OBJECT_TYPE_PLANE
        )
    queue(transport, response)
    observed: list[MpCompletion] = []
    result: (
        RelationshipAssociatedData | RelationshipAssociatedDataRead
    ) = await client.get_relationship_associated_data(
        NAME, allow_partial_results=opt_in, on_mp_completion=observed.append
    )
    assert isinstance(result, RelationshipAssociatedDataRead) is opt_in
    assert not result.individual_points
    assert result.point_groups and result.point_groups[0].object_name == "G"
    assert result.point_clouds and result.point_clouds[0].object_name == "Cloud"
    assert result.objects and [o.object_name for o in result.objects] == ["Z", "X", "Z"]
    assert observed == [
        MpCompletion(state=MpExecutionState.PARTIAL_SUCCESS, mp_result_code=4)
    ]
    assert flags(transport) == [opt_in]


async def test_strict_and_older_server_failures_are_not_retried(
    session: tuple[BriosaClient, RecordingTransport],
) -> None:
    client, transport = session
    execution = reply(refused=True).execution
    for row in execution.output_retrievals[2:]:
        row.diagnostic_code = FAILURE
    error = outcomes.OperationError(
        operation_id="relationship_operations.get_relationship_associated_data",
        kind=outcomes.OPERATION_FAILURE_KIND_OUTPUT_RETRIEVAL_FAILURE,
        diagnostic_code=FAILURE,
        execution_disposition=outcomes.EXECUTION_DISPOSITION_COMPLETED,
        replay_guidance=outcomes.REPLAY_GUIDANCE_DO_NOT_REPLAY,
        mp_execution=execution,
    )
    observed: list[MpCompletion] = []
    for option in (None, False, True):
        transport.queue(
            PATH,
            FakeRpcError(
                grpc.StatusCode.DATA_LOSS,
                (("briosa-operation-error-bin", error.SerializeToString()),),
            ),
        )
        with pytest.raises(BriosaOperationError) as caught:
            if option is None:
                await client.get_relationship_associated_data(
                    NAME, on_mp_completion=observed.append
                )
            else:
                await client.get_relationship_associated_data(
                    NAME, allow_partial_results=option, on_mp_completion=observed.append
                )
        assert caught.value.status_code is RpcStatusCode.DATA_LOSS
        failure = caught.value.failure
        assert failure.kind is OperationFailureKind.OUTPUT_RETRIEVAL_FAILURE
        assert failure.diagnostic_code == FAILURE
        assert failure.execution_disposition is ExecutionDisposition.COMPLETED
        assert failure.replay_guidance is ReplayGuidance.DO_NOT_REPLAY
        assert failure.mp_execution is not None
        assert [r.diagnostic_code for r in failure.mp_execution.output_retrievals] == [
            None,
            None,
            FAILURE,
            FAILURE,
            FAILURE,
        ]
    assert observed == []
    assert flags(transport) == [None, False, True]


async def test_only_explicit_boolean_true_can_enable_partial_results(
    session: tuple[BriosaClient, RecordingTransport],
) -> None:
    client, transport = session
    read = cast(Any, client.get_relationship_associated_data)
    with pytest.raises(TypeError):
        await read(NAME, True)
    for value in (1, 0, "true", [], object()):
        with pytest.raises(TypeError):
            await read(NAME, allow_partial_results=value)
    assert transport.requests == []


@pytest.mark.parametrize("option", [None, False, True])
@pytest.mark.parametrize(
    "case",
    [
        "refused",
        "absent-target",
        "no-rows",
        "missing",
        "extra",
        "duplicate",
        "order",
        "diagnostic",
        "empty-diagnostic",
        "state",
        "no-data",
    ],
)
async def test_reject_inconsistent_success(
    session: tuple[BriosaClient, RecordingTransport],
    option: bool | None,
    case: str,
) -> None:
    client, transport = session
    response = reply(refused=case == "refused")
    rows = response.execution.output_retrievals
    if case == "refused":
        # Even an opted-in call must reject a different combination of refusals.
        if option:
            rows[3].state = outcomes.OUTPUT_RETRIEVAL_STATE_RETRIEVED
            rows[3].ClearField("diagnostic_code")
    elif case == "absent-target":
        response.associated_data.individual_points[0].ClearField("target_name")
    elif case == "no-rows":
        response.execution.ClearField("output_retrievals")
    elif case == "missing":
        del rows[-1]
    elif case == "extra":
        rows.add().CopyFrom(rows[0])
    elif case == "duplicate":
        rows[1].field_name = rows[0].field_name
    elif case == "order":
        rows[0].field_name, rows[1].field_name = rows[1].field_name, rows[0].field_name
    elif case == "diagnostic":
        rows[4].diagnostic_code = REFUSED
    elif case == "empty-diagnostic":
        rows[0].diagnostic_code = ""
    elif case == "state":
        rows[0].state = outcomes.OUTPUT_RETRIEVAL_STATE_NOT_ATTEMPTED
    elif case == "no-data":
        response.ClearField("associated_data")
    queue(transport, response)
    observed: list[MpCompletion] = []
    with pytest.raises(BriosaProtocolError):
        if option is None:
            await client.get_relationship_associated_data(
                NAME, on_mp_completion=observed.append
            )
        else:
            await client.get_relationship_associated_data(
                NAME, allow_partial_results=option, on_mp_completion=observed.append
            )
    assert observed == [SUCCESS]
    assert flags(transport) == [option]


@pytest.mark.parametrize(
    "case",
    [
        "mp4",
        "wrong-code",
        "missing-code",
        "blank-type",
        "no-points",
        "blank-target",
        "missing-target",
        "missing-row",
        "wrong-name",
        "first-failed",
        "diagnostic",
        "missing-diagnostic",
        "wrong-diagnostic",
        "wrong-state",
        "unknown-state",
        *FIELDS[2:],
    ],
)
async def test_reject_unreviewed_refusals(
    session: tuple[BriosaClient, RecordingTransport],
    case: str,
) -> None:
    client, transport = session
    response = reply(refused=True, code=4 if case == "mp4" else 2)
    rows = response.execution.output_retrievals
    data = response.associated_data
    if case == "wrong-code":
        response.execution.mp_result_code = 3
    elif case == "missing-code":
        response.execution.ClearField("mp_result_code")
    elif case == "blank-type":
        data.relationship_type = " \u0085 "
    elif case == "no-points":
        data.ClearField("individual_points")
    elif case == "blank-target":
        data.individual_points[1].target_name = "  "
    elif case == "missing-target":
        data.individual_points[1].ClearField("target_name")
    elif case == "missing-row":
        del rows[0]
    elif case == "wrong-name":
        rows[4].field_name = "other"
    elif case == "first-failed":
        rows[0].state = outcomes.OUTPUT_RETRIEVAL_STATE_FAILED
        rows[0].diagnostic_code = REFUSED
    elif case == "diagnostic":
        rows[1].diagnostic_code = ""
    elif case == "missing-diagnostic":
        rows[2].ClearField("diagnostic_code")
    elif case == "wrong-diagnostic":
        rows[3].diagnostic_code = FAILURE
    elif case == "wrong-state":
        rows[4].state = outcomes.OUTPUT_RETRIEVAL_STATE_NOT_ATTEMPTED
    elif case == "unknown-state":
        rows[4].state = cast(Any, 99)
    elif case in FIELDS[2:]:
        getattr(data, case).add(
            collection_name="C", object_name="O", object_type=values.OBJECT_TYPE_PLANE
        )
    queue(transport, response)
    with pytest.raises(BriosaProtocolError):
        await client.get_relationship_associated_data(NAME, allow_partial_results=True)
    assert flags(transport) == [True]
