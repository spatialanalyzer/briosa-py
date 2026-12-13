"""Presence of relationship input wrappers in the serialized request."""

from facade_support import RecordingTransport, started_client

from briosa import (
    CollectionItemName,
    CollectionObjectName,
    GeometryType,
    ItemType,
    MpCompletion,
    ObjectType,
    PointName,
)
from briosa import (
    relationship_operations_pb2 as wire,
)

RELATIONSHIP = CollectionItemName(
    collection_name="C", item_name="R", item_type=ItemType.RELATIONSHIP
)
POINT = PointName(collection_name="C", group_name="G", target_name="P")
GROUP = CollectionObjectName(
    collection_name="C", object_name="G", object_type=ObjectType.POINT_GROUP
)
CLOUD = CollectionObjectName(
    collection_name="C", object_name="Cloud", object_type=ObjectType.CLOUD
)
PLANE = CollectionObjectName(
    collection_name="C", object_name="Plane", object_type=ObjectType.PLANE
)
LISTS = ("individual_points", "point_groups", "point_clouds", "objects")


def read_set(
    transport: RecordingTransport,
) -> wire.SetRelationshipAssociatedDataRequest:
    request = transport.last_request(
        "/briosa.RelationshipOperations/SetRelationshipAssociatedData"
    )
    return wire.SetRelationshipAssociatedDataRequest.FromString(
        request.SerializeToString()
    )


async def test_each_category_can_be_the_only_list() -> None:
    transport = RecordingTransport()
    client = await started_client(transport)
    try:
        update = client.set_relationship_associated_data
        await update(RELATIONSHIP, individual_points=iter([POINT]))
        await update(RELATIONSHIP, point_groups=iter([GROUP]))
        await update(RELATIONSHIP, point_clouds=iter([CLOUD]))
        await update(RELATIONSHIP, objects=iter([PLANE]))
        assert len(transport.requests) == 4
        for expected, (_, message, _) in zip(LISTS, transport.requests, strict=True):
            request = wire.SetRelationshipAssociatedDataRequest.FromString(
                message.SerializeToString()
            )
            assert [key for key in LISTS if request.HasField(key)] == [expected]
            assert len(getattr(request, expected).values) == 1
            assert request.relationship_name.item_name == "R"
            assert request.HasField("ignore_empty_arguments")
            assert request.ignore_empty_arguments is True
    finally:
        await client.aclose()


async def test_empty_lists_are_present_but_none_and_omitted_lists_are_not() -> None:
    transport = RecordingTransport()
    client = await started_client(transport)
    try:
        await client.set_relationship_associated_data(RELATIONSHIP)
        assert not any(read_set(transport).HasField(key) for key in LISTS)
        await client.set_relationship_associated_data(
            RELATIONSHIP, None, None, None, None
        )
        assert not any(read_set(transport).HasField(key) for key in LISTS)
        await client.set_relationship_associated_data(RELATIONSHIP, [], [], [], [])
        request = read_set(transport)
        for key in LISTS:
            assert request.HasField(key)
            assert not getattr(request, key).values
        assert len(transport.requests) == 3
    finally:
        await client.aclose()


async def test_positional_lists_keep_their_order_and_explicit_flag() -> None:
    transport = RecordingTransport()
    client = await started_client(transport)
    completions: list[MpCompletion] = []
    try:
        await client.set_relationship_associated_data(
            RELATIONSHIP,
            [POINT],
            [GROUP],
            [CLOUD],
            [PLANE],
            ignore_empty_arguments=False,
            on_mp_completion=completions.append,
        )
        request = read_set(transport)
        assert request.individual_points.values[0].target_name == "P"
        assert request.point_groups.values[0].object_name == "G"
        assert request.point_clouds.values[0].object_name == "Cloud"
        assert request.objects.values[0].object_name == "Plane"
        assert request.HasField("ignore_empty_arguments")
        assert request.ignore_empty_arguments is False
        assert len(completions) == len(transport.requests) == 1
    finally:
        await client.aclose()


async def test_extraction_keeps_seed_points_and_sends_only_supplied_bounds() -> None:
    transport = RecordingTransport()
    client = await started_client(transport)
    try:
        extract = client.extract_geometry_from_point_clouds
        await extract(RELATIONSHIP, CLOUD, [POINT], geometry_type=GeometryType.PLANE)
        for bounds in (None, [], [POINT]):
            await extract(
                RELATIONSHIP,
                CLOUD,
                iter([POINT]),
                geometry_type=GeometryType.PLANE,
                bounding_points=bounds,
            )
        assert len(transport.requests) == 4
        for count, (_, message, _) in zip(
            (None, None, 0, 1), transport.requests, strict=True
        ):
            request = wire.ExtractGeometryFromPointCloudsRequest.FromString(
                message.SerializeToString()
            )
            assert request.HasField("bounding_points") is (count is not None)
            if count is not None:
                assert len(request.bounding_points.values) == count
            if count:
                assert request.bounding_points.values[0].target_name == "P"
            assert request.seed_points[0].target_name == "P"
            assert request.HasField("geometry_type")
    finally:
        await client.aclose()
