"""Single-reference results must keep their type and retrieval evidence."""

from __future__ import annotations

import pytest
from facade_support import succeeded
from loopback_peer import Peer

from briosa import (
    BriosaClient,
    BriosaProtocolError,
    CollectionItemName,
    CollectionObjectName,
    ItemType,
    MpCompletion,
    ObjectType,
)
from briosa import analysis_operations_pb2 as analysis
from briosa import construction_operations_pb2 as construction
from briosa import event_operations_pb2 as events
from briosa import instrument_operations_pb2 as instruments
from briosa import operation_outcomes_pb2 as outcomes
from briosa import relationship_operations_pb2 as relationships
from briosa import spatial_analyzer_values_pb2 as values
from briosa import variables_pb2 as variables


def execution(code: int, *names: str) -> outcomes.MpExecutionDetails:
    details = succeeded(code)
    if code == 4:
        details.state = outcomes.MP_EXECUTION_STATE_PARTIAL_SUCCESS
    for name in names:
        details.output_retrievals.add(
            field_name=name,
            state=outcomes.OUTPUT_RETRIEVAL_STATE_RETRIEVED,
        )
    return details


@pytest.mark.parametrize("code", [2, 4])
@pytest.mark.parametrize(
    "change",
    [
        "valid",
        "absent",
        "collection",
        "name",
        "zero",
        "unknown",
        "wrong-row",
        "failed-row",
        "dirty-row",
        "missing-row",
        "duplicate-row",
        "extra-row",
    ],
)
async def test_variable_read_keeps_identity_and_completion(
    peer: Peer, client: BriosaClient, code: int, change: str
) -> None:
    reply = variables.GetCollectionObjectNameVariableResult(
        value=values.CollectionObjectName(
            collection_name="A",
            object_name="Returned",
            object_type=values.OBJECT_TYPE_ANY,
        ),
        execution=execution(code, "value"),
    )
    rows = reply.execution.output_retrievals
    if change == "absent":
        reply.ClearField("value")
    elif change == "collection":
        reply.value.collection_name = " "
    elif change == "name":
        reply.value.object_name = ""
    elif change == "zero":
        reply.value.ClearField("object_type")
    elif change == "unknown":
        # Wire field 3, varint 9999, outside both targets' enum domains.
        reply.value.MergeFromString(b"\x18\x8f\x4e")
    elif change == "wrong-row":
        rows[0].field_name = "other"
    elif change == "failed-row":
        rows[0].state = outcomes.OUTPUT_RETRIEVAL_STATE_FAILED
    elif change == "dirty-row":
        rows[0].diagnostic_code = ""
    elif change == "missing-row":
        del rows[:]
    elif change == "duplicate-row":
        rows.add().CopyFrom(rows[0])
    elif change == "extra-row":
        rows.add(
            field_name="value.object_type",
            state=outcomes.OUTPUT_RETRIEVAL_STATE_RETRIEVED,
        )
    else:
        assert change == "valid"

    peer.replies["GetCollectionObjectNameVariable"] = [reply.SerializeToString()]
    observed: list[MpCompletion] = []
    pending = client.get_collection_object_name_variable(
        name="Stored", on_mp_completion=observed.append
    )
    if change == "valid":
        assert await pending == CollectionObjectName(
            collection_name="A", object_name="Returned", object_type=ObjectType.ANY
        )
    else:
        with pytest.raises(BriosaProtocolError):
            await pending
    assert [value.mp_result_code for value in observed] == [code]
    assert len(peer.mp_requests()) == 1


@pytest.mark.parametrize("trapping", [False, True])
@pytest.mark.parametrize(
    "change", ["valid", "any", "absent", "missing-type", "blank-name", "wrong-row"]
)
async def test_event_and_trapping_item_identity(
    peer: Peer, client: BriosaClient, trapping: bool, change: str
) -> None:
    item = values.CollectionItemName(
        collection_name="B",
        item_name="\t" if change == "blank-name" else "Selected",
        item_type=values.ITEM_TYPE_ANY if change == "any" else values.ITEM_TYPE_EVENT,
    )
    if change == "missing-type":
        item.ClearField("item_type")
    observed: list[MpCompletion] = []

    async def read() -> CollectionItemName | None:
        if trapping:
            status = await client.instrument_operations.get_current_trapping_status(
                on_mp_completion=observed.append
            )
            return status.focused_item
        return await client.get_ith_event_from_event_ref_list(
            [CollectionItemName(collection_name="A", item_name="Choice")],
            on_mp_completion=observed.append,
        )

    if trapping:
        rpc = "GetCurrentTrappingStatus"
        response = instruments.GetCurrentTrappingStatusResult(
            status=instruments.CurrentTrappingStatus(
                active=True,
                instrument=values.CollectionInstrumentId(
                    collection_name="B", instrument_id=1
                ),
                focused_item=item,
            ),
            execution=execution(
                4,
                "status.active",
                "focused_item" if change == "wrong-row" else "status.focused_item",
                "status.instrument",
            ),
        )
        if change == "absent":
            response.status.ClearField("focused_item")
        peer.replies[rpc] = [response.SerializeToString()]
    else:
        rpc = "GetIthEventFromEventRefList"
        event = events.GetIthEventFromEventRefListResult(
            resultant_item=item,
            execution=execution(
                2, "other" if change == "wrong-row" else "resultant_item"
            ),
        )
        if change == "absent":
            event.ClearField("resultant_item")
        peer.replies[rpc] = [event.SerializeToString()]

    if change in ("valid", "any"):
        assert await read() == CollectionItemName(
            collection_name="B",
            item_name="Selected",
            item_type=ItemType.ANY if change == "any" else ItemType.EVENT,
        )
    else:
        with pytest.raises(BriosaProtocolError):
            await read()
    assert [value.mp_result_code for value in observed] == [4 if trapping else 2]
    assert len(peer.mp_requests()) == 1


async def test_a_retrieved_instrument_must_be_present(
    peer: Peer, client: BriosaClient
) -> None:
    result = instruments.GetCurrentTrappingStatusResult(
        status=instruments.CurrentTrappingStatus(
            active=True,
            focused_item=values.CollectionItemName(
                collection_name="B",
                item_name="Selected",
                item_type=values.ITEM_TYPE_EVENT,
            ),
        ),
        execution=execution(
            4, "status.active", "status.focused_item", "status.instrument"
        ),
    )
    peer.replies["GetCurrentTrappingStatus"] = [result.SerializeToString()]
    observed: list[MpCompletion] = []
    with pytest.raises(BriosaProtocolError):
        await client.instrument_operations.get_current_trapping_status(
            on_mp_completion=observed.append
        )
    assert [value.mp_result_code for value in observed] == [4]
    assert len(peer.mp_requests()) == 1


@pytest.mark.parametrize("concrete", [True, False])
async def test_any_filters_the_selection_but_cannot_identify_the_result(
    peer: Peer, client: BriosaClient, concrete: bool
) -> None:
    rpc = "MakeCollectionObjectNameRuntimeSelect"
    result = construction.MakeCollectionObjectNameRuntimeSelectResult(
        resultant_collection_object_name=values.CollectionObjectName(
            collection_name="A",
            object_name="Selected",
            object_type=values.OBJECT_TYPE_PLANE
            if concrete
            else values.OBJECT_TYPE_ANY,
        ),
        execution=execution(2, "resultant_collection_object_name"),
    )
    peer.replies[rpc] = [result.SerializeToString()]
    observed: list[MpCompletion] = []
    pending = client.construction_operations.make_collection_object_name_runtime_select(
        object_type=ObjectType.ANY, on_mp_completion=observed.append
    )
    if concrete:
        assert await pending == CollectionObjectName(
            collection_name="A", object_name="Selected", object_type=ObjectType.PLANE
        )
    else:
        with pytest.raises(BriosaProtocolError):
            await pending
    assert [value.mp_result_code for value in observed] == [2]
    (wire,) = peer.mp_requests()
    sent = construction.MakeCollectionObjectNameRuntimeSelectRequest.FromString(wire)
    assert sent.object_type == values.OBJECT_TYPE_ANY


async def test_a_concrete_object_cannot_be_any(
    peer: Peer, client: BriosaClient
) -> None:
    result = analysis.GetObjectReportingFrameResult(
        reporting_frame=values.CollectionObjectName(
            collection_name="A", object_name="B", object_type=values.OBJECT_TYPE_ANY
        ),
        execution=execution(2, "reporting_frame"),
    )
    peer.replies["GetObjectReportingFrame"] = [result.SerializeToString()]
    observed: list[MpCompletion] = []
    with pytest.raises(BriosaProtocolError):
        await client.get_object_reporting_frame(
            CollectionObjectName(
                collection_name="A", object_name="P", object_type=ObjectType.PLANE
            ),
            on_mp_completion=observed.append,
        )
    assert [value.mp_result_code for value in observed] == [2]
    assert len(peer.mp_requests()) == 1


@pytest.mark.parametrize(
    "change", ["valid", "second-name", "duplicate", "dirty-scalar"]
)
async def test_pipe_names_and_sibling_rows(
    change: str, peer: Peer, client: BriosaClient
) -> None:
    result = relationships.GetPipeRelationshipPropertiesResult(
        pipe_1_object_name=values.CollectionObjectName(
            collection_name="A",
            object_name="Inlet",
            object_type=values.OBJECT_TYPE_CYLINDER,
        ),
        pipe_1_inner_diameter=1,
        pipe_1_outer_diameter=2,
        pipe_1_cut_begin=3,
        pipe_1_cut_end=4,
        pipe_2_object_name=values.CollectionObjectName(
            collection_name="B",
            object_name="Outlet",
            object_type=values.OBJECT_TYPE_CYLINDER,
        ),
        pipe_2_inner_diameter=5,
        pipe_2_outer_diameter=6,
        pipe_2_cut_begin=7,
        pipe_2_cut_end=8,
        execution=execution(
            4,
            "pipe_2_object_name",
            "pipe_2_inner_diameter",
            "pipe_2_outer_diameter",
            "pipe_2_cut_begin",
            "pipe_2_cut_end",
            "pipe_1_object_name",
            "pipe_1_inner_diameter",
            "pipe_1_outer_diameter",
            "pipe_1_cut_begin",
            "pipe_1_cut_end",
        ),
    )
    if change == "second-name":
        result.pipe_2_object_name.object_type = values.OBJECT_TYPE_ANY
    elif change == "duplicate":
        result.execution.output_retrievals[0].field_name = "pipe_1_object_name"
    elif change == "dirty-scalar":
        result.execution.output_retrievals[
            9
        ].diagnostic_code = "sdk-output-getter-rejected"
    peer.replies["GetPipeRelationshipProperties"] = [result.SerializeToString()]
    observed: list[MpCompletion] = []
    pending = client.get_pipe_relationship_properties(
        CollectionItemName(
            collection_name="Source",
            item_name="Pipe relationship",
            item_type=ItemType.RELATIONSHIP,
        ),
        on_mp_completion=observed.append,
    )
    if change == "valid":
        pair = await pending
        assert pair.pipe_1_object_name == CollectionObjectName(
            collection_name="A", object_name="Inlet", object_type=ObjectType.CYLINDER
        )
        assert pair.pipe_2_object_name == CollectionObjectName(
            collection_name="B", object_name="Outlet", object_type=ObjectType.CYLINDER
        )
        assert pair.pipe_2_cut_end == 8
    else:
        with pytest.raises(BriosaProtocolError):
            await pending
    assert [value.mp_result_code for value in observed] == [4]
    assert len(peer.mp_requests()) == 1
