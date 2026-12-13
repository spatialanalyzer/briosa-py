"""Operation enums use exact protobuf symbols in both directions."""

from typing import cast
from unittest.mock import Mock

import pytest
from facade_support import RecordingTransport, started_client
from google.protobuf.descriptor import EnumDescriptor, FieldDescriptor

import briosa
from briosa import (
    BriosaProtocolError,
    CollectionVectorGroupName,
    ExportTargetNameFormat,
    ExportVectorNameFormat,
    FileReference,
    file_operations_pb2,
    spatial_analyzer_values_pb2,
)
from briosa.operation_protocol import (
    _REGISTERED_MODULES,
    _from_wire_value,
    _to_wire_enum,
)

# Three operation enums in the 2024 protocol have no request or result field.
# Exercise their real descriptors too, using a field stand-in for the mapper.
OPERATION_ENUMS = [
    descriptor
    for module in (spatial_analyzer_values_pb2, *_REGISTERED_MODULES)
    for descriptor in module.DESCRIPTOR.enum_types_by_name.values()
]


@pytest.mark.parametrize("descriptor", OPERATION_ENUMS, ids=lambda item: item.name)
def test_every_member_matches_its_exact_wire_symbol(descriptor: EnumDescriptor) -> None:
    field = Mock(
        spec=FieldDescriptor, type=FieldDescriptor.TYPE_ENUM, enum_type=descriptor
    )
    public = getattr(briosa, descriptor.name)
    prefix = descriptor.values_by_number[0].name.removesuffix("UNSPECIFIED")
    assert {
        prefix + member.name: _to_wire_enum(field, member) for member in public
    } == {item.name: item.number for item in descriptor.values if item.number}
    for item in descriptor.values:
        if item.number:
            assert (
                _from_wire_value(field, item.number)
                is public[item.name.removeprefix(prefix)]
            )


@pytest.mark.parametrize(
    ("name_format", "number"),
    [
        (ExportVectorNameFormat.COLLECTION_GROUP_VECTOR, 1),
        (ExportVectorNameFormat.GROUP_VECTOR, 2),
        (ExportVectorNameFormat.VECTOR, 3),
        (ExportVectorNameFormat.NONE, 4),
    ],
)
async def test_export_vector_name_format_on_wire(
    name_format: ExportVectorNameFormat, number: int
) -> None:
    transport = RecordingTransport()
    client = await started_client(transport)
    try:
        await client.export_vector_container_to_ascii_file(
            FileReference(path="vectors.txt"),
            [CollectionVectorGroupName(collection_name="C", vector_group_name="V")],
            vector_name_format=name_format,
        )
        message = transport.last_request(
            "/briosa.FileOperations/ExportVectorContainerToAsciiFile"
        )
        request = (
            file_operations_pb2.ExportVectorContainerToAsciiFileRequest.FromString(
                message.SerializeToString()
            )
        )
        assert request.HasField("vector_name_format")
        assert request.vector_name_format == number
    finally:
        await client.aclose()


async def test_wrong_enum_with_matching_name_is_rejected_before_dispatch() -> None:
    transport = RecordingTransport()
    client = await started_client(transport)
    try:
        with pytest.raises(TypeError):
            await client.export_vector_container_to_ascii_file(
                FileReference(path="vectors.txt"),
                [CollectionVectorGroupName(collection_name="C", vector_group_name="V")],
                vector_name_format=cast(
                    ExportVectorNameFormat, ExportTargetNameFormat.NONE
                ),
            )
        assert not transport.requests
    finally:
        await client.aclose()


@pytest.mark.parametrize(
    "zero_name", [None, "_UNSPECIFIED", "FORMATUNSPECIFIED", "ZERO"]
)
def test_bad_zero_symbol_fails_closed_in_both_directions(zero_name: str | None) -> None:
    field = Mock(spec=FieldDescriptor, type=FieldDescriptor.TYPE_ENUM, enum_type=Mock())
    descriptor = field.enum_type
    descriptor.name = "ExportVectorNameFormat"
    value = Mock(number=3)
    value.name = "EXPORT_VECTOR_NAME_FORMAT_VECTOR"
    zero = Mock(number=0)
    zero.name = zero_name
    descriptor.values_by_number = {3: value}
    if zero_name is not None:
        descriptor.values_by_number[0] = zero
    descriptor.values_by_name = {value.name: value}
    descriptor.values = [value]
    with pytest.raises(BriosaProtocolError):
        _to_wire_enum(field, ExportVectorNameFormat.VECTOR)
    with pytest.raises(BriosaProtocolError):
        _from_wire_value(field, 3)


@pytest.mark.parametrize("number", [0, 2147483647])
def test_unknown_and_unspecified_wire_values_are_rejected(number: int) -> None:
    request = file_operations_pb2.ExportVectorContainerToAsciiFileRequest
    field = request.DESCRIPTOR.fields_by_name["vector_name_format"]
    with pytest.raises(BriosaProtocolError):
        _from_wire_value(field, number)


@pytest.mark.parametrize("symbol", ["VECTOR", "EXPORT_VECTOR_NAME_FORMAT_FUTURE"])
def test_decode_requires_the_prefix_and_a_known_public_member(symbol: str) -> None:
    field = Mock(spec=FieldDescriptor, type=FieldDescriptor.TYPE_ENUM, enum_type=Mock())
    field.enum_type.name = "ExportVectorNameFormat"
    zero = Mock(number=0)
    zero.name = "EXPORT_VECTOR_NAME_FORMAT_UNSPECIFIED"
    value = Mock(number=3)
    value.name = symbol
    field.enum_type.values_by_number = {0: zero, 3: value}
    with pytest.raises(BriosaProtocolError):
        _from_wire_value(field, 3)
