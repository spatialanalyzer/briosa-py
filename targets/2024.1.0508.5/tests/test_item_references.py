"""Typed item inputs on every affected operation, over a loopback gRPC peer."""

from __future__ import annotations

import inspect
from collections.abc import Awaitable, Iterator
from typing import Any, cast, get_args, get_type_hints

import pytest
from facade_support import (
    bound_facades,
    facade_functions,
    required_arguments,
    succeeded,
)
from google.protobuf import message_factory
from google.protobuf.descriptor import MethodDescriptor
from google.protobuf.message import Message
from item_reference_cases import CASES, UNCONFIRMED, Arg, Case
from loopback_peer import Peer, delimited, reference

from briosa import (
    BriosaClient,
    BriosaOperationError,
    BriosaProtocolError,
    CollectionItemName,
    CollectionObjectName,
    ExecutionDisposition,
    ItemType,
    ObjectType,
    ReplayGuidance,
    RpcStatusCode,
)
from briosa import event_operations_pb2 as events
from briosa import operation_outcomes_pb2 as outcomes
from briosa import relationship_operations_pb2 as relationships
from briosa import spatial_analyzer_values_pb2 as values
from briosa.operation_protocol import build_request, operation_method

EACH_CASE = pytest.mark.parametrize("case", CASES, ids=[case.method for case in CASES])
LISTS = [case for case in CASES if any(item.repeated for item in case.items.values())]


def item(
    name: str, kind: ItemType | None = None, *, collection: str = "Parts"
) -> CollectionItemName:
    return CollectionItemName(
        collection_name=collection, item_name=name, item_type=kind
    )


def plane(name: str = "R") -> CollectionObjectName:
    return CollectionObjectName(
        collection_name="Parts", object_name=name, object_type=ObjectType.PLANE
    )


def method_of(case: Case) -> MethodDescriptor:
    return operation_method(*f"briosa.{case.path}".split("/"))


def supplied(case: Case) -> dict[str, Any]:
    """Every argument, with a different name in each simultaneous item input."""
    arguments = {
        name: value.public if isinstance(value, Arg) else value
        for name, value in case.others.items()
    }
    for name, declared in case.items.items():
        typed = item(f"{name} value", declared.kind)
        arguments[name] = [typed] if declared.repeated else typed
    return arguments


def facade(client: BriosaClient, case: Case) -> Any:
    owner = {
        "InstrumentOperations": client.instrument_operations,
        "RobotCalibrationApplianceNodeOperations": (
            client.robot_calibration_appliance_node_operations
        ),
    }.get(case.path.split("/")[0], client)
    return getattr(owner, case.method)


def call(client: BriosaClient, case: Case, **changes: Any) -> Awaitable[Any]:
    result = facade(client, case)(**{**supplied(case), **changes})
    return cast(Awaitable[Any], result)


def varint(wire: bytes, offset: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        byte = wire[offset]
        offset += 1
        value |= (byte & 0x7F) << shift
        if byte < 0x80:
            return value, offset
        shift += 7


def wire_fields(wire: bytes) -> Iterator[tuple[int, bytes, bytes]]:
    """Yield each top-level tag, its payload and its complete encoding."""
    offset = 0
    while offset < len(wire):
        start = offset
        key, offset = varint(wire, offset)
        first = offset
        if key & 7 == 2:
            size, first = varint(wire, offset)
            offset = first + size
        elif key & 7 == 0:
            _, offset = varint(wire, offset)
        else:
            offset += {1: 8, 5: 4}[key & 7]
        yield key >> 3, wire[first:offset], wire[start:offset]


def check_request(peer: Peer, case: Case, **changed: list[bytes]) -> None:
    """Compare the last request with hand-encoded references, field by field.

    ``changed`` gives the encoded references of the inputs that a test replaced.
    """
    path, wire = peer.calls[-1]
    assert path == f"/briosa.{case.path}"
    found = list(wire_fields(wire))
    for name, declared in case.items.items():
        usual = [reference("Parts", f"{name} value", declared.number)]
        sent = [body for tag, body, _ in found if tag == declared.tag]
        assert sent == changed.get(name, usual), name
        assert declared.legacy_tag not in {tag for tag, _, _ in found}, name
    tags = {declared.tag for declared in case.items.values()}
    request_type = message_factory.GetMessageClass(method_of(case).input_type)
    others = request_type.FromString(
        b"".join(encoded for tag, _, encoded in found if tag not in tags)
    )
    assert others == request_type(
        **{
            name: value.wire if isinstance(value, Arg) else value
            for name, value in case.others.items()
        }
    )


def test_the_table_covers_each_reviewed_input_and_every_argument() -> None:
    assert len(CASES) == len({case.path for case in CASES}) == 86
    assert sum(len(case.items) for case in CASES) == 91
    functions = {
        function.__name__: function for function in facade_functions().values()
    }
    for case in CASES:
        function = functions[case.method]
        # Every argument is supplied, so no default hides a changed mapping.
        parameters = inspect.signature(function).parameters
        assert set(parameters) - {"self", "on_mp_completion"} == {
            *case.items,
            *case.others,
        }, case.method
        hints = get_type_hints(function)
        numbers = method_of(case).input_type.fields_by_name
        for name, declared in case.items.items():
            assert numbers[declared.field].number == declared.tag, case.method
            assert numbers[name].number == declared.legacy_tag, case.method
            if declared.repeated:
                assert get_args(hints[name]) == (CollectionItemName,), case.method
            elif declared.optional:
                assert hints[name] == CollectionItemName | None, case.method
                assert parameters[name].default is None, case.method
            else:
                assert hints[name] is CollectionItemName, case.method


@EACH_CASE
async def test_only_the_item_fields_carry_the_references(
    peer: Peer, client: BriosaClient, case: Case
) -> None:
    await call(client, case)
    check_request(peer, case)

    # Vary one input at a time. Any other input keeps its own name and type.
    for name, declared in case.items.items():
        # ItemType 17 is Ellipse and 26 is Plane. ObjectType 17 is Plane.
        for kind, number in (
            (ItemType.ELLIPSE, 17),
            (ItemType.PLANE, 26),
            (ItemType.ANY, 1),
            (None, None),
        ):
            other = item("Other", kind, collection="")
            await call(client, case, **{name: [other] if declared.repeated else other})
            # A blank collection is present. An omitted type stays absent.
            check_request(peer, case, **{name: [reference("", "Other", number)]})
    assert len(peer.mp_requests()) == 1 + 4 * len(case.items)


@EACH_CASE
async def test_other_references_are_refused_before_any_call(
    peer: Peer, client: BriosaClient, case: Case
) -> None:
    good = item("Good", ItemType.RELATIONSHIP)
    refused = [
        plane(),
        item("R", cast(Any, ObjectType.PLANE)),
        item("R", cast(Any, 17)),
        item(cast(Any, None)),
        item("R", collection=cast(Any, None)),
    ]
    for name, declared in case.items.items():
        wrong: list[Any] = list(refused)
        if declared.repeated:
            wrong = [[bad] for bad in refused]
            wrong += [[good, bad] for bad in refused] + [[bad, good] for bad in refused]
            wrong += [good, "R", None, [good, None]]
        for value in wrong:
            with pytest.raises(TypeError):
                await call(client, case, **{name: value})
        # The request field's name never becomes a public argument.
        with pytest.raises(TypeError, match="unexpected keyword argument"):
            await call(client, case, **{declared.field: good})
        if not declared.optional:
            arguments = supplied(case)
            del arguments[name]
            with pytest.raises(TypeError, match="missing 1 required"):
                await facade(client, case)(**arguments)
    assert peer.mp_requests() == []


@EACH_CASE
def test_a_request_never_accepts_the_object_field(case: Case) -> None:
    current = {
        case.items[name].field if name in case.items else name: value
        for name, value in supplied(case).items()
    }
    build_request(method_of(case), current)
    for name, declared in case.items.items():
        conflicting = {**current, name: [plane()] if declared.repeated else plane()}
        replaced = {
            key: value for key, value in conflicting.items() if key != declared.field
        }
        for mapping in (conflicting, replaced):
            with pytest.raises(BriosaProtocolError) as caught:
                build_request(method_of(case), mapping)
            assert caught.value.diagnostic_code == "operation-request-field-drift"


def failure(case: Case, *, started: bool) -> outcomes.OperationError:
    return outcomes.OperationError(
        operation_id=case.method,
        kind=(
            outcomes.OPERATION_FAILURE_KIND_WORKER_FAILURE
            if started
            else outcomes.OPERATION_FAILURE_KIND_VALIDATION
        ),
        diagnostic_code="portable-failure",
        recovery_guidance=outcomes.RECOVERY_GUIDANCE_NONE,
        replay_safety=outcomes.REPLAY_SAFETY_UNSAFE,
        execution_disposition=(
            outcomes.EXECUTION_DISPOSITION_STARTED_OUTCOME_UNKNOWN
            if started
            else outcomes.EXECUTION_DISPOSITION_NOT_STARTED
        ),
        replay_guidance=outcomes.REPLAY_GUIDANCE_DO_NOT_REPLAY,
    )


@EACH_CASE
async def test_a_missing_reference_is_left_out_for_the_server_to_refuse(
    peer: Peer, client: BriosaClient, case: Case
) -> None:
    for name, declared in case.items.items():
        if declared.optional:
            await call(client, case, **{name: None})
        else:
            peer.replies[case.path.split("/")[1]] = [failure(case, started=False)]
            with pytest.raises(BriosaOperationError) as caught:
                await call(client, case, **{name: [] if declared.repeated else None})
            assert caught.value.status_code is RpcStatusCode.INVALID_ARGUMENT
            assert caught.value.failure.execution_disposition is (
                ExecutionDisposition.NOT_STARTED
            )
        # Neither field is sent, not even as an empty object reference.
        check_request(peer, case, **{name: []})
    assert len(peer.mp_requests()) == len(case.items)


@EACH_CASE
async def test_an_unknown_outcome_is_never_replayed(
    peer: Peer, client: BriosaClient, case: Case
) -> None:
    peer.replies[case.path.split("/")[1]] = [failure(case, started=True)]
    with pytest.raises(BriosaOperationError) as caught:
        await call(client, case)
    assert caught.value.status_code is RpcStatusCode.UNAVAILABLE
    assert caught.value.failure.replay_guidance is ReplayGuidance.DO_NOT_REPLAY
    assert len(peer.mp_requests()) == 1


@pytest.mark.parametrize("case", LISTS, ids=[case.method for case in LISTS])
async def test_a_list_keeps_its_order_repeats_and_types(
    peer: Peer, client: BriosaClient, case: Case
) -> None:
    (name,) = (name for name, declared in case.items.items() if declared.repeated)
    entries = [
        item("A", ItemType.EVENT),
        item("B", ItemType.ELLIPSE),
        item("A", ItemType.EVENT),
        item("C"),
        item("A", ItemType.PLANE),
    ]
    encoded = [
        reference("Parts", "A", 18),
        reference("Parts", "B", 17),
        reference("Parts", "A", 18),
        reference("Parts", "C", None),
        reference("Parts", "A", 26),
    ]
    for shape in (entries, tuple(entries), (entry for entry in entries)):
        await call(client, case, **{name: shape})
        check_request(peer, case, **{name: encoded})
    assert len(peer.mp_requests()) == 3


@pytest.mark.parametrize("case", LISTS, ids=[case.method for case in LISTS])
async def test_an_iterator_can_reuse_its_current_reference(
    peer: Peer, client: BriosaClient, case: Case
) -> None:
    (name,) = (name for name, declared in case.items.items() if declared.repeated)
    current = item("A", ItemType.EVENT)
    live = type(
        "CurrentItem",
        (CollectionItemName,),
        {
            "collection_name": property(lambda self: current.collection_name),
            "item_name": property(lambda self: current.item_name),
            "item_type": property(lambda self: current.item_type),
        },
    )
    entry: CollectionItemName = object.__new__(live)

    def entries() -> Iterator[CollectionItemName]:
        nonlocal current
        yield entry
        current = item("B", ItemType.PLANE, collection="Other")
        yield entry

    await call(client, case, **{name: entries()})
    expected = [reference("Parts", "A", 18), reference("Other", "B", 26)]
    check_request(peer, case, **{name: expected})
    assert len(peer.mp_requests()) == 1


async def test_a_new_report_may_leave_out_its_template(
    peer: Peer, client: BriosaClient
) -> None:
    new = item("New", ItemType.SA_REPORT)
    template = item("T", ItemType.SA_REPORT_TEMPLATE, collection="Library")
    await client.make_new_sa_report(new)
    await client.make_new_sa_report(new, None)
    await client.make_new_sa_report(new, template)
    await client.make_new_sa_report(new, sa_report_template=template)
    without = delimited(3, reference("Parts", "New", 32))
    both = without + delimited(4, reference("Library", "T", 33))
    assert peer.mp_requests() == [without, without, both, both]


async def test_a_returned_event_is_renamed_and_deleted_as_an_event(
    peer: Peer, client: BriosaClient
) -> None:
    result = events.GetIthEventFromEventRefListResult(
        resultant_item=values.CollectionItemName(
            collection_name="C", item_name="First", item_type=values.ITEM_TYPE_EVENT
        ),
        execution=succeeded(),
    )
    result.execution.output_retrievals.add(
        field_name="resultant_item", state=outcomes.OUTPUT_RETRIEVAL_STATE_RETRIEVED
    )
    peer.replies["GetIthEventFromEventRefList"] = [result.SerializeToString()]
    first = await client.get_ith_event_from_event_ref_list(
        event_list=[item("First", ItemType.EVENT)], event_index=0
    )
    await client.rename_event(first, item("Next", ItemType.EVENT))
    await client.delete_event(first)
    event = delimited(4, reference("C", "First", 18))
    renamed = delimited(5, reference("Parts", "Next", 18))
    assert peer.mp_requests("RenameEvent") == [b"\x18\x00" + event + renamed]
    assert peer.mp_requests("DeleteEvent") == [
        delimited(2, reference("C", "First", 18))
    ]


async def test_geometry_read_through_a_relationship_item_stays_an_object(
    peer: Peer, client: BriosaClient
) -> None:
    result = relationships.GetGeomRelationshipNominalGeometryResult(
        execution=succeeded()
    )
    (output,) = {item.name for item in result.DESCRIPTOR.fields} - {"execution"}
    # 17 is the object number of Plane. The item number is 26.
    getattr(result, output).MergeFromString(reference("Parts", "R", 17))
    result.execution.output_retrievals.add(
        field_name="nominal_geometry", state=outcomes.OUTPUT_RETRIEVAL_STATE_RETRIEVED
    )
    peer.replies["GetGeomRelationshipNominalGeometry"] = [result.SerializeToString()]
    relation = item("Fit", ItemType.RELATIONSHIP)
    geometry = await client.get_geom_relationship_nominal_geometry(relation)
    assert geometry == plane("R")
    await client.set_geom_relationship_nominal_geometry(
        relation, compare_to_nominal=True, nominal_geometry=geometry
    )
    assert peer.mp_requests("SetGeomRelationshipNominalGeometry") == [
        b"\x10\x01"
        + delimited(3, reference("Parts", "R", 17))
        + delimited(4, reference("Parts", "Fit", 30))
    ]


async def test_unconfirmed_inputs_still_send_object_references(
    peer: Peer, client: BriosaClient
) -> None:
    functions = {
        function.__name__: (operation_id, function)
        for operation_id, function in facade_functions().items()
    }
    facades = bound_facades(client)
    for method, names in UNCONFIRMED.items():
        operation_id, function = functions[method]
        arguments = required_arguments(function)
        assert set(names) <= set(arguments), method
        before = len(peer.mp_requests())
        await facades[operation_id](**arguments)
        path, wire = peer.calls[-1]
        request_type = message_factory.GetMessageClass(
            operation_method(*path[1:].split("/")).input_type
        )
        request: Message = request_type.FromString(wire)
        sent = {field.name: value for field, value in request.ListFields()}
        for name in names:
            value, wrong = sent[name], cast(Any, item("R"))
            if isinstance(arguments[name], list):
                (value,), wrong = value, [wrong]
            assert isinstance(value, values.CollectionObjectName), (method, name)
            with pytest.raises(TypeError):
                await facades[operation_id](**{**arguments, name: wrong})
        assert len(peer.mp_requests()) == before + 1
