"""Request validation at the handwritten facade, including nested input values."""

from __future__ import annotations

import dataclasses
import inspect
from types import SimpleNamespace
from typing import Any, get_args, get_type_hints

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

import briosa

# Same field names, different meanings. These pairs used to get silently
# converted to the expected class, sometimes losing part of a reference.
WRONG_CLASS = {
    briosa.ChartName: briosa.CollectionName,
    briosa.CollectionGroupName: briosa.PointName,
    briosa.CollectionName: briosa.VectorName,
    briosa.DoubleVector6: briosa.Transform,
    briosa.FitConstraintScalarOptions: briosa.ToleranceScalarOptions,
    briosa.FrameName: briosa.ViewName,
    briosa.InstrumentTypeName: briosa.SurfaceFaceList,
    briosa.ScalarToleranceLimit: briosa.ToleranceLimit,
    briosa.SurfaceFaceList: briosa.InstrumentTypeName,
    briosa.ToleranceLimit: briosa.ScalarToleranceLimit,
    briosa.ToleranceScalarOptions: briosa.FitConstraintScalarOptions,
    briosa.Transform: briosa.DoubleVector6,
    briosa.ViewName: briosa.FrameName,
}


def input_examples() -> dict[type[Any], tuple[str, str, Any, tuple[str, ...]]]:
    """Find one actual facade argument containing each input value class."""
    examples: dict[type[Any], tuple[str, str, Any, tuple[str, ...]]] = {}

    def visit(operation: str, value: Any, path: tuple[str, ...]) -> None:
        if isinstance(value, list) and value:
            visit(operation, value[0], (*path, "[]"))
        elif dataclasses.is_dataclass(value) and type(value) not in examples:
            examples[type(value)] = (operation, name, root, path)
            for field in dataclasses.fields(value):
                visit(operation, getattr(value, field.name), (*path, field.name))

    for operation, function in facade_functions().items():
        hints = get_type_hints(function)
        for name in inspect.signature(function).parameters:
            if name in {"self", "on_mp_completion"}:
                continue
            root = (
                briosa.ReportOutputOptions.DEFAULT
                if hints[name] is briosa.ReportOutputOptions
                else argument(hints[name])
            )
            visit(operation, root, ())
    return examples


def replace_at(value: Any, path: tuple[str, ...], replacement: Any) -> Any:
    if not path:
        return replacement
    name, *rest = path
    if name == "[]":
        return [replace_at(value[0], tuple(rest), replacement), *value[1:]]
    child = replace_at(getattr(value, name), tuple(rest), replacement)
    return dataclasses.replace(value, **{name: child})


EXAMPLES = input_examples()


@pytest.mark.parametrize("value_type", list(EXAMPLES))
async def test_required_members_reject_none_before_dispatch(
    value_type: type[Any],
) -> None:
    operation, name, root, path = EXAMPLES[value_type]
    transport = rejecting_transport()
    client = await started_client(transport)
    try:
        facade = bound_facades(client)[operation]
        arguments = required_arguments(facade_functions()[operation])
        arguments[name] = root
        # Verify the rest of the request can actually reach the transport.
        await sent(transport, facade, **arguments)
        transport.requests.clear()
        hints = get_type_hints(value_type)
        for field in dataclasses.fields(value_type):
            if type(None) in get_args(hints[field.name]):
                continue
            with pytest.raises(TypeError):
                bad = replace_at(root, (*path, field.name), None)
                await facade(**{**arguments, name: bad})
            assert transport.requests == [], field.name
    finally:
        await client.aclose()


@pytest.mark.parametrize(("expected", "wrong"), WRONG_CLASS.items())
async def test_unrelated_values_fail_before_dispatch(
    expected: type[Any], wrong: type[Any]
) -> None:
    operation, name, root, path = EXAMPLES[expected]
    transport = RecordingTransport()
    client = await started_client(transport)
    try:
        arguments = required_arguments(facade_functions()[operation])
        arguments[name] = replace_at(root, path, argument(wrong))
        with pytest.raises(TypeError):
            await bound_facades(client)[operation](**arguments)
        assert transport.requests == []
    finally:
        await client.aclose()


async def test_delete_collection_keeps_name_identity_and_accepts_subclasses() -> None:
    class NamedCollection(briosa.CollectionName):
        pass

    transport = RecordingTransport()
    client = await started_client(transport)
    try:
        delete = client.construction_operations.delete_collection
        vector = briosa.VectorName(collection_name="A", group_name="B", name="C")
        with pytest.raises(TypeError):
            await delete(vector)  # type: ignore[arg-type]
        assert transport.requests == []
        await delete(NamedCollection(name="C"))
        assert len(transport.requests) == 1
    finally:
        await client.aclose()


async def test_checked_collection_is_the_one_sent() -> None:
    selection = iter(["First", "Second"])

    class LiveCollection(briosa.CollectionName):
        @property
        def name(self) -> str:
            return next(selection)

    transport = RecordingTransport()
    client = await started_client(transport)
    try:
        collection = object.__new__(LiveCollection)
        await client.construction_operations.delete_collection(collection)
        request: Any = transport.last_request()
        assert request.collection_name.name == "First"
        assert next(selection) == "Second"
    finally:
        await client.aclose()


@pytest.mark.parametrize(
    "value_type",
    [
        briosa.RelationshipWatchWindowTemplateOptions,
        briosa.MakeGdtDatumAnnotationOptions,
        briosa.MakeGdtFeatureCheckAnnotationOptions,
        briosa.RobotModelLinkConfiguration,
    ],
)
async def test_flattened_options_read_declared_members_once_and_require_the_right_class(
    value_type: type[Any],
) -> None:
    operation, name, root, path = EXAMPLES[value_type]
    assert not path
    values = {
        field.name: getattr(root, field.name) for field in dataclasses.fields(root)
    }
    reads: list[str] = []

    def member_property(member: str) -> property:
        def read(self: object) -> Any:
            reads.append(member)
            return values[member]

        return property(read)

    live = type(
        "Live",
        (value_type,),
        {key: member_property(key) for key in values},
    )
    transport = rejecting_transport()
    client = await started_client(transport)
    try:
        facade = bound_facades(client)[operation]
        arguments = required_arguments(facade_functions()[operation])
        arguments[name] = SimpleNamespace(**values)
        with pytest.raises(TypeError):
            await facade(**arguments)
        assert transport.requests == []
        arguments[name] = object.__new__(live)
        await sent(transport, facade, **arguments)
        assert sorted(reads) == sorted(values)
    finally:
        await client.aclose()
