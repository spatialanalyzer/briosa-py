"""A supplied zero, false or unit scale stays a present member on the wire.

Server 0.14.0 rejects a vector, an instrument or machine reference, filter
proximity settings or a world transform that lacks a required member
(briosa#561). A caller's zero coordinate, instrument or machine 0, zero
distance, false flag or scale factor 1.0 must therefore reach the server as a
present member, and the client must never send one of those values for a
member the caller left out.

test_domain_inputs.py checks None in a required member at one site for each
value class, and test_server_required_inputs.py checks that the proximity
members have no defaults. These tests add the serialized request and every
operation that takes one of the five values.
"""

from __future__ import annotations

import dataclasses
import inspect
import typing
from collections import Counter
from collections.abc import Collection, Iterator
from typing import Any, cast

import pytest
from facade_support import (
    RecordingTransport,
    argument,
    bound_facades,
    facade_functions,
    rejecting_transport,
    required_arguments,
    sent,
    started_client,
)
from google.protobuf.message import Message

from briosa import (
    BriosaOperationError,
    CollectionGroupName,
    CollectionInstrumentId,
    CollectionItemName,
    CollectionMachineId,
    CollectionObjectName,
    CollectionVectorGroupName,
    FilterProximitySettings,
    ObjectType,
    OffsetDirectionType,
    PointName,
    RobotModelLinkConfiguration,
    Transform,
    Vector,
    VectorName,
    WorldTransform,
    instrument_operations_pb2,
    relationship_operations_pb2,
    robot_operations_pb2,
    spatial_analyzer_values_pb2,
)

DISTANCES = (
    "surface_inclusion_proximity",
    "edge_exclusion_proximity",
    "planar_inclusion_proximity",
    "planar_exclusion_proximity",
    "radial_inclusion_proximity",
    "geometry_extraction_tolerance",
)
FLAGS = ("project_to_plane", "assert_plane_boundaries")

# The five values of briosa#561, each with the members these tests set to the
# value an older server put in for a missing one.
ZERO_MEMBERS: dict[type[Any], dict[str, object]] = {
    Vector: {"x": 0.0, "y": 0.0, "z": 0.0},
    CollectionInstrumentId: {"instrument_id": 0},
    CollectionMachineId: {"machine_id": 0},
    FilterProximitySettings: {
        **dict.fromkeys(DISTANCES, 0.0),
        **dict.fromkeys(FLAGS, False),
    },
    WorldTransform: {"scale_factor": 1.0},
}
# A public value class and its wire message share one name.
VALUES = {value_type.__name__: value_type for value_type in ZERO_MEMBERS}

# References whose collection name the server still accepts when it is blank.
OTHER_REFERENCES = (
    CollectionObjectName,
    CollectionItemName,
    PointName,
    CollectionGroupName,
    CollectionVectorGroupName,
    VectorName,
)

FUNCTIONS = facade_functions()
IDENTITY = tuple(1.0 if index % 5 == 0 else 0.0 for index in range(16))


def carries(annotation: Any, names: Collection[str]) -> bool:
    """Tell whether a parameter annotation can hold one of the named values."""
    if isinstance(annotation, type) and dataclasses.is_dataclass(annotation):
        if annotation.__name__ in names:
            return True
        hints = typing.get_type_hints(annotation)
        return any(
            carries(hints[item.name], names) for item in dataclasses.fields(annotation)
        )
    return any(carries(item, names) for item in typing.get_args(annotation))


def parameters_carrying(names: Collection[str]) -> dict[str, tuple[str, ...]]:
    """Map each operation to its parameters that can hold a named value."""
    found = {}
    for operation_id, function in FUNCTIONS.items():
        hints = typing.get_type_hints(function)
        parameters = tuple(
            name
            for name in inspect.signature(function).parameters
            if name not in {"self", "on_mp_completion"} and carries(hints[name], names)
        )
        if parameters:
            found[operation_id] = parameters
    return found


SITES = parameters_carrying(VALUES)


def value_sites(
    value: Any, names: Collection[str], path: tuple[str, ...] = ()
) -> Iterator[tuple[str, ...]]:
    """Yield the path to each named value inside one public argument."""
    if isinstance(value, list) and value:
        yield from value_sites(value[0], names, (*path, "[]"))
    elif dataclasses.is_dataclass(value) and not isinstance(value, type):
        if type(value).__name__ in names:
            yield path
        for item in dataclasses.fields(value):
            yield from value_sites(getattr(value, item.name), names, (*path, item.name))


def value_at(value: Any, path: tuple[str, ...]) -> Any:
    for step in path:
        value = value[0] if step == "[]" else getattr(value, step)
    return value


def replaced(value: Any, path: tuple[str, ...], replacement: Any) -> Any:
    """Copy a public argument with the value at one path replaced."""
    if not path:
        return replacement
    step, *rest = path
    if step == "[]":
        return [replaced(value[0], tuple(rest), replacement), *value[1:]]
    child = replaced(getattr(value, step), tuple(rest), replacement)
    return dataclasses.replace(value, **{step: child})


def with_zero_members(value: Any) -> Any:
    """Copy a public argument with zero, false or unit scale in each value."""
    if isinstance(value, list) and value:
        copies = [with_zero_members(item) for item in value]
        # Two entries show that each entry of a list keeps its own members.
        return copies * 2 if type(value[0]) in ZERO_MEMBERS else copies
    if not dataclasses.is_dataclass(value) or isinstance(value, type):
        return value
    members = {
        item.name: with_zero_members(getattr(value, item.name))
        for item in dataclasses.fields(value)
    }
    return dataclasses.replace(value, **(members | ZERO_MEMBERS.get(type(value), {})))


def declared_sites(
    descriptor: Any, names: Collection[str], path: str = ""
) -> dict[str, bool]:
    """Map the path of each named message a request declares to whether it repeats."""
    sites: dict[str, bool] = {}
    for field in descriptor.fields:
        if field.type != field.TYPE_MESSAGE:
            continue
        here = f"{path}.{field.name}" if path else field.name
        if field.message_type.name in names:
            sites[here] = field.is_repeated
        else:
            sites.update(declared_sites(field.message_type, names, here))
    return sites


def wire_sites(
    message: Message, names: Collection[str], path: str = ""
) -> Iterator[tuple[str, Any]]:
    """Yield each named message a request holds, with its path."""
    for field in message.DESCRIPTOR.fields:
        if field.type != field.TYPE_MESSAGE:
            continue
        here = f"{path}.{field.name}" if path else field.name
        if field.is_repeated:
            items = list(getattr(message, field.name))
        elif message.HasField(field.name):
            items = [getattr(message, field.name)]
        else:
            items = []
        for item in items:
            if field.message_type.name in names:
                yield here, item
            else:
                yield from wire_sites(item, names, here)


def as_received(request: Message) -> Message:
    """Parse the bytes the transport sends, as the server would."""
    return type(request).FromString(request.SerializeToString())


def test_every_parameter_that_takes_one_of_these_values_is_required() -> None:
    # No facade can leave one of these arguments out, so an omitted argument
    # has no wire form to check. Cover that form here if one becomes optional.
    for operation_id, names in SITES.items():
        declared = inspect.signature(FUNCTIONS[operation_id]).parameters
        for name in names:
            assert declared[name].default is inspect.Parameter.empty, (
                operation_id,
                name,
            )


@pytest.mark.parametrize("operation_id", SITES)
async def test_zero_false_and_unit_scale_members_are_present_in_the_sent_bytes(
    operation_id: str,
) -> None:
    transport = rejecting_transport()
    client = await started_client(transport)
    try:
        arguments = required_arguments(FUNCTIONS[operation_id])
        for name in SITES[operation_id]:
            arguments[name] = with_zero_members(arguments[name])
        facade = bound_facades(client)[operation_id]
        request = as_received(await sent(transport, facade, **arguments))
    finally:
        await client.aclose()

    declared = declared_sites(request.DESCRIPTOR, VALUES)
    found = list(wire_sites(request, VALUES))
    assert declared
    assert Counter(path for path, _ in found) == {
        path: 2 if is_list else 1 for path, is_list in declared.items()
    }
    for path, message in found:
        for field in message.DESCRIPTOR.fields:
            assert message.HasField(field.name), (path, field.name)
        for name, expected in ZERO_MEMBERS[VALUES[message.DESCRIPTOR.name]].items():
            actual = getattr(message, name)
            assert type(actual) is type(expected), (path, name)
            assert actual == expected, (path, name)


@pytest.mark.parametrize("operation_id", SITES)
async def test_none_is_refused_or_left_out_and_never_sent_as_a_value(
    operation_id: str,
) -> None:
    transport = rejecting_transport()
    client = await started_client(transport)
    try:
        facade = bound_facades(client)[operation_id]
        arguments = required_arguments(FUNCTIONS[operation_id])
        # The request reaches the transport until a None is put in.
        await sent(transport, facade, **arguments)
        transport.requests.clear()
        for name in SITES[operation_id]:
            for path in value_sites(arguments[name], VALUES):
                site = value_at(arguments[name], path)
                missing = [(*path, item.name) for item in dataclasses.fields(site)]
                if path:
                    # The whole value, as a list entry or a member of options.
                    missing.append(path)
                for where in missing:
                    bad = replaced(arguments[name], where, None)
                    with pytest.raises(TypeError):
                        await facade(**{**arguments, name: bad})
                    assert transport.requests == [], (name, where)

            # None for the whole argument is refused or leaves the field out.
            # It is never sent as a value whose members have defaults.
            with pytest.raises((TypeError, BriosaOperationError)):
                await facade(**{**arguments, name: None})
            for _path, request, _timeout in transport.requests:
                assert not request.HasField(name), name
            transport.requests.clear()
    finally:
        await client.aclose()


@pytest.mark.parametrize(
    ("value_type", "member"),
    [
        (value_type, item.name)
        for value_type in ZERO_MEMBERS
        # test_server_required_inputs.py covers the proximity members.
        if value_type is not FilterProximitySettings
        for item in dataclasses.fields(value_type)
    ],
    ids=lambda item: item if isinstance(item, str) else item.__name__,
)
def test_a_value_cannot_be_built_without_one_of_its_members(
    value_type: type[Any], member: str
) -> None:
    hints = typing.get_type_hints(value_type)
    declared = {item.name: item for item in dataclasses.fields(value_type)}[member]
    assert declared.default is dataclasses.MISSING
    assert declared.default_factory is dataclasses.MISSING
    assert type(None) not in typing.get_args(hints[member])
    members = {name: argument(hints[name]) for name in hints}

    value_type(**members)
    del members[member]
    with pytest.raises(TypeError):
        value_type(**members)


async def test_robot_link_parameters_send_machine_zero_and_a_zero_cg() -> None:
    configuration = dataclasses.replace(
        cast(RobotModelLinkConfiguration, argument(RobotModelLinkConfiguration)),
        segment_cg_in_segment=Vector(0.0, 0.0, 0.0),
    )
    transport = RecordingTransport()
    client = await started_client(transport)
    try:
        await client.robot_operations.set_robot_machine_model_link_parameters(
            CollectionMachineId(collection_name="Robots", machine_id=0),
            link_name="Link 1",
            configuration=configuration,
        )
    finally:
        await client.aclose()

    request = cast(
        robot_operations_pb2.SetRobotMachineModelLinkParametersRequest,
        as_received(transport.last_request()),
    )
    assert request.machine_id.collection_name == "Robots"
    assert request.machine_id.HasField("machine_id")
    assert request.machine_id.machine_id == 0
    center = request.segment_cg_in_segment
    assert request.HasField("segment_cg_in_segment")
    assert [center.HasField(name) for name in ("x", "y", "z")] == [True, True, True]
    assert (center.x, center.y, center.z) == (0.0, 0.0, 0.0)
    # A vector without members serializes to nothing, so the zeros are sent.
    assert (
        center.SerializeToString()
        != spatial_analyzer_values_pb2.Vector().SerializeToString()
    )


async def test_each_listed_instrument_keeps_its_id_and_unit_scale_is_sent() -> None:
    instruments = [
        CollectionInstrumentId(collection_name="A", instrument_id=0),
        CollectionInstrumentId(collection_name="A", instrument_id=7),
        CollectionInstrumentId(collection_name="B", instrument_id=0),
        CollectionInstrumentId(collection_name="A", instrument_id=0),
    ]
    transport = RecordingTransport()
    client = await started_client(transport)
    try:
        await client.instrument_operations.transform_multiple_instruments_by_delta(
            instruments,
            WorldTransform(transform=Transform(values=IDENTITY), scale_factor=1.0),
        )
    finally:
        await client.aclose()

    request = cast(
        instrument_operations_pb2.TransformMultipleInstrumentsByDeltaRequest,
        as_received(transport.last_request()),
    )
    assert [
        (item.collection_name, item.HasField("instrument_id"), item.instrument_id)
        for item in request.instruments
    ] == [("A", True, 0), ("A", True, 7), ("B", True, 0), ("A", True, 0)]
    assert request.delta_transform.HasField("transform")
    assert tuple(request.delta_transform.transform.values) == IDENTITY
    assert request.delta_transform.HasField("scale_factor")
    assert request.delta_transform.scale_factor == 1.0


async def test_zero_distances_and_false_flags_are_sent_as_filter_settings() -> None:
    settings = FilterProximitySettings(
        surface_inclusion_proximity=0.0,
        edge_exclusion_proximity=0.0,
        planar_inclusion_proximity=0.0,
        planar_exclusion_proximity=0.0,
        radial_inclusion_proximity=0.0,
        geometry_extraction_tolerance=0.0,
        surface_proximity_mode=OffsetDirectionType.BOTH,
        planar_proximity_mode=OffsetDirectionType.POSITIVE_ONLY,
        radial_proximity_mode=OffsetDirectionType.NEGATIVE_ONLY,
        project_to_plane=False,
        assert_plane_boundaries=False,
    )
    transport = RecordingTransport()
    client = await started_client(transport)
    try:
        await client.auto_filter_clouds_to_nominal_geometry_2d(
            [CollectionItemName(collection_name="A", item_name="Circle 1")],
            [
                CollectionObjectName(
                    collection_name="A",
                    object_name="Scan",
                    object_type=ObjectType.CLOUD,
                )
            ],
            filter_proximity_settings_2d=settings,
        )
    finally:
        await client.aclose()

    request = cast(
        relationship_operations_pb2.AutoFilterCloudsToNominalGeometry2DRequest,
        as_received(transport.last_request()),
    )
    sent_settings = request.filter_proximity_settings_2d
    members = [field.name for field in sent_settings.DESCRIPTOR.fields]
    assert len(members) == 11
    assert all(sent_settings.HasField(name) for name in members)
    assert [getattr(sent_settings, name) for name in DISTANCES] == [0.0] * 6
    assert [getattr(sent_settings, name) for name in FLAGS] == [False, False]
    modes = spatial_analyzer_values_pb2.OffsetDirectionType
    assert sent_settings.surface_proximity_mode == modes.OFFSET_DIRECTION_TYPE_BOTH
    assert (
        sent_settings.planar_proximity_mode == modes.OFFSET_DIRECTION_TYPE_POSITIVE_ONLY
    )
    assert (
        sent_settings.radial_proximity_mode == modes.OFFSET_DIRECTION_TYPE_NEGATIVE_ONLY
    )


@pytest.mark.parametrize("value_type", OTHER_REFERENCES, ids=lambda item: item.__name__)
async def test_other_references_still_take_a_blank_collection_name(
    value_type: type[Any],
) -> None:
    # The nonblank rule of briosa#561 is for instrument and machine references
    # only. The client sends a blank name on any other reference as supplied.
    name = value_type.__name__
    operation_id, parameters = next(iter(parameters_carrying({name}).items()))
    parameter = parameters[0]
    transport = rejecting_transport()
    client = await started_client(transport)
    try:
        arguments = required_arguments(FUNCTIONS[operation_id])
        path = next(value_sites(arguments[parameter], {name}))
        supplied = value_at(arguments[parameter], path)
        arguments[parameter] = replaced(
            arguments[parameter], (*path, "collection_name"), ""
        )
        facade = bound_facades(client)[operation_id]
        request = as_received(await sent(transport, facade, **arguments))
    finally:
        await client.aclose()

    blank = [
        message
        for _path, message in wire_sites(request, {name})
        if message.collection_name == ""
    ]
    assert len(blank) == 1
    assert blank[0].HasField("collection_name")
    for item in dataclasses.fields(supplied):
        value = getattr(supplied, item.name)
        if item.name != "collection_name" and type(value) is str:
            assert getattr(blank[0], item.name) == value, item.name
