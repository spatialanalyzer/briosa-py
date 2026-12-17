"""Private mapping between handwritten Wave A values and generated protobuf."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import MISSING, fields, is_dataclass
from enum import Enum
from functools import cache
from typing import Any, TypeVar, cast, get_args, get_type_hints

from google.protobuf import descriptor_pool, message_factory
from google.protobuf.descriptor import EnumDescriptor, FieldDescriptor, MethodDescriptor
from google.protobuf.message import Message

from briosa import (
    analysis_operations_pb2,
    cloud_and_mesh_operations_pb2,
    construction_operations_pb2,
    dimension_operations_pb2,
    event_operations_pb2,
    file_operations_pb2,
    gdt_operations_pb2,
    instrument_operations_pb2,
    mp_subroutines_pb2,
    mp_task_overview_pb2,
    process_flow_operations_pb2,
    relationship_operations_pb2,
    reporting_operations_pb2,
    robot_calibration_appliance_node_operations_pb2,
    robot_operations_pb2,
    scale_bar_operations_pb2,
    utility_operations_pb2,
    variables_pb2,
    vector_operations_pb2,
    view_control_pb2,
)
from briosa import operation_values as public_values
from briosa import wave_b_operation_values as wave_b_public_values
from briosa.errors import BriosaProtocolError
from briosa.models import (
    MpCompletion,
    MpExecutionState,
    OutputRetrievalDetails,
    OutputRetrievalState,
)
from briosa.transport import map_mp_execution
from briosa.wave_b_operation_values import (
    RelationshipAssociatedData,
    RelationshipAssociatedDataRead,
)

# Imports above intentionally register every Wave A descriptor in the default pool.
_REGISTERED_MODULES = (
    analysis_operations_pb2,
    cloud_and_mesh_operations_pb2,
    construction_operations_pb2,
    dimension_operations_pb2,
    event_operations_pb2,
    file_operations_pb2,
    gdt_operations_pb2,
    instrument_operations_pb2,
    mp_subroutines_pb2,
    mp_task_overview_pb2,
    process_flow_operations_pb2,
    relationship_operations_pb2,
    reporting_operations_pb2,
    robot_calibration_appliance_node_operations_pb2,
    robot_operations_pb2,
    scale_bar_operations_pb2,
    utility_operations_pb2,
    variables_pb2,
    vector_operations_pb2,
    view_control_pb2,
)
_DESCRIPTORS = descriptor_pool.Default()  # type: ignore[no-untyped-call]


# Result fields whose public name differs from the wire name. The quick fit
# returns FitErrorResult like USMN, but its wire field is maximum_absolute_error
# (briosa-py#45).
_RESULT_FIELD_NAMES = {
    "briosa.LocateInstrumentGroupToSurfaceQuickFitResult": {
        "maximum_absolute_error": "maximum_error",
    },
}

# Compatibility 4.1 names these inputs as items. The generated requests keep the
# 4.0 object field beside each item field for older callers. Never send one.
# Other operations still use some of these names, so each entry lists its RPCs.
_LEGACY_OBJECT_INPUTS = {
    "requested_tcp_fixture": frozenset({"ConstructTcpFixture"}),
    "tcp_fixture": frozenset(
        {
            "AddNominalPointToTcpFixture",
            "CalculateTcpFixtureUncertainties",
            "GetLastSolvedTcpFixtureUncertaintyCovarianceMatrix",
        }
    ),
    "dimension_name": frozenset({"DeleteDimension", "GetDimensionValue"}),
    "event_name": frozenset({"DeleteEvent"}),
    "original_event_name": frozenset({"RenameEvent"}),
    "new_event_name": frozenset({"RenameEvent"}),
    "scale_bar_name": frozenset({"DeleteScaleBar", "GetScaleBarStats"}),
    "chart_name": frozenset({"DeleteChart"}),
    "item_name": frozenset({"AddItemToSaReportAtLocation", "QuickReport"}),
    "items_to_report": frozenset({"AppendItemsToSaReport"}),
    "new_sa_report_name": frozenset({"MakeNewSaReport"}),
    "output_sa_report_name": frozenset({"CombineSaReports"}),
    "report_name": frozenset(
        {
            "AddItemToSaReportAtLocation",
            "AppendItemsToSaReport",
            "DeleteSaReport",
            "OutputSaReportToExcel",
            "OutputSaReportToPdf",
        }
    ),
    "report_template": frozenset({"GenerateUpdateTemplatedReport"}),
    "report_template_name": frozenset({"DeleteSaReportTemplate"}),
    "sa_report_template": frozenset({"MakeNewSaReport"}),
    "relationship_watch_window_properties": frozenset({"ShowHideRelationshipWatch"}),
    "geometry_relationships": frozenset({"LocateInstrumentBestFitNominalGeometry"}),
    "relationship_name": frozenset(
        {
            "GeomRelationshipReuseIgnoredInputPoints",
            "GetGeomRelationshipAutoVectors",
            "GetGeomRelationshipCardinalPoints",
            "GetGeomRelationshipCriteria",
            "GetGeomRelationshipMeasuredAvgPoint",
            "GetGeomRelationshipMeasuredGeometry",
            "GetGeomRelationshipNominalAvgPoint",
            "GetGeomRelationshipNominalGeometry",
            "GetGeomRelationshipPointList",
            "GetGeomRelationshipProjectionPlane",
            "GetPipeRelationshipCutStatus",
            "GetPipeRelationshipProperties",
            "GetPipeRelationshipWeights",
            "GetRelationshipProjectionOptions",
            "GetRelationshipReportingFrame",
            "GetRelationshipSubSamplingOptions",
            "GetRelationshipToleranceScalarType",
            "GetRelationshipToleranceVectorType",
            "GetRelationshipType",
            "GetRelationshipWeighting",
            "MakePipeFittingRelationship",
            "MakePipeRelationshipCut",
            "PipeRelationshipForceCutToFrame",
            "SetGeomRelationshipAutoVectorsNominalAvn",
            "SetGeomRelationshipCardinalPoints",
            "SetGeomRelationshipCriteria",
            "SetGeomRelationshipMeasuredGeometry",
            "SetGeomRelationshipNominalGeometry",
            "SetGeomRelationshipProjectionPlane",
            "SetObjectToObjectDirectionRelationshipFitConstraints",
            "SetPipeRelationshipSegmentProperties",
            "SetRelationshipAutoVectorsFitAvf",
            "SetRelationshipDesiredMeasCount",
            "SetRelationshipFitConstraintsScalarType",
            "SetRelationshipOrientationFitConstraintsVectorType",
            "SetRelationshipPositionFitConstraintsVectorType",
            "SetRelationshipProjectionOptions",
            "SetRelationshipReportOptions",
            "SetRelationshipReportingFrame",
            "SetRelationshipSubSamplingOptions",
            "SetRelationshipToleranceScalarType",
            "SetRelationshipToleranceVectorType",
            "SetRelationshipVoxelCloudDisplay",
            "SetRelationshipWeighting",
            "ShowHideRelationshipWatch",
        }
    ),
    "calibration_appliance_node_to_add": frozenset({"AddCalibrationApplianceNode"}),
    "calibration_appliance_node_to_delete": frozenset(
        {"DeleteCalibrationApplianceNode"}
    ),
    "calibration_appliance_node": frozenset(
        {
            "ClearCalibrationApplianceNodeTrapManagerRequests",
            "ConnectDisconnectCalibrationApplianceNode",
            "EnableDisableCalibrationApplianceNodeInstrumentAutoPoint",
            "EnableDisableCalibrationApplianceNodeTrapManager",
            "GetCalibrationApplianceNodeIntegerValue",
            "GetCalibrationApplianceNodeRealValue",
            "GetCalibrationApplianceNodeStatus",
            "SetCalibrationApplianceNodeCalibrationApplianceIpAddress",
            "SetCalibrationApplianceNodeDisplayRobot",
            "SetCalibrationApplianceNodeInstrument",
            "SetCalibrationApplianceNodeInstrumentDwellTime",
            "SetCalibrationApplianceNodeIntegerValue",
            "SetCalibrationApplianceNodeMeasurementFrame",
            "SetCalibrationApplianceNodeMeasurementOffsetTransform",
            "SetCalibrationApplianceNodeMeasurementPointGroup",
            "SetCalibrationApplianceNodeMeasurementProfile",
            "SetCalibrationApplianceNodeMeasurementTarget",
            "SetCalibrationApplianceNodeRealValue",
            "SetCalibrationApplianceNodeTrappingNodeId",
            "SkipCalibrationApplianceNodeMeasurement",
            "UpdateCalibrationApplianceNodeDisplayRobotJoints",
        }
    ),
}

# The same retirement for results. Never accept the object field.
_LEGACY_OBJECT_OUTPUTS = {"ConstructTcpFixture": "resulting_tcp_fixture"}


def operation_method(service: str, rpc: str) -> MethodDescriptor:
    return cast(
        MethodDescriptor,
        _DESCRIPTORS.FindServiceByName(service).FindMethodByName(rpc),
    )


def build_request(method: MethodDescriptor, values: Mapping[str, object]) -> Message:
    request_type = message_factory.GetMessageClass(method.input_type)
    request = request_type()
    supported = [
        field
        for field in method.input_type.fields
        if method.name not in _LEGACY_OBJECT_INPUTS.get(field.name, ())
    ]
    if set(values) != {field.name for field in supported}:
        raise BriosaProtocolError("operation-request-field-drift")
    for field in supported:
        _assign_field(request, field, values[field.name])
    return request


def response_type(method: MethodDescriptor) -> type[Message]:
    return message_factory.GetMessageClass(method.output_type)


def map_response(
    method: MethodDescriptor,
    response: Message,
    result_type: type[Any] | None,
) -> Any:
    legacy = _LEGACY_OBJECT_OUTPUTS.get(method.name)
    if legacy is not None and response.HasField(legacy):
        raise BriosaProtocolError(f"legacy-output-present:{legacy}")
    outputs = [
        field
        for field in method.output_type.fields
        if field.name not in ("execution", legacy)
    ]
    result_fields = (
        {item.name: item for item in fields(result_type) if item.init}
        if result_type is not None and is_dataclass(result_type)
        else {}
    )
    names = _RESULT_FIELD_NAMES.get(method.output_type.full_name, {})
    mapped = {}
    for field in outputs:
        name = names.get(field.name, field.name)
        mapped[name] = _read_field(
            response,
            field,
            allow_absent=name in result_fields and result_fields[name].default is None,
        )
    if not mapped:
        return None
    if isinstance(
        response, relationship_operations_pb2.GetRelationshipAssociatedDataResult
    ):
        data = mapped["associated_data"]
        if not isinstance(data, RelationshipAssociatedData):
            raise BriosaProtocolError("relationship-outputs-invalid")
        return _relationship_read(
            data,
            response,
            allow_partial_results=result_type is RelationshipAssociatedDataRead,
        )
    if isinstance(response, instrument_operations_pb2.ConstructTcpFixtureResult):
        return _constructed_fixture(response, mapped["resulting_tcp_fixture_item"])
    has_single_name = False
    for value in mapped.values():
        if _validate_single_name(method.name, value):
            has_single_name = True
    if has_single_name:
        _check_name_rows(response)
    if len(mapped) == 1:
        return next(iter(mapped.values()))
    if result_type is None:
        raise BriosaProtocolError("operation-result-type-missing")
    if set(mapped) != set(result_fields):
        raise BriosaProtocolError("operation-result-field-drift")
    try:
        return result_type(**mapped)
    except (TypeError, ValueError) as error:
        raise BriosaProtocolError("operation-result-invalid") from error


_RELATIONSHIP_OUTPUTS = (
    "relationship_type",
    "individual_points",
    "point_groups",
    "point_clouds",
    "objects",
)
_RETRIEVED = tuple(
    OutputRetrievalDetails(field_name=name, state=OutputRetrievalState.RETRIEVED)
    for name in _RELATIONSHIP_OUTPUTS
)
_REFUSED_LISTS = _RETRIEVED[:2] + tuple(
    OutputRetrievalDetails(
        field_name=name,
        state=OutputRetrievalState.FAILED,
        diagnostic_code="sdk-output-getter-refused",
    )
    for name in _RELATIONSHIP_OUTPUTS[2:]
)


def _nonblank(value: str) -> bool:
    # Match the server's Unicode White_Space rule. Python also treats the
    # four ASCII information separators as whitespace.
    return any(not char.isspace() or "\x1c" <= char <= "\x1f" for char in value)


# Split getters preserve an explicit Any. The stored variable is the only
# typed object getter that permits it. Item reads preserve their own type.
_OBJECT_OUTPUTS_ALLOWING_ANY = frozenset(
    {
        "GetCollectionObjectNameVariable",
        "GetWorkingFrameProperties",
        "GetGeomRelationshipAutoVectors",
        "GetIthVectorFromVectorNameRefList",
        "GetGeomRelationshipProjectionPlane",
        "MakeCollectionObjectNameEnsureUnique",
    }
)


def _validate_single_name(method: str, value: object) -> bool:
    """Check one returned reference. Requests and list members have separate rules."""
    if isinstance(value, public_values.CollectionObjectName):
        if (
            not _nonblank(value.collection_name)
            or not _nonblank(value.object_name)
            or (
                value.object_type == public_values.ObjectType.ANY
                and method not in _OBJECT_OUTPUTS_ALLOWING_ANY
            )
        ):
            raise BriosaProtocolError("object-reference-incomplete")
    elif isinstance(
        value,
        public_values.CollectionItemName | wave_b_public_values.CurrentTrappingStatus,
    ):
        if isinstance(value, wave_b_public_values.CurrentTrappingStatus):
            item = value.focused_item
        else:
            item = value
        if (
            item is None
            or not _nonblank(item.collection_name)
            or not _nonblank(item.item_name)
            or item.item_type is None
        ):
            raise BriosaProtocolError("item-reference-incomplete")
    else:
        return False
    return True


def _check_name_rows(response: Message) -> None:
    expected = (
        {"status.active", "status.focused_item", "status.instrument"}
        if isinstance(
            response, instrument_operations_pb2.GetCurrentTrappingStatusResult
        )
        else {
            field.name
            for field in response.DESCRIPTOR.fields
            if field.name != "execution"
        }
    )
    rows = map_mp_execution(cast(Any, response).execution).output_retrievals
    if (
        len(rows) != len(expected)
        or {row.field_name for row in rows} != expected
        or any(
            row.state != OutputRetrievalState.RETRIEVED
            or row.diagnostic_code is not None
            for row in rows
        )
    ):
        raise BriosaProtocolError("name-retrieval-invalid")


def _relationship_read(
    data: RelationshipAssociatedData,
    response: relationship_operations_pb2.GetRelationshipAssociatedDataResult,
    *,
    allow_partial_results: bool,
) -> RelationshipAssociatedData | RelationshipAssociatedDataRead:
    execution = map_mp_execution(response.execution)
    rows = execution.output_retrievals
    complete = rows == _RETRIEVED
    if not complete and not (
        allow_partial_results
        and rows == _REFUSED_LISTS
        and execution.mp_result_code == 2
        and _nonblank(data.relationship_type)
        and data.individual_points
        and all(_nonblank(point.target_name) for point in data.individual_points)
        and not data.point_groups
        and not data.point_clouds
        and not data.objects
    ):
        raise BriosaProtocolError("relationship-outputs-invalid")
    if not allow_partial_results:
        return data
    return RelationshipAssociatedDataRead(
        relationship_type=data.relationship_type,
        individual_points=tuple(data.individual_points),
        point_groups=tuple(data.point_groups) if complete else None,
        point_clouds=tuple(data.point_clouds) if complete else None,
        objects=tuple(data.objects) if complete else None,
        output_retrievals=rows,
    )


def _constructed_fixture(
    response: instrument_operations_pb2.ConstructTcpFixtureResult, item: object
) -> public_values.CollectionItemName:
    """Require the complete reference that the server reads after construction.

    The type is optional in a request, so its absence is checked here. Any other
    type is returned as reported, never corrected to a TCP fixture.
    """
    if (
        not isinstance(item, public_values.CollectionItemName)
        or not _nonblank(item.collection_name)
        or not _nonblank(item.item_name)
        or item.item_type is None
    ):
        raise BriosaProtocolError("tcp-fixture-output-invalid")
    if map_mp_execution(response.execution).output_retrievals != (
        OutputRetrievalDetails(
            field_name="resulting_tcp_fixture_item",
            state=OutputRetrievalState.RETRIEVED,
        ),
    ):
        raise BriosaProtocolError("tcp-fixture-retrieval-invalid")
    return item


# The states a successful MP result may carry, by wire number, with the only MP
# code each may report: SUCCEEDED with 2 (SUCCESS), PARTIAL_SUCCESS with 4.
_COMPLETION_STATES = {
    1: (MpExecutionState.SUCCEEDED, 2),
    6: (MpExecutionState.PARTIAL_SUCCESS, 4),
}


def map_mp_completion(response: Message) -> MpCompletion:
    """Check and read how a successful MP result completed (C1).

    Every MP success carries execution details whose state is SUCCEEDED with MP
    code 2 or PARTIAL_SUCCESS with code 4. Anything else, including a missing
    code, is a protocol failure.
    """
    if "execution" not in response.DESCRIPTOR.fields_by_name or not response.HasField(
        "execution"
    ):
        raise BriosaProtocolError("mp-completion-invalid")
    execution = cast(Any, response).execution
    completion = _COMPLETION_STATES.get(execution.state)
    if (
        completion is None
        or not execution.HasField("mp_result_code")
        or execution.mp_result_code != completion[1]
    ):
        raise BriosaProtocolError("mp-completion-invalid")
    return MpCompletion(state=completion[0], mp_result_code=execution.mp_result_code)


def _assign_field(message: Message, field: FieldDescriptor, value: object) -> None:
    if value is None:
        if field.has_presence:
            return
        raise TypeError(f"{field.name} cannot be None")
    if field.is_repeated:
        if isinstance(value, str | bytes | bytearray) or not isinstance(
            value, Iterable
        ):
            raise TypeError(f"{field.name} must be a finite non-string iterable")
        target = getattr(message, field.name)
        if field.type == FieldDescriptor.TYPE_MESSAGE:
            # An iterator can reuse the same value with different properties.
            # Capture each message before advancing to the next entry.
            for item in value:
                target.add().CopyFrom(
                    _to_wire_message(field.message_type.full_name, item)
                )
        elif field.type == FieldDescriptor.TYPE_ENUM:
            target.extend(_to_wire_enum(field, item) for item in value)
        else:
            target.extend(value)
        return
    if field.type == FieldDescriptor.TYPE_MESSAGE:
        getattr(message, field.name).CopyFrom(
            _to_wire_message(field.message_type.full_name, value)
        )
    elif field.type == FieldDescriptor.TYPE_ENUM:
        setattr(message, field.name, _to_wire_enum(field, value))
    else:
        setattr(message, field.name, value)


@cache
def _input_members(name: str) -> dict[str, bool]:
    """Map each member of the declared input class to whether it allows None."""
    expected = _public_value_type(name)
    if expected is None:
        raise BriosaProtocolError(f"unsupported-domain-value:{name}")
    hints = get_type_hints(expected)
    return {
        item.name: type(None) in get_args(hints[item.name]) for item in fields(expected)
    }


def _read_input(value: object, expected: type[Any]) -> dict[str, Any]:
    """Capture and check each member once, including property-backed subclasses."""
    if not isinstance(value, expected):
        raise TypeError(f"Expected a Briosa {expected.__name__} value")
    values = {}
    for name, nullable in _input_members(expected.__name__).items():
        item = getattr(value, name)
        if item is None and not nullable:
            raise TypeError(f"{expected.__name__}.{name} cannot be None")
        values[name] = item
    return values


_Options = TypeVar("_Options")


def snapshot_options(value: object, expected: type[_Options]) -> _Options:
    """Give a flattening facade a stable copy of only its declared fields."""
    return expected(**_read_input(value, expected))


def _to_wire_message(full_name: str, value: object) -> Message:
    descriptor = _DESCRIPTORS.FindMessageTypeByName(full_name)
    message_type = message_factory.GetMessageClass(descriptor)
    message = message_type()
    if descriptor.name in {"PointNameList", "CollectionObjectNameList"}:
        if isinstance(value, str | bytes | bytearray) or not isinstance(
            value, Iterable
        ):
            raise TypeError(f"{full_name} requires a finite non-string iterable")
        list_field = descriptor.fields_by_name["values"]
        _assign_field(message, list_field, value)
        return message
    expected = _public_value_type(descriptor.name)
    if expected is None:
        raise BriosaProtocolError(f"unsupported-domain-value:{full_name}")
    members = _read_input(value, expected)
    for field in descriptor.fields:
        if field.name not in members:
            raise BriosaProtocolError("domain-value-field-drift")
        field_value = members[field.name]
        if field_value is None:
            continue
        _assign_field(message, field, field_value)
    return message


def _operation_enum(descriptor: EnumDescriptor) -> tuple[type[Enum], str]:
    enum_class = _public_value_type(descriptor.name)
    if enum_class is None or not issubclass(enum_class, Enum):
        raise BriosaProtocolError(f"unsupported-domain-value:{descriptor.name}")

    # The zero symbol supplies the wire spelling, including acronyms such as RGB.
    zero = descriptor.values_by_number.get(0)
    if (
        zero is None
        or not zero.name.endswith("_UNSPECIFIED")
        or zero.name == "_UNSPECIFIED"
    ):
        raise BriosaProtocolError(f"invalid-enum-descriptor:{descriptor.full_name}")
    return enum_class, zero.name.removesuffix("UNSPECIFIED")


def _to_wire_enum(field: FieldDescriptor, value: object) -> int:
    enum_class, prefix = _operation_enum(field.enum_type)
    if not isinstance(value, enum_class):
        raise TypeError(f"{field.name} requires a Briosa {enum_class.__name__}")
    match = field.enum_type.values_by_name.get(prefix + value.name)
    if match is None or match.number == 0:
        raise ValueError(f"{value!r} is not valid for {field.enum_type.full_name}")
    return cast(int, match.number)


def _read_field(
    message: Message,
    field: FieldDescriptor,
    *,
    allow_absent: bool = False,
) -> object:
    if field.is_repeated:
        values = getattr(message, field.name)
        mapped = [_from_wire_value(field, item) for item in values]
        return mapped
    if field.has_presence and not message.HasField(field.name):
        if allow_absent:
            return None
        raise BriosaProtocolError(f"required-output-missing:{field.name}")
    return _from_wire_value(field, getattr(message, field.name))


def _from_wire_value(field: FieldDescriptor, value: object) -> object:
    if field.type == FieldDescriptor.TYPE_MESSAGE:
        if not isinstance(value, Message):
            raise BriosaProtocolError(f"invalid-message-value:{field.full_name}")
        return _from_wire_message(value)
    if field.type == FieldDescriptor.TYPE_ENUM:
        enum_class, prefix = _operation_enum(field.enum_type)
        if not isinstance(value, int):
            raise BriosaProtocolError(f"invalid-enum-value:{field.full_name}")
        wire_value = field.enum_type.values_by_number.get(value)
        if (
            wire_value is not None
            and wire_value.number
            and wire_value.name.startswith(prefix)
        ):
            member = enum_class.__members__.get(wire_value.name.removeprefix(prefix))
            if member is not None:
                return member
        raise BriosaProtocolError(f"unknown-enum-value:{field.enum_type.full_name}")
    return value


def _from_wire_message(message: Message) -> object:
    if message.DESCRIPTOR.name in {"PointNameList", "CollectionObjectNameList"}:
        list_field = message.DESCRIPTOR.fields_by_name["values"]
        return [
            _from_wire_value(list_field, item)
            for item in getattr(message, list_field.name)
        ]
    value_type = _public_value_type(message.DESCRIPTOR.name, required=False)
    if value_type is None:
        raise BriosaProtocolError(
            f"unsupported-domain-value:{message.DESCRIPTOR.full_name}"
        )
    defaults = {item.name: item for item in fields(value_type)}
    values: dict[str, object] = {}
    for field in message.DESCRIPTOR.fields:
        if field.is_repeated:
            converted = [
                _from_wire_value(field, item) for item in getattr(message, field.name)
            ]
            values[field.name] = (
                tuple(converted) if value_type is public_values.Transform else converted
            )
            continue
        if field.has_presence and not message.HasField(field.name):
            dataclass_field = defaults[field.name]
            if dataclass_field.default is not MISSING:
                values[field.name] = dataclass_field.default
                continue
            if dataclass_field.default_factory is not MISSING:
                values[field.name] = dataclass_field.default_factory()
                continue
            raise BriosaProtocolError(f"required-domain-field-missing:{field.name}")
        values[field.name] = _from_wire_value(field, getattr(message, field.name))
    return value_type(**values)


def _public_value_type(name: str, *, required: bool = True) -> type[Any] | None:
    value_type = getattr(public_values, name, None) or getattr(
        wave_b_public_values,
        name,
        None,
    )
    if value_type is None and required:
        raise BriosaProtocolError(f"unsupported-domain-value:{name}")
    return cast(type[Any] | None, value_type)


__all__ = [
    "build_request",
    "map_mp_completion",
    "map_response",
    "operation_method",
    "response_type",
]
