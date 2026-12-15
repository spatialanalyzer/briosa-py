"""Serialized replies for operations that return one collection directly."""

from collections.abc import AsyncIterator
from typing import Any, get_type_hints

import grpc
import pytest
import pytest_asyncio
from facade_support import FakeRpcError, RecordingTransport, started_client, succeeded
from google.protobuf.message import Message

from briosa import (
    BriosaClient,
    BriosaOperationError,
    CollectionItemName,
    CollectionObjectName,
    ExecutionDisposition,
    ItemType,
    MpCompletion,
    MpExecutionState,
    ObjectType,
    PointName,
    ReplayGuidance,
)
from briosa import operation_outcomes_pb2 as outcomes
from briosa import relationship_operations_pb2 as relationships
from briosa import spatial_analyzer_values_pb2 as values
from briosa.wave_b_operations import WAVE_B_OPERATIONS

CRITERIA = "get_geom_relationship_criteria_name_list"
MAPPED = "get_objects_from_points_to_objects_map_point_list"
RESOLVED = "filter_clouds_to_vector_groups_resolve_clouds"
PATHS = {
    CRITERIA: "/briosa.RelationshipOperations/GetGeomRelationshipCriteriaNameList",
    MAPPED: "/briosa.RelationshipOperations/GetObjectsFromPointsToObjectsMapPointList",
}
HINTS: dict[str, object] = {
    CRITERIA: list[str],
    MAPPED: list[CollectionObjectName],
}
RELATIONSHIP = CollectionItemName(
    collection_name="C", item_name="R", item_type=ItemType.RELATIONSHIP
)
POINTS = [
    PointName(collection_name="C", group_name="G", target_name=target)
    for target in ("B", "A", "B")
]
NAMES = ("Z", "A", "Z")
SUCCESS = MpCompletion(state=MpExecutionState.SUCCEEDED, mp_result_code=2)


def objects(kind: ObjectType, *names: str) -> list[CollectionObjectName]:
    return [
        CollectionObjectName(collection_name="C", object_name=name, object_type=kind)
        for name in names
    ]


ARGUMENTS: dict[str, dict[str, Any]] = {
    CRITERIA: {"relationship_name": RELATIONSHIP},
    MAPPED: {"points_to_objects_map_name": "M", "points": POINTS},
}
REQUESTS: dict[str, Message] = {
    CRITERIA: relationships.GetGeomRelationshipCriteriaNameListRequest(
        relationship_name=values.CollectionItemName(
            collection_name="C", item_name="R", item_type=values.ITEM_TYPE_RELATIONSHIP
        ),
        include_all_criteria=False,
    ),
    MAPPED: relationships.GetObjectsFromPointsToObjectsMapPointListRequest(
        points_to_objects_map_name="M",
        points=[
            values.PointName(collection_name="C", group_name="G", target_name=target)
            for target in ("B", "A", "B")
        ],
    ),
}


@pytest_asyncio.fixture
async def session() -> AsyncIterator[tuple[BriosaClient, RecordingTransport]]:
    transport = RecordingTransport()
    client = await started_client(transport)
    try:
        yield client, transport
    finally:
        await client.aclose()


def queue(transport: RecordingTransport, method: str, *names: str) -> None:
    """Queue a reply that has been through the wire format."""
    response: Message
    if method == CRITERIA:
        response = relationships.GetGeomRelationshipCriteriaNameListResult(
            execution=succeeded(), criteria_name_list=names
        )
    else:
        response = relationships.GetObjectsFromPointsToObjectsMapPointListResult(
            execution=succeeded()
        )
        for name in names:
            response.objects.add(
                collection_name="C",
                object_name=name,
                object_type=values.OBJECT_TYPE_PLANE,
            )
    transport.queue(
        PATHS[method], type(response).FromString(response.SerializeToString())
    )


def expected(method: str, *names: str) -> list[Any]:
    if method == CRITERIA:
        return list(names)
    return objects(ObjectType.PLANE, *names)


@pytest.mark.parametrize("method", PATHS)
def test_direct_results_declare_lists(method: str) -> None:
    assert get_type_hints(getattr(BriosaClient, method))["return"] == HINTS[method]


@pytest.mark.parametrize("names", [(), NAMES])
@pytest.mark.parametrize("method", PATHS)
async def test_direct_results_are_fresh_lists(
    session: tuple[BriosaClient, RecordingTransport],
    method: str,
    names: tuple[str, ...],
) -> None:
    client, transport = session
    queue(transport, method, *names)
    queue(transport, method, *names)
    observed: list[MpCompletion] = []
    call = getattr(client, method)
    first = await call(**ARGUMENTS[method])
    second = await call(**ARGUMENTS[method], on_mp_completion=observed.append)

    assert type(first) is type(second) is list
    assert first == second == expected(method, *names)
    first.append("changed")
    assert second == expected(method, *names)
    with pytest.raises(TypeError, match="unhashable"):
        hash(second)

    assert observed == [SUCCESS]
    assert [(path, request) for path, request, _ in transport.requests] == [
        (PATHS[method], REQUESTS[method])
    ] * 2


async def test_criteria_option_is_sent(
    session: tuple[BriosaClient, RecordingTransport],
) -> None:
    client, transport = session
    queue(transport, CRITERIA, *NAMES)
    names = await client.get_geom_relationship_criteria_name_list(
        RELATIONSHIP, include_all_criteria=True
    )
    assert names == list(NAMES)
    request = transport.last_request(PATHS[CRITERIA])
    assert isinstance(request, relationships.GetGeomRelationshipCriteriaNameListRequest)
    assert request.include_all_criteria is True
    assert len(transport.requests) == 1


@pytest.mark.parametrize("method", PATHS)
async def test_failed_direct_reads_are_not_replayed(
    session: tuple[BriosaClient, RecordingTransport], method: str
) -> None:
    client, transport = session
    error = outcomes.OperationError(
        operation_id=method,
        kind=outcomes.OPERATION_FAILURE_KIND_OUTPUT_RETRIEVAL_FAILURE,
        diagnostic_code="sdk-output-retrieval-failed",
        execution_disposition=outcomes.EXECUTION_DISPOSITION_COMPLETED,
        replay_guidance=outcomes.REPLAY_GUIDANCE_DO_NOT_REPLAY,
        mp_execution=succeeded(),
    )
    transport.queue(
        PATHS[method],
        FakeRpcError(
            grpc.StatusCode.DATA_LOSS,
            (("briosa-operation-error-bin", error.SerializeToString()),),
        ),
    )
    # A replay would find this reply and succeed.
    queue(transport, method, *NAMES)
    with pytest.raises(BriosaOperationError) as caught:
        await getattr(client, method)(**ARGUMENTS[method])
    failure = caught.value.failure
    assert failure.execution_disposition is ExecutionDisposition.COMPLETED
    assert failure.replay_guidance is ReplayGuidance.DO_NOT_REPLAY
    assert len(transport.requests) == 1


async def test_typed_callers_use_direct_results_as_lists(
    session: tuple[BriosaClient, RecordingTransport],
) -> None:
    """Mypy checks this consumer. Lists are invariant, so each type is exact."""
    client, transport = session
    for method in PATHS:
        queue(transport, method, *NAMES)
    criteria: list[str] = await client.get_geom_relationship_criteria_name_list(
        RELATIONSHIP
    )
    mapped: list[
        CollectionObjectName
    ] = await client.get_objects_from_points_to_objects_map_point_list("M", POINTS)

    criteria.sort()
    assert criteria == ["A", "Z", "Z"]
    mapped.append(mapped[1])
    assert mapped == objects(ObjectType.PLANE, *NAMES, "A")

    # Callers that need a tuple convert. Mypy now rejects the old assumption.
    converted: tuple[str, ...] = tuple(criteria)
    old_names: tuple[str, ...] = criteria  # type: ignore[assignment]
    old_objects: tuple[CollectionObjectName, ...] = mapped  # type: ignore[assignment]
    assert converted == tuple(old_names)
    assert tuple(old_objects) == tuple(mapped)
    assert len(transport.requests) == len(PATHS)


def test_sa_2024_has_no_resolve_clouds_operation() -> None:
    assert not hasattr(BriosaClient, RESOLVED)
    assert f"cloud_and_mesh_operations.{RESOLVED}" not in WAVE_B_OPERATIONS
