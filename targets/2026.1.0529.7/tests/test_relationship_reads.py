"""Serialized GetRelationshipAssociatedData calls through the public client."""

from collections.abc import AsyncIterator
from dataclasses import FrozenInstanceError
from types import UnionType
from typing import Any, cast, get_args, get_origin, get_type_hints

import grpc
import pytest
import pytest_asyncio
from facade_support import FakeRpcError, RecordingTransport, started_client, succeeded

from briosa import (
    BriosaClient,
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
    OutputRetrievalDetails,
    OutputRetrievalState,
    PointName,
    PointsToPointsRelationshipAssociatedData,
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
    for target in ("B", "A", "B", "C"):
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
    assert [p.target_name for p in partial.individual_points] == ["B", "A", "B", "C"]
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
    for name in ("Z", "X", "Z", "Y"):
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
    assert result.objects and [o.object_name for o in result.objects] == [
        "Z",
        "X",
        "Z",
        "Y",
    ]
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


POINTS = [
    PointName(collection_name="C", group_name="G", target_name=target)
    for target in ("B", "A", "B", "C")
]
GROUPS = [
    CollectionObjectName(
        collection_name="C", object_name=name, object_type=ObjectType.POINT_GROUP
    )
    for name in ("G", "B", "G", "D")
]
CLOUDS = [
    CollectionObjectName(
        collection_name="C", object_name=name, object_type=ObjectType.CLOUD
    )
    for name in ("Cloud", "A", "Cloud", "B")
]
OBJECTS = [
    CollectionObjectName(
        collection_name="C", object_name=name, object_type=ObjectType.PLANE
    )
    for name in ("Z", "X", "Z", "Y")
]
COLLECTIONS = FIELDS[1:]
EXPECTED: dict[str, list[Any]] = dict(
    zip(COLLECTIONS, (POINTS, GROUPS, CLOUDS, OBJECTS), strict=True)
)


def reply_with(*names: str) -> wire.GetRelationshipAssociatedDataResult:
    """Answer with only the named collections populated."""
    response = reply()
    data = response.associated_data
    if "individual_points" not in names:
        data.ClearField("individual_points")
    if "point_groups" in names:
        for name in ("G", "B", "G", "D"):
            data.point_groups.add(
                collection_name="C",
                object_name=name,
                object_type=values.OBJECT_TYPE_POINT_GROUP,
            )
    if "point_clouds" in names:
        for name in ("Cloud", "A", "Cloud", "B"):
            data.point_clouds.add(
                collection_name="C",
                object_name=name,
                object_type=values.OBJECT_TYPE_CLOUD,
            )
    if "objects" in names:
        for name in ("Z", "X", "Z", "Y"):
            data.objects.add(
                collection_name="C",
                object_name=name,
                object_type=values.OBJECT_TYPE_PLANE,
            )
    return response


def matches_hint(value: object, hint: object) -> bool:
    """Check the exact container, unlike the looser response mapping check."""
    if get_origin(hint) is UnionType:
        return any(matches_hint(value, option) for option in get_args(hint))
    return type(value) is (get_origin(hint) or hint)


@pytest.mark.parametrize(
    "populated", [(), *((name,) for name in COLLECTIONS), COLLECTIONS]
)
async def test_returned_collections_match_their_declared_types(
    session: tuple[BriosaClient, RecordingTransport],
    populated: tuple[str, ...],
) -> None:
    client, transport = session
    for _ in range(4):
        queue(transport, reply_with(*populated))
    strict = [
        await client.get_relationship_associated_data(NAME),
        await client.get_relationship_associated_data(NAME, allow_partial_results=None),
        await client.get_relationship_associated_data(
            NAME, allow_partial_results=False
        ),
    ]
    opted_in = await client.get_relationship_associated_data(
        NAME, allow_partial_results=True
    )
    # One request each. No call replays or falls back to another read.
    assert flags(transport) == [None, None, False, True]

    for name in COLLECTIONS:
        expected = EXPECTED[name] if name in populated else []
        for result in strict:
            assert type(result) is RelationshipAssociatedData
            assert type(getattr(result, name)) is list
            assert getattr(result, name) == expected
        assert type(getattr(opted_in, name)) is tuple
        assert getattr(opted_in, name) == tuple(expected)
    fresh = [getattr(result, name) for result in strict for name in COLLECTIONS]
    assert len({id(collection) for collection in fresh}) == len(fresh)

    for returned in (strict[0], opted_in):
        hints = get_type_hints(type(returned))
        wrong = [
            name
            for name in COLLECTIONS
            if not matches_hint(getattr(returned, name), hints[name])
        ]
        assert wrong == []


def test_strict_and_opted_in_results_declare_different_collections() -> None:
    assert get_type_hints(RelationshipAssociatedData) == {
        "relationship_type": str,
        "individual_points": list[PointName],
        "point_groups": list[CollectionObjectName],
        "point_clouds": list[CollectionObjectName],
        "objects": list[CollectionObjectName],
    }
    assert get_type_hints(RelationshipAssociatedDataRead) == {
        "relationship_type": str,
        "individual_points": tuple[PointName, ...],
        "point_groups": tuple[CollectionObjectName, ...] | None,
        "point_clouds": tuple[CollectionObjectName, ...] | None,
        "objects": tuple[CollectionObjectName, ...] | None,
        "output_retrievals": tuple[OutputRetrievalDetails, ...],
    }


async def test_typed_callers_use_strict_collections_as_lists(
    session: tuple[BriosaClient, RecordingTransport],
) -> None:
    """Mypy checks this consumer. Lists are invariant, so each type is exact."""
    client, transport = session
    queue(transport, reply_with(*COLLECTIONS))
    result = await client.get_relationship_associated_data(NAME)
    points: list[PointName] = result.individual_points
    groups: list[CollectionObjectName] = result.point_groups
    clouds: list[CollectionObjectName] = result.point_clouds
    objects: list[CollectionObjectName] = result.objects

    points.sort(key=lambda point: point.target_name or "")
    groups.extend(clouds)
    clouds.clear()
    objects.append(GROUPS[0])
    assert [point.target_name for point in result.individual_points] == [
        "A",
        "B",
        "B",
        "C",
    ]
    assert result.point_groups == GROUPS + CLOUDS
    assert result.point_clouds == []
    assert result.objects == [*OBJECTS, GROUPS[0]]

    # Callers that need a tuple convert. Mypy now rejects the old assumption.
    converted: tuple[CollectionObjectName, ...] = tuple(result.objects)
    assumed: tuple[CollectionObjectName, ...] = result.objects  # type: ignore[assignment]
    assert converted == tuple(assumed)

    # Freezing covers the fields, not the lists, so the result has no hash.
    with pytest.raises(FrozenInstanceError):
        result.objects = []  # type: ignore[misc]
    with pytest.raises(TypeError, match="unhashable"):
        hash(result)
    assert flags(transport) == [None]


async def test_typed_callers_keep_tuples_from_opted_in_reads(
    session: tuple[BriosaClient, RecordingTransport],
) -> None:
    client, transport = session
    queue(transport, reply_with(*COLLECTIONS))
    queue(transport, reply(refused=True))
    complete = await client.get_relationship_associated_data(
        NAME, allow_partial_results=True
    )
    partial = await client.get_relationship_associated_data(
        NAME, allow_partial_results=True
    )
    points: tuple[PointName, ...] = partial.individual_points
    groups: tuple[CollectionObjectName, ...] | None = partial.point_groups
    assert points == complete.individual_points == tuple(POINTS)
    assert complete.point_groups == tuple(GROUPS)
    assert groups is partial.point_clouds is partial.objects is None
    assert len({complete, partial}) == 2
    assert flags(transport) == [True, True]


def test_direct_construction_keeps_the_supplied_collections() -> None:
    listed = RelationshipAssociatedData(
        relationship_type="Plane Fit",
        individual_points=POINTS,
        point_groups=GROUPS,
        point_clouds=CLOUDS,
        objects=OBJECTS,
    )
    for name in COLLECTIONS:
        assert getattr(listed, name) is EXPECTED[name]
    with pytest.raises(TypeError, match="unhashable"):
        hash(listed)

    # Mypy rejects tuples here, but the constructor still neither checks nor
    # converts them, so existing callers keep their values and their hash.
    untyped = cast(Any, RelationshipAssociatedData)
    tuples = {name: tuple(EXPECTED[name]) for name in COLLECTIONS}
    supplied = untyped(relationship_type="Plane Fit", **tuples)
    for name in COLLECTIONS:
        assert getattr(supplied, name) is tuples[name]
    assert hash(supplied) == hash(("Plane Fit", *tuples.values()))
    assert supplied != listed


def test_direct_point_pair_construction_preserves_identity_and_hash_behavior() -> None:
    nominal = list(POINTS)
    actual: list[PointName] = []
    listed = PointsToPointsRelationshipAssociatedData(
        nominal_points=nominal, actual_points=actual
    )
    assert listed.nominal_points is nominal
    assert listed.actual_points is actual
    with pytest.raises(TypeError, match="unhashable"):
        hash(listed)

    # Code written against the older annotations can supply tuples.
    build = cast(Any, PointsToPointsRelationshipAssociatedData)
    original = tuple(nominal)
    measured = tuple(reversed(nominal))
    legacy = build(nominal_points=original, actual_points=measured)
    assert legacy.nominal_points is original
    assert legacy.actual_points is measured
    assert legacy != listed
    assert hash(legacy) == hash((original, measured))
    with pytest.raises(TypeError, match="unhashable"):
        hash(build(nominal_points=original, actual_points=actual))


@pytest.mark.parametrize("populated", [False, True])
async def test_point_pair_collections_are_lists(
    session: tuple[BriosaClient, RecordingTransport], populated: bool
) -> None:
    client, transport = session
    path = "/briosa.RelationshipOperations/GetPointsToPointsRelationshipAssociatedData"
    response = wire.GetPointsToPointsRelationshipAssociatedDataResult(
        execution=succeeded()
    )
    data = response.associated_data
    data.SetInParent()
    for name, points in (
        ("nominal_points", data.nominal_points),
        ("actual_points", data.actual_points),
    ):
        response.execution.output_retrievals.add(
            field_name=name, state=outcomes.OUTPUT_RETRIEVAL_STATE_RETRIEVED
        )
        if populated:
            for target in (
                ("B", "A", "B", "C")
                if name == "nominal_points"
                else ("A", "B", "C", "B")
            ):
                points.add(collection_name="C", group_name="G", target_name=target)
    transport.queue(path, type(response).FromString(response.SerializeToString()))
    result = await client.get_points_to_points_relationship_associated_data(NAME)
    assert [req[0] for req in transport.requests] == [path]
    nominal: list[PointName] = result.nominal_points
    actual: list[PointName] = result.actual_points
    assert nominal == (POINTS if populated else [])
    assert actual == ([POINTS[1], POINTS[0], POINTS[3], POINTS[2]] if populated else [])
    assert actual is not nominal
    assert get_type_hints(type(result)) == {
        "nominal_points": list[PointName],
        "actual_points": list[PointName],
    }
