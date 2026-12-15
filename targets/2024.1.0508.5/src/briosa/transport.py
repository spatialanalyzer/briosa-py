"""Private generated-protocol transport and handwritten public mapping."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from datetime import timedelta
from typing import Any, Protocol, TypeVar, cast

import grpc
from google.protobuf.message import DecodeError, Message

from briosa import (
    discovery_pb2,
    discovery_pb2_grpc,
    lifecycle_pb2,
    lifecycle_pb2_grpc,
    operation_outcomes_pb2,
)
from briosa._installation_policy import compatible
from briosa.errors import (
    BriosaCompatibilityError,
    BriosaOperationError,
    BriosaProtocolError,
    BriosaSpatialAnalyzerError,
    BriosaSpatialAnalyzerSdkError,
    BriosaTransportError,
)
from briosa.installation_models import BriosaInstallation, valid_version
from briosa.models import (
    BriosaCapabilityListing,
    BriosaLifecycleBounds,
    BriosaOperationCapability,
    BriosaServerSnapshot,
    ConfiguredSpatialAnalyzerInteractionMode,
    ExecutionDisposition,
    GracefulShutdownBound,
    GracefulShutdownBoundKind,
    LifecycleRecoveryGuidance,
    MpExecutionDetails,
    MpExecutionState,
    OperationAdmission,
    OperationDurationClass,
    OperationFailure,
    OperationFailureKind,
    OperationRequestOption,
    OperationRequestOptionCondition,
    OperationRequestOptionEffect,
    OperationRequestOptionOmission,
    OperationRiskFlag,
    OperationValidationStatus,
    OutputRetrievalDetails,
    OutputRetrievalState,
    PolicyDenialDetails,
    PolicyDenialRule,
    RecoveryGuidance,
    ReplayGuidance,
    ReplaySafety,
    RpcStatusCode,
    SpatialAnalyzerApplicationState,
    SpatialAnalyzerConnectionState,
    SpatialAnalyzerExecutionReadinessState,
    SpatialAnalyzerLaunchOptions,
    SpatialAnalyzerLifecycleFailureKind,
    SpatialAnalyzerLifecycleState,
    SpatialAnalyzerOwnership,
    SpatialAnalyzerSdkIncident,
    SpatialAnalyzerSdkLifecycleFailureKind,
    SpatialAnalyzerSdkLifecycleState,
    SpatialAnalyzerSdkRecoveryState,
    SpatialAnalyzerSdkState,
    SpatialAnalyzerSdkTerminationKind,
)
from briosa.protocol_identity import (
    PROTOCOL_PACKAGE,
    SPATIAL_ANALYZER_TARGET,
)

_APPLICATION_ERROR_TRAILER = "briosa-spatial-analyzer-lifecycle-error-bin"
_SDK_ERROR_TRAILER = "briosa-spatial-analyzer-sdk-lifecycle-error-bin"
_OPERATION_ERROR_TRAILER = "briosa-operation-error-bin"

_EnumValue = TypeVar("_EnumValue")

StartupCheckpoint = Callable[[], Awaitable[None]]
"""Awaited by a guarded startup request once it is built, right before it is sent.

The request is complete when the checkpoint runs, and nothing but the call to
the generated stub follows it, so nothing that runs while the request is
built can act after the startup's last check.
"""


def _exact_str(value: Any) -> Any:
    """A ``str`` subclass value as a plain ``str``, copied without its methods."""
    return str.__str__(value) if isinstance(value, str) else value


class ClientTransport(Protocol):
    async def get_server_snapshot(
        self, timeout: float | None = None
    ) -> tuple[
        discovery_pb2.GetServerInfoResponse,
        discovery_pb2.ListCapabilitiesResponse,
    ]: ...

    async def get_server_info(
        self,
        timeout: float | None = None,
        *,
        checkpoint: StartupCheckpoint | None = None,
    ) -> discovery_pb2.GetServerInfoResponse: ...

    async def list_capabilities(
        self,
        *,
        include_denied: bool = False,
        timeout: float | None = None,
        checkpoint: StartupCheckpoint | None = None,
    ) -> discovery_pb2.ListCapabilitiesResponse: ...

    async def get_application_state(
        self, timeout: float | None = None
    ) -> lifecycle_pb2.SpatialAnalyzerLifecycleState: ...

    async def launch_application(
        self,
        options: SpatialAnalyzerLaunchOptions,
        timeout: float | None = None,
        *,
        checkpoint: StartupCheckpoint | None = None,
    ) -> lifecycle_pb2.SpatialAnalyzerLifecycleState: ...

    async def close_application(
        self, expected_generation: int, timeout: float | None = None
    ) -> lifecycle_pb2.SpatialAnalyzerLifecycleState: ...

    async def get_sdk_state(
        self,
        timeout: float | None = None,
        *,
        checkpoint: StartupCheckpoint | None = None,
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState: ...

    async def start_sdk(
        self,
        timeout: float | None = None,
        *,
        checkpoint: StartupCheckpoint | None = None,
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState: ...

    async def connect_sdk(
        self,
        expected_generation: int,
        *,
        reconnect: bool,
        timeout: float | None = None,
        checkpoint: StartupCheckpoint | None = None,
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState: ...

    async def stop_sdk(
        self, expected_generation: int, timeout: float | None = None
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState: ...

    async def recover_sdk(
        self, expected_generation: int, timeout: float | None = None
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState: ...

    async def invoke_operation(
        self,
        path: str,
        request: Message,
        response_type: type[Message],
        timeout: float | None = None,
    ) -> Message: ...

    async def close(self) -> None: ...


class GrpcClientTransport:
    def __init__(self, target: str) -> None:
        self._channel = grpc.aio.insecure_channel(target)
        self._discovery = discovery_pb2_grpc.DiscoveryServiceStub(  # type: ignore[no-untyped-call]
            self._channel
        )
        self._application = lifecycle_pb2_grpc.SpatialAnalyzerLifecycleStub(
            self._channel  # type: ignore[no-untyped-call]
        )
        self._sdk = lifecycle_pb2_grpc.SpatialAnalyzerSdkLifecycleStub(  # type: ignore[no-untyped-call]
            self._channel
        )

    async def get_server_snapshot(
        self, timeout: float | None = None
    ) -> tuple[
        discovery_pb2.GetServerInfoResponse,
        discovery_pb2.ListCapabilitiesResponse,
    ]:
        server = await self.get_server_info(timeout)
        capabilities = await self.list_capabilities(timeout=timeout)
        return server, capabilities

    async def get_server_info(
        self,
        timeout: float | None = None,
        *,
        checkpoint: StartupCheckpoint | None = None,
    ) -> discovery_pb2.GetServerInfoResponse:
        request = discovery_pb2.GetServerInfoRequest()
        if checkpoint is not None:
            await checkpoint()
        server = await self._discovery.GetServerInfo(request, timeout=timeout)
        return cast(discovery_pb2.GetServerInfoResponse, server)

    async def list_capabilities(
        self,
        *,
        include_denied: bool = False,
        timeout: float | None = None,
        checkpoint: StartupCheckpoint | None = None,
    ) -> discovery_pb2.ListCapabilitiesResponse:
        request = discovery_pb2.ListCapabilitiesRequest(include_denied=include_denied)
        if checkpoint is not None:
            await checkpoint()
        response = await self._discovery.ListCapabilities(request, timeout=timeout)
        return cast(discovery_pb2.ListCapabilitiesResponse, response)

    async def get_application_state(
        self, timeout: float | None = None
    ) -> lifecycle_pb2.SpatialAnalyzerLifecycleState:
        response = await self._application.GetSpatialAnalyzerState(
            lifecycle_pb2.GetSpatialAnalyzerStateRequest(), timeout=timeout
        )
        return cast(lifecycle_pb2.GetSpatialAnalyzerStateResponse, response).state

    async def launch_application(
        self,
        options: SpatialAnalyzerLaunchOptions,
        timeout: float | None = None,
        *,
        checkpoint: StartupCheckpoint | None = None,
    ) -> lifecycle_pb2.SpatialAnalyzerLifecycleState:
        if checkpoint is None:
            request = lifecycle_pb2.LaunchSpatialAnalyzerRequest(
                start_minimized=options.start_minimized
            )
            if options.job_file_path is not None:
                request.job_file_path = options.job_file_path
            elif options.quick_start_instrument_name is not None:
                request.quick_start_instrument_name = (
                    options.quick_start_instrument_name
                )
        else:
            request = _guarded_launch_request(options)
            await checkpoint()
        response = await self._application.LaunchSpatialAnalyzer(
            request, timeout=timeout
        )
        return cast(lifecycle_pb2.LaunchSpatialAnalyzerResponse, response).state

    async def close_application(
        self, expected_generation: int, timeout: float | None = None
    ) -> lifecycle_pb2.SpatialAnalyzerLifecycleState:
        response = await self._application.CloseOwnedSpatialAnalyzer(
            lifecycle_pb2.CloseOwnedSpatialAnalyzerRequest(
                expected_application_generation=expected_generation
            ),
            timeout=timeout,
        )
        return cast(lifecycle_pb2.CloseOwnedSpatialAnalyzerResponse, response).state

    async def get_sdk_state(
        self,
        timeout: float | None = None,
        *,
        checkpoint: StartupCheckpoint | None = None,
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState:
        request = lifecycle_pb2.GetSpatialAnalyzerSdkStateRequest()
        if checkpoint is not None:
            await checkpoint()
        response = await self._sdk.GetSpatialAnalyzerSdkState(request, timeout=timeout)
        return cast(lifecycle_pb2.GetSpatialAnalyzerSdkStateResponse, response).state

    async def start_sdk(
        self,
        timeout: float | None = None,
        *,
        checkpoint: StartupCheckpoint | None = None,
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState:
        request = lifecycle_pb2.StartSpatialAnalyzerSdkRequest()
        if checkpoint is not None:
            await checkpoint()
        response = await self._sdk.StartSpatialAnalyzerSdk(request, timeout=timeout)
        return cast(lifecycle_pb2.StartSpatialAnalyzerSdkResponse, response).state

    async def connect_sdk(
        self,
        expected_generation: int,
        *,
        reconnect: bool,
        timeout: float | None = None,
        checkpoint: StartupCheckpoint | None = None,
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState:
        if checkpoint is not None and not reconnect:
            # Startup connects, never reconnects; this is its guarded form.
            request = lifecycle_pb2.ConnectToSpatialAnalyzerRequest(
                expected_sdk_generation=int.__index__(expected_generation)
            )
            await checkpoint()
            connected = await self._sdk.ConnectToSpatialAnalyzer(
                request, timeout=timeout
            )
            return cast(lifecycle_pb2.ConnectToSpatialAnalyzerResponse, connected).state
        if reconnect:
            response = await self._sdk.ReconnectToSpatialAnalyzer(
                lifecycle_pb2.ReconnectToSpatialAnalyzerRequest(
                    expected_sdk_generation=expected_generation
                ),
                timeout=timeout,
            )
            return cast(
                lifecycle_pb2.ReconnectToSpatialAnalyzerResponse, response
            ).state
        response = await self._sdk.ConnectToSpatialAnalyzer(
            lifecycle_pb2.ConnectToSpatialAnalyzerRequest(
                expected_sdk_generation=expected_generation
            ),
            timeout=timeout,
        )
        return cast(lifecycle_pb2.ConnectToSpatialAnalyzerResponse, response).state

    async def stop_sdk(
        self, expected_generation: int, timeout: float | None = None
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState:
        response = await self._sdk.StopSpatialAnalyzerSdk(
            lifecycle_pb2.StopSpatialAnalyzerSdkRequest(
                expected_sdk_generation=expected_generation
            ),
            timeout=timeout,
        )
        return cast(lifecycle_pb2.StopSpatialAnalyzerSdkResponse, response).state

    async def recover_sdk(
        self, expected_generation: int, timeout: float | None = None
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState:
        response = await self._sdk.RecoverSpatialAnalyzerSdk(
            lifecycle_pb2.RecoverSpatialAnalyzerSdkRequest(
                expected_sdk_generation=expected_generation,
                mode=lifecycle_pb2.SPATIAL_ANALYZER_SDK_RECOVERY_MODE_REPLACE_WITHOUT_REPLAY,
            ),
            timeout=timeout,
        )
        return cast(lifecycle_pb2.RecoverSpatialAnalyzerSdkResponse, response).state

    async def invoke_operation(
        self,
        path: str,
        request: Message,
        response_type: type[Message],
        timeout: float | None = None,
    ) -> Message:
        call = self._channel.unary_unary(
            path,
            request_serializer=lambda value: value.SerializeToString(),
            response_deserializer=response_type.FromString,
        )
        return cast(Message, await call(request, timeout=timeout))

    async def close(self) -> None:
        await self._channel.close(None)


def map_snapshot(
    server: discovery_pb2.GetServerInfoResponse,
    capabilities: discovery_pb2.ListCapabilitiesResponse,
) -> BriosaServerSnapshot:
    _validate_compatibility(server, capabilities)
    version = server.version
    listing = map_capability_listing(capabilities)
    return BriosaServerSnapshot(
        briosa_version=version.briosa_version,
        source_revision=version.source_revision,
        protocol_package=version.protocol_package,
        spatial_analyzer_target=version.spatial_analyzer_target,
        ready_for_mp=server.ready_for_mp,
        operations=listing.admitted,
        admission_profile=listing.admission_profile,
        policy_fingerprint=listing.policy_fingerprint,
        lifecycle_bounds=map_lifecycle_bounds(server),
        configured_interaction_mode=_INTERACTION_MODES.get(
            server.configured_spatial_analyzer_interaction_mode,
            ConfiguredSpatialAnalyzerInteractionMode.UNKNOWN,
        ),
    )


# Each new discovery and denial enum maps by its generated name, never by number.
# A value this client doesn't list, including a later release's, is UNKNOWN.
_INTERACTION_MODES = {
    discovery_pb2.CONFIGURED_SPATIAL_ANALYZER_INTERACTION_MODE_UNCHANGED: (
        ConfiguredSpatialAnalyzerInteractionMode.UNCHANGED
    ),
    discovery_pb2.CONFIGURED_SPATIAL_ANALYZER_INTERACTION_MODE_SILENT: (
        ConfiguredSpatialAnalyzerInteractionMode.SILENT
    ),
    discovery_pb2.CONFIGURED_SPATIAL_ANALYZER_INTERACTION_MODE_AUTOMATIC: (
        ConfiguredSpatialAnalyzerInteractionMode.AUTOMATIC
    ),
    discovery_pb2.CONFIGURED_SPATIAL_ANALYZER_INTERACTION_MODE_MANUAL: (
        ConfiguredSpatialAnalyzerInteractionMode.MANUAL
    ),
}
_POLICY_DENIAL_RULES = {
    operation_outcomes_pb2.POLICY_DENIAL_RULE_UNSPECIFIED: PolicyDenialRule.UNSPECIFIED,
    operation_outcomes_pb2.POLICY_DENIAL_RULE_PROFILE: PolicyDenialRule.PROFILE,
    operation_outcomes_pb2.POLICY_DENIAL_RULE_FLAG: PolicyDenialRule.FLAG,
    operation_outcomes_pb2.POLICY_DENIAL_RULE_OVERRIDE: PolicyDenialRule.OVERRIDE,
    operation_outcomes_pb2.POLICY_DENIAL_RULE_EXCLUSIVE: PolicyDenialRule.EXCLUSIVE,
    operation_outcomes_pb2.POLICY_DENIAL_RULE_UNREVIEWED: PolicyDenialRule.UNREVIEWED,
    operation_outcomes_pb2.POLICY_DENIAL_RULE_CALLER_PROFILE: (
        PolicyDenialRule.CALLER_PROFILE
    ),
    operation_outcomes_pb2.POLICY_DENIAL_RULE_CALLER_FLAG: PolicyDenialRule.CALLER_FLAG,
}
_REQUEST_OPTION_EFFECTS = {
    discovery_pb2.OPERATION_REQUEST_OPTION_EFFECT_UNSPECIFIED: (
        OperationRequestOptionEffect.UNSPECIFIED
    ),
    discovery_pb2.OPERATION_REQUEST_OPTION_EFFECT_INTERACTIVE_UI: (
        OperationRequestOptionEffect.INTERACTIVE_UI
    ),
    discovery_pb2.OPERATION_REQUEST_OPTION_EFFECT_BACKGROUND_WORK: (
        OperationRequestOptionEffect.BACKGROUND_WORK
    ),
}
_REQUEST_OPTION_CONDITIONS = {
    discovery_pb2.OPERATION_REQUEST_OPTION_CONDITION_UNSPECIFIED: (
        OperationRequestOptionCondition.UNSPECIFIED
    ),
    discovery_pb2.OPERATION_REQUEST_OPTION_CONDITION_WHEN_TRUE: (
        OperationRequestOptionCondition.WHEN_TRUE
    ),
    discovery_pb2.OPERATION_REQUEST_OPTION_CONDITION_WHEN_FALSE: (
        OperationRequestOptionCondition.WHEN_FALSE
    ),
    discovery_pb2.OPERATION_REQUEST_OPTION_CONDITION_WHEN_PRESENT: (
        OperationRequestOptionCondition.WHEN_PRESENT
    ),
    discovery_pb2.OPERATION_REQUEST_OPTION_CONDITION_WHEN_NON_EMPTY: (
        OperationRequestOptionCondition.WHEN_NON_EMPTY
    ),
    discovery_pb2.OPERATION_REQUEST_OPTION_CONDITION_WHEN_ONE_OF: (
        OperationRequestOptionCondition.WHEN_ONE_OF
    ),
}
_REQUEST_OPTION_OMISSIONS = {
    discovery_pb2.OPERATION_REQUEST_OPTION_OMISSION_UNSPECIFIED: (
        OperationRequestOptionOmission.UNSPECIFIED
    ),
    discovery_pb2.OPERATION_REQUEST_OPTION_OMISSION_DOES_NOT_ACTIVATE: (
        OperationRequestOptionOmission.DOES_NOT_ACTIVATE
    ),
    discovery_pb2.OPERATION_REQUEST_OPTION_OMISSION_ACTIVATES: (
        OperationRequestOptionOmission.ACTIVATES
    ),
    discovery_pb2.OPERATION_REQUEST_OPTION_OMISSION_REQUIRED: (
        OperationRequestOptionOmission.REQUIRED
    ),
}
# The canonical risk flag names are the lowercase OperationRiskFlag suffixes,
# which are also this client's enum values, for example "physical_motion".
_RISK_FLAGS_BY_NAME = {
    flag.value: flag
    for flag in OperationRiskFlag
    if flag not in {OperationRiskFlag.UNSPECIFIED, OperationRiskFlag.UNKNOWN}
}


def risk_flag_from_name(name: str) -> OperationRiskFlag:
    """Map a canonical risk flag name; a name this client doesn't know is UNKNOWN.

    Every site that carries a flag by name uses this one mapping.
    """
    return _RISK_FLAGS_BY_NAME.get(name, OperationRiskFlag.UNKNOWN)


def map_policy_denial(
    detail: operation_outcomes_pb2.PolicyDenialDetails,
) -> PolicyDenialDetails:
    """Map denial detail as sent. It never fails, so it never changes an outcome."""
    return PolicyDenialDetails(
        rule=_POLICY_DENIAL_RULES.get(detail.rule, PolicyDenialRule.UNKNOWN),
        denied_flag=(
            risk_flag_from_name(detail.denied_flag)
            if detail.HasField("denied_flag")
            else None
        ),
        admission_profile=(
            detail.admission_profile if detail.HasField("admission_profile") else None
        ),
        request_option_field=(
            detail.request_option_field
            if detail.HasField("request_option_field")
            else None
        ),
        caller_admission_profile=(
            detail.caller_admission_profile
            if detail.HasField("caller_admission_profile")
            else None
        ),
        caller_denied_flag=(
            risk_flag_from_name(detail.caller_denied_flag)
            if detail.HasField("caller_denied_flag")
            else None
        ),
    )


def _map_request_options(
    item: discovery_pb2.OperationCapability,
) -> tuple[OperationRequestOption, ...] | None:
    """Absent means the server didn't describe options; empty means none apply."""
    if not item.HasField("request_options"):
        return None
    return tuple(
        OperationRequestOption(
            field_name=option.field_name,
            effect=_REQUEST_OPTION_EFFECTS.get(
                option.effect, OperationRequestOptionEffect.UNKNOWN
            ),
            condition=_REQUEST_OPTION_CONDITIONS.get(
                option.condition, OperationRequestOptionCondition.UNKNOWN
            ),
            enabling_enum_values=tuple(option.enabling_enum_values),
            omission=_REQUEST_OPTION_OMISSIONS.get(
                option.omission, OperationRequestOptionOmission.UNKNOWN
            ),
            admission=_open_enum_at(OperationAdmission, option.admission),
            policy_denial=(
                map_policy_denial(option.policy_denial)
                if option.HasField("policy_denial")
                else None
            ),
        )
        for option in item.request_options.options
    )


def _allowance(present: bool, milliseconds: int) -> timedelta | None:
    """An absent or zero allowance is unavailable, never unbounded."""
    return (
        timedelta(milliseconds=milliseconds) if present and milliseconds > 0 else None
    )


def _map_host_graceful_shutdown(
    bounds: discovery_pb2.LifecycleBounds,
) -> GracefulShutdownBound:
    """Read the bound from its ``limit`` case; anything unusable is UNAVAILABLE."""
    if not bounds.HasField("host_graceful_shutdown"):
        return GracefulShutdownBound()
    bound = bounds.host_graceful_shutdown
    case = bound.WhichOneof("limit")
    if case == "unbounded":
        return GracefulShutdownBound(kind=GracefulShutdownBoundKind.UNBOUNDED)
    if case == "finite_milliseconds" and bound.finite_milliseconds > 0:
        try:
            duration = timedelta(milliseconds=bound.finite_milliseconds)
        except OverflowError:
            return GracefulShutdownBound()
        return GracefulShutdownBound(
            kind=GracefulShutdownBoundKind.FINITE, duration=duration
        )
    return GracefulShutdownBound()


def map_lifecycle_bounds(
    server: discovery_pb2.GetServerInfoResponse,
) -> BriosaLifecycleBounds | None:
    """Map the published lifecycle bounds; ``None`` when the server sent none."""
    if not server.HasField("lifecycle_bounds"):
        return None
    raw = server.lifecycle_bounds
    return BriosaLifecycleBounds(
        start_sdk=_allowance(
            raw.HasField("start_sdk_milliseconds"), raw.start_sdk_milliseconds
        ),
        launch_spatial_analyzer=_allowance(
            raw.HasField("launch_spatial_analyzer_milliseconds"),
            raw.launch_spatial_analyzer_milliseconds,
        ),
        connect_spatial_analyzer=_allowance(
            raw.HasField("connect_spatial_analyzer_milliseconds"),
            raw.connect_spatial_analyzer_milliseconds,
        ),
        recover_sdk=_allowance(
            raw.HasField("recover_sdk_milliseconds"), raw.recover_sdk_milliseconds
        ),
        stop_sdk=_allowance(
            raw.HasField("stop_sdk_milliseconds"), raw.stop_sdk_milliseconds
        ),
        close_owned_spatial_analyzer=_allowance(
            raw.HasField("close_owned_spatial_analyzer_milliseconds"),
            raw.close_owned_spatial_analyzer_milliseconds,
        ),
        startup_with_launch=_allowance(
            raw.HasField("startup_with_launch_milliseconds"),
            raw.startup_with_launch_milliseconds,
        ),
        startup_without_launch=_allowance(
            raw.HasField("startup_without_launch_milliseconds"),
            raw.startup_without_launch_milliseconds,
        ),
        host_graceful_shutdown=_map_host_graceful_shutdown(raw),
    )


def map_capability_listing(
    capabilities: discovery_pb2.ListCapabilitiesResponse,
) -> BriosaCapabilityListing:
    """Map a capability listing; unknown classification values map to UNKNOWN."""
    for actual, expected, diagnostic_code in (
        (
            capabilities.protocol_package,
            PROTOCOL_PACKAGE,
            "capability-protocol-package-mismatch",
        ),
        (
            capabilities.spatial_analyzer_target,
            SPATIAL_ANALYZER_TARGET,
            "capability-sa-target-mismatch",
        ),
    ):
        if actual != expected:
            raise BriosaCompatibilityError(diagnostic_code)
    return BriosaCapabilityListing(
        admission_profile=capabilities.admission_profile,
        policy_fingerprint=capabilities.policy_fingerprint,
        operations=tuple(
            BriosaOperationCapability(
                operation_id=item.operation_id,
                grpc_service=item.grpc_service,
                rpc=item.rpc,
                fully_qualified_method=item.fully_qualified_method,
                risk_flags=tuple(
                    dict.fromkeys(
                        _open_enum_at(OperationRiskFlag, flag)
                        for flag in item.risk_flags
                    )
                ),
                duration_class=_open_enum_at(
                    OperationDurationClass, item.duration_class
                ),
                validation_status=_open_enum_at(
                    OperationValidationStatus, item.validation_status
                ),
                admission=_open_enum_at(OperationAdmission, item.admission),
                policy_denial=(
                    map_policy_denial(item.policy_denial)
                    if item.HasField("policy_denial")
                    else None
                ),
                request_options=_map_request_options(item),
            )
            for item in capabilities.operations
        ),
    )


def _guarded_launch_request(
    options: SpatialAnalyzerLaunchOptions,
) -> lifecycle_pb2.LaunchSpatialAnalyzerRequest:
    """Build the launch request of a guarded startup from plain values.

    Each option is read once and each text value copied to a plain ``str``, so
    neither building nor serializing the request runs code of the caller's.
    """
    job_file_path = _exact_str(options.job_file_path)
    instrument = _exact_str(options.quick_start_instrument_name)
    request = lifecycle_pb2.LaunchSpatialAnalyzerRequest(
        start_minimized=bool(options.start_minimized)
    )
    if job_file_path is not None:
        request.job_file_path = job_file_path
    elif instrument is not None:
        request.quick_start_instrument_name = instrument
    return request


def map_application_state(
    state: lifecycle_pb2.SpatialAnalyzerLifecycleState,
) -> SpatialAnalyzerLifecycleState:
    generation = (
        _require_generation(
            state.application_generation, "application-generation-invalid"
        )
        if state.HasField("application_generation")
        else None
    )
    return SpatialAnalyzerLifecycleState(
        state_revision=state.state_revision,
        application_state=_enum_at(
            tuple(SpatialAnalyzerApplicationState), state.application_state
        ),
        ownership=_enum_at(tuple(SpatialAnalyzerOwnership), state.ownership),
        application_generation=generation,
        diagnostic_code=(
            state.diagnostic_code if state.HasField("diagnostic_code") else None
        ),
    )


def map_sdk_state(
    state: lifecycle_pb2.SpatialAnalyzerSdkLifecycleState,
) -> SpatialAnalyzerSdkLifecycleState:
    incident = None
    if state.HasField("last_incident"):
        raw = state.last_incident
        incident = SpatialAnalyzerSdkIncident(
            sdk_generation=_require_generation(
                raw.sdk_generation, "incident-generation-invalid"
            ),
            termination_kind=_enum_at(
                tuple(SpatialAnalyzerSdkTerminationKind), raw.termination_kind
            ),
            execution_disposition=(
                _enum_at(tuple(ExecutionDisposition), raw.execution_disposition)
                if raw.HasField("execution_disposition")
                else None
            ),
            operation_id=raw.operation_id if raw.HasField("operation_id") else None,
            diagnostic_code=(
                raw.diagnostic_code if raw.HasField("diagnostic_code") else None
            ),
        )
    return SpatialAnalyzerSdkLifecycleState(
        state_revision=state.state_revision,
        sdk_state=_enum_at(tuple(SpatialAnalyzerSdkState), state.sdk_state),
        sdk_generation=(
            _require_generation(state.sdk_generation, "sdk-generation-invalid")
            if state.HasField("sdk_generation")
            else None
        ),
        application_generation=(
            _require_generation(
                state.application_generation, "sdk-application-generation-invalid"
            )
            if state.HasField("application_generation")
            else None
        ),
        connection_state=_enum_at(
            tuple(SpatialAnalyzerConnectionState), state.connection_state
        ),
        execution_readiness_state=_enum_at(
            tuple(SpatialAnalyzerExecutionReadinessState),
            state.execution_readiness_state,
        ),
        ready_for_mp=state.ready_for_mp,
        recovery_state=_enum_at(
            tuple(SpatialAnalyzerSdkRecoveryState), state.recovery_state
        ),
        last_incident=incident,
        diagnostic_code=(
            state.diagnostic_code if state.HasField("diagnostic_code") else None
        ),
    )


def map_rpc_error(
    error: grpc.RpcError,
    application_state: SpatialAnalyzerLifecycleState | None = None,
) -> BaseException:
    status = error.code()
    status_code = _rpc_status_code(status)

    application_detail = _parse_trailer(
        error, _APPLICATION_ERROR_TRAILER, lifecycle_pb2.SpatialAnalyzerLifecycleError
    )
    if application_detail is not None:
        return BriosaSpatialAnalyzerError(
            _enum_at(
                tuple(SpatialAnalyzerLifecycleFailureKind), application_detail.kind
            ),
            application_detail.diagnostic_code,
            _enum_at(
                tuple(LifecycleRecoveryGuidance),
                application_detail.recovery_guidance,
            ),
            map_application_state(application_detail.state),
        )

    sdk_detail = _parse_trailer(
        error, _SDK_ERROR_TRAILER, lifecycle_pb2.SpatialAnalyzerSdkLifecycleError
    )
    if sdk_detail is not None:
        kind = _enum_at(tuple(SpatialAnalyzerSdkLifecycleFailureKind), sdk_detail.kind)
        if kind is SpatialAnalyzerSdkLifecycleFailureKind.IDENTITY_MISMATCH:
            return BriosaCompatibilityError(sdk_detail.diagnostic_code)
        if kind in {
            SpatialAnalyzerSdkLifecycleFailureKind.APPLICATION_NOT_FOUND,
            SpatialAnalyzerSdkLifecycleFailureKind.APPLICATION_AMBIGUOUS,
        }:
            return BriosaSpatialAnalyzerError(
                SpatialAnalyzerLifecycleFailureKind.APPLICATION_NOT_FOUND
                if kind is SpatialAnalyzerSdkLifecycleFailureKind.APPLICATION_NOT_FOUND
                else SpatialAnalyzerLifecycleFailureKind.APPLICATION_AMBIGUOUS,
                sdk_detail.diagnostic_code,
                _enum_at(
                    tuple(LifecycleRecoveryGuidance), sdk_detail.recovery_guidance
                ),
                # The SDK trailer establishes the current failure. A cached
                # application generation may already have gone away.
                _synthetic_application_state(kind),
            )
        return BriosaSpatialAnalyzerSdkError(
            kind,
            sdk_detail.diagnostic_code,
            _enum_at(tuple(LifecycleRecoveryGuidance), sdk_detail.recovery_guidance),
            map_sdk_state(sdk_detail.state),
        )

    try:
        operation = _parse_trailer(
            error, _OPERATION_ERROR_TRAILER, operation_outcomes_pb2.OperationError
        )
    except BriosaProtocolError:
        return BriosaTransportError(status_code, "typed-error-malformed")
    if operation is not None:
        if not operation.operation_id.strip() or not operation.diagnostic_code.strip():
            return BriosaTransportError(status_code, "typed-error-malformed")
        try:
            failure_kind = _enum_at(tuple(OperationFailureKind), operation.kind)
            failure = OperationFailure(
                operation_id=operation.operation_id,
                kind=failure_kind,
                diagnostic_code=operation.diagnostic_code,
                execution_disposition=_enum_at(
                    tuple(ExecutionDisposition), operation.execution_disposition
                ),
                recovery_guidance=_enum_at(
                    tuple(RecoveryGuidance), operation.recovery_guidance
                ),
                replay_guidance=_enum_at(
                    tuple(ReplayGuidance), operation.replay_guidance
                ),
                replay_safety=_enum_at(tuple(ReplaySafety), operation.replay_safety),
                mp_execution=(
                    map_mp_execution(operation.mp_execution)
                    if operation.HasField("mp_execution")
                    else None
                ),
                worker_generation=(
                    operation.worker_generation
                    if operation.HasField("worker_generation")
                    else None
                ),
                # Only a policy denial names a policy step; detail on any other
                # kind is dropped, and the kind itself is unchanged either way.
                policy_denial=(
                    map_policy_denial(operation.policy_denial)
                    if failure_kind is OperationFailureKind.POLICY_DENIED
                    and operation.HasField("policy_denial")
                    else None
                ),
            )
        except BriosaProtocolError:
            return BriosaTransportError(status_code, "typed-error-malformed")
        return BriosaOperationError(status_code, failure)

    if status is grpc.StatusCode.CANCELLED:
        return asyncio.CancelledError()
    return BriosaTransportError(
        status_code, f"transport-{status_code.value.replace('_', '-')}"
    )


def map_mp_execution(
    execution: operation_outcomes_pb2.MpExecutionDetails,
) -> MpExecutionDetails:
    """Map MP execution details; an unknown state is a protocol failure."""
    return MpExecutionDetails(
        state=_enum_at(tuple(MpExecutionState), execution.state),
        mp_result_code=(
            execution.mp_result_code if execution.HasField("mp_result_code") else None
        ),
        output_retrievals=tuple(
            OutputRetrievalDetails(
                field_name=item.field_name,
                state=_enum_at(tuple(OutputRetrievalState), item.state),
                diagnostic_code=(
                    item.diagnostic_code if item.HasField("diagnostic_code") else None
                ),
            )
            for item in execution.output_retrievals
        ),
    )


def _validate_compatibility(
    server: discovery_pb2.GetServerInfoResponse,
    capabilities: discovery_pb2.ListCapabilitiesResponse,
) -> None:
    if not server.HasField("version"):
        raise BriosaCompatibilityError("server-version-missing")
    version = server.version
    checks = (
        (
            version.protocol_package,
            PROTOCOL_PACKAGE,
            "server-protocol-package-mismatch",
        ),
        (
            version.spatial_analyzer_target,
            SPATIAL_ANALYZER_TARGET,
            "server-sa-target-mismatch",
        ),
        (
            capabilities.protocol_package,
            PROTOCOL_PACKAGE,
            "capability-protocol-package-mismatch",
        ),
        (
            capabilities.spatial_analyzer_target,
            SPATIAL_ANALYZER_TARGET,
            "capability-sa-target-mismatch",
        ),
    )
    for actual, expected, diagnostic_code in checks:
        if actual != expected:
            raise BriosaCompatibilityError(diagnostic_code)
    if not valid_version(version.briosa_version):
        raise BriosaCompatibilityError("server-version-invalid")
    if len(version.source_revision) != 40 or any(
        c not in "0123456789abcdef" for c in version.source_revision
    ):
        raise BriosaCompatibilityError("server-source-revision-invalid")
    major = server.compatibility.major if server.HasField("compatibility") else 0
    revision = server.compatibility.revision if server.HasField("compatibility") else 0
    if (server.HasField("compatibility") and major == 0) or not compatible(
        major, revision, version.briosa_version, version.source_revision
    ):
        raise BriosaCompatibilityError("server-contract-incompatible")
    if (
        server.target_isolation_mode
        != discovery_pb2.TARGET_ISOLATION_MODE_SINGLE_TENANT
    ):
        raise BriosaCompatibilityError("target-isolation-mode-mismatch")


def validate_installation(
    server: discovery_pb2.GetServerInfoResponse, installation: BriosaInstallation | None
) -> None:
    if installation is None:
        return
    actual = (
        server.version.briosa_version,
        server.version.source_revision,
        server.version.spatial_analyzer_target,
        server.compatibility.major,
        server.compatibility.revision,
    )
    expected = (
        installation.version,
        installation.source_revision,
        installation.spatial_analyzer_target,
        installation.contract_major,
        installation.contract_revision,
    )
    if actual != expected:
        raise BriosaCompatibilityError("server-installation-identity-mismatch")


def _parse_trailer(error: grpc.RpcError, key: str, message_type: Any) -> Any | None:
    metadata = cast(Iterable[tuple[str, str | bytes]] | None, error.trailing_metadata())
    for item_key, value in metadata or ():
        if item_key != key:
            continue
        if not isinstance(value, bytes):
            raise BriosaProtocolError("typed-error-malformed")
        try:
            return message_type.FromString(value)
        except DecodeError as decode_error:
            raise BriosaProtocolError("typed-error-malformed") from decode_error
    return None


def _rpc_status_code(status: grpc.StatusCode) -> RpcStatusCode:
    try:
        return RpcStatusCode[status.name]
    except KeyError as error:
        raise BriosaProtocolError("unknown-rpc-status") from error


def _synthetic_application_state(
    kind: SpatialAnalyzerSdkLifecycleFailureKind,
) -> SpatialAnalyzerLifecycleState:
    return SpatialAnalyzerLifecycleState(
        state_revision=0,
        application_state=(
            SpatialAnalyzerApplicationState.NOT_RUNNING
            if kind is SpatialAnalyzerSdkLifecycleFailureKind.APPLICATION_NOT_FOUND
            else SpatialAnalyzerApplicationState.AMBIGUOUS
        ),
        ownership=SpatialAnalyzerOwnership.NONE,
        application_generation=None,
        diagnostic_code=None,
    )


def _require_generation(value: int, diagnostic_code: str) -> int:
    if value <= 0:
        raise BriosaProtocolError(diagnostic_code)
    return value


def _enum_at(values: tuple[_EnumValue, ...], number: int) -> _EnumValue:
    """Map a wire number by position; a number outside the enum is a protocol failure.

    The range check comes first: protobuf keeps unknown negative numbers, and
    a negative index would pick a member from the end of the tuple.
    """
    if not 0 <= number < len(values):
        raise BriosaProtocolError("unknown-enum-value")
    return values[number]


_OpenEnum = TypeVar(
    "_OpenEnum",
    OperationAdmission,
    OperationDurationClass,
    OperationRiskFlag,
    OperationValidationStatus,
)


def _open_enum_at(enum_type: type[_OpenEnum], number: int) -> _OpenEnum:
    """Map a wire number by position; a number this client doesn't know is UNKNOWN."""
    known = tuple(member for member in enum_type if member.name != "UNKNOWN")
    return known[number] if 0 <= number < len(known) else enum_type["UNKNOWN"]
