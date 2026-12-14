from briosa import operation_outcomes_pb2 as _operation_outcomes_pb2
from briosa import version_coordinates_pb2 as _version_coordinates_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class ConfiguredSpatialAnalyzerInteractionMode(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    CONFIGURED_SPATIAL_ANALYZER_INTERACTION_MODE_UNSPECIFIED: _ClassVar[ConfiguredSpatialAnalyzerInteractionMode]
    CONFIGURED_SPATIAL_ANALYZER_INTERACTION_MODE_UNCHANGED: _ClassVar[ConfiguredSpatialAnalyzerInteractionMode]
    CONFIGURED_SPATIAL_ANALYZER_INTERACTION_MODE_SILENT: _ClassVar[ConfiguredSpatialAnalyzerInteractionMode]
    CONFIGURED_SPATIAL_ANALYZER_INTERACTION_MODE_AUTOMATIC: _ClassVar[ConfiguredSpatialAnalyzerInteractionMode]
    CONFIGURED_SPATIAL_ANALYZER_INTERACTION_MODE_MANUAL: _ClassVar[ConfiguredSpatialAnalyzerInteractionMode]

class RuntimeIdentityEvidenceSource(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    RUNTIME_IDENTITY_EVIDENCE_SOURCE_UNSPECIFIED: _ClassVar[RuntimeIdentityEvidenceSource]
    RUNTIME_IDENTITY_EVIDENCE_SOURCE_UNAVAILABLE: _ClassVar[RuntimeIdentityEvidenceSource]
    RUNTIME_IDENTITY_EVIDENCE_SOURCE_RUNTIME_VERIFICATION: _ClassVar[RuntimeIdentityEvidenceSource]
    RUNTIME_IDENTITY_EVIDENCE_SOURCE_OPERATOR_ATTESTATION: _ClassVar[RuntimeIdentityEvidenceSource]

class RuntimeIdentityMatchState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    RUNTIME_IDENTITY_MATCH_STATE_UNSPECIFIED: _ClassVar[RuntimeIdentityMatchState]
    RUNTIME_IDENTITY_MATCH_STATE_UNAVAILABLE: _ClassVar[RuntimeIdentityMatchState]
    RUNTIME_IDENTITY_MATCH_STATE_EXACT_MATCH: _ClassVar[RuntimeIdentityMatchState]
    RUNTIME_IDENTITY_MATCH_STATE_MISMATCH: _ClassVar[RuntimeIdentityMatchState]

class TargetIsolationMode(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TARGET_ISOLATION_MODE_UNSPECIFIED: _ClassVar[TargetIsolationMode]
    TARGET_ISOLATION_MODE_SINGLE_TENANT: _ClassVar[TargetIsolationMode]
    TARGET_ISOLATION_MODE_LEASE_ISOLATED: _ClassVar[TargetIsolationMode]

class WorkerRuntimeState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    WORKER_RUNTIME_STATE_UNSPECIFIED: _ClassVar[WorkerRuntimeState]
    WORKER_RUNTIME_STATE_STOPPED: _ClassVar[WorkerRuntimeState]
    WORKER_RUNTIME_STATE_STARTING: _ClassVar[WorkerRuntimeState]
    WORKER_RUNTIME_STATE_READY: _ClassVar[WorkerRuntimeState]
    WORKER_RUNTIME_STATE_DEGRADED: _ClassVar[WorkerRuntimeState]
    WORKER_RUNTIME_STATE_STOPPING: _ClassVar[WorkerRuntimeState]

class SpatialAnalyzerConnectionState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SPATIAL_ANALYZER_CONNECTION_STATE_UNSPECIFIED: _ClassVar[SpatialAnalyzerConnectionState]
    SPATIAL_ANALYZER_CONNECTION_STATE_DISCONNECTED: _ClassVar[SpatialAnalyzerConnectionState]
    SPATIAL_ANALYZER_CONNECTION_STATE_CONNECTING: _ClassVar[SpatialAnalyzerConnectionState]
    SPATIAL_ANALYZER_CONNECTION_STATE_CONNECTED: _ClassVar[SpatialAnalyzerConnectionState]
    SPATIAL_ANALYZER_CONNECTION_STATE_FAULTED: _ClassVar[SpatialAnalyzerConnectionState]
    SPATIAL_ANALYZER_CONNECTION_STATE_STOPPING: _ClassVar[SpatialAnalyzerConnectionState]

class SpatialAnalyzerExecutionReadinessState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SPATIAL_ANALYZER_EXECUTION_READINESS_STATE_UNSPECIFIED: _ClassVar[SpatialAnalyzerExecutionReadinessState]
    SPATIAL_ANALYZER_EXECUTION_READINESS_STATE_UNVERIFIED: _ClassVar[SpatialAnalyzerExecutionReadinessState]
    SPATIAL_ANALYZER_EXECUTION_READINESS_STATE_VERIFYING: _ClassVar[SpatialAnalyzerExecutionReadinessState]
    SPATIAL_ANALYZER_EXECUTION_READINESS_STATE_EXECUTION_READY: _ClassVar[SpatialAnalyzerExecutionReadinessState]
    SPATIAL_ANALYZER_EXECUTION_READINESS_STATE_COMPETING_CLIENT_SUSPECTED: _ClassVar[SpatialAnalyzerExecutionReadinessState]
    SPATIAL_ANALYZER_EXECUTION_READINESS_STATE_OPERATOR_RECOVERY_REQUIRED: _ClassVar[SpatialAnalyzerExecutionReadinessState]

class ConnectedSpatialAnalyzerVersionState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    CONNECTED_SPATIAL_ANALYZER_VERSION_STATE_UNSPECIFIED: _ClassVar[ConnectedSpatialAnalyzerVersionState]
    CONNECTED_SPATIAL_ANALYZER_VERSION_STATE_UNAVAILABLE: _ClassVar[ConnectedSpatialAnalyzerVersionState]
    CONNECTED_SPATIAL_ANALYZER_VERSION_STATE_VERIFIED_MATCH: _ClassVar[ConnectedSpatialAnalyzerVersionState]
    CONNECTED_SPATIAL_ANALYZER_VERSION_STATE_VERIFIED_MISMATCH: _ClassVar[ConnectedSpatialAnalyzerVersionState]
    CONNECTED_SPATIAL_ANALYZER_VERSION_STATE_OPERATOR_ATTESTED_MATCH: _ClassVar[ConnectedSpatialAnalyzerVersionState]
    CONNECTED_SPATIAL_ANALYZER_VERSION_STATE_OPERATOR_ATTESTED_MISMATCH: _ClassVar[ConnectedSpatialAnalyzerVersionState]

class OperationRequestOptionEffect(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    OPERATION_REQUEST_OPTION_EFFECT_UNSPECIFIED: _ClassVar[OperationRequestOptionEffect]
    OPERATION_REQUEST_OPTION_EFFECT_INTERACTIVE_UI: _ClassVar[OperationRequestOptionEffect]
    OPERATION_REQUEST_OPTION_EFFECT_BACKGROUND_WORK: _ClassVar[OperationRequestOptionEffect]

class OperationRequestOptionCondition(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    OPERATION_REQUEST_OPTION_CONDITION_UNSPECIFIED: _ClassVar[OperationRequestOptionCondition]
    OPERATION_REQUEST_OPTION_CONDITION_WHEN_TRUE: _ClassVar[OperationRequestOptionCondition]
    OPERATION_REQUEST_OPTION_CONDITION_WHEN_FALSE: _ClassVar[OperationRequestOptionCondition]
    OPERATION_REQUEST_OPTION_CONDITION_WHEN_PRESENT: _ClassVar[OperationRequestOptionCondition]
    OPERATION_REQUEST_OPTION_CONDITION_WHEN_NON_EMPTY: _ClassVar[OperationRequestOptionCondition]
    OPERATION_REQUEST_OPTION_CONDITION_WHEN_ONE_OF: _ClassVar[OperationRequestOptionCondition]

class OperationRequestOptionOmission(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    OPERATION_REQUEST_OPTION_OMISSION_UNSPECIFIED: _ClassVar[OperationRequestOptionOmission]
    OPERATION_REQUEST_OPTION_OMISSION_DOES_NOT_ACTIVATE: _ClassVar[OperationRequestOptionOmission]
    OPERATION_REQUEST_OPTION_OMISSION_ACTIVATES: _ClassVar[OperationRequestOptionOmission]
    OPERATION_REQUEST_OPTION_OMISSION_REQUIRED: _ClassVar[OperationRequestOptionOmission]

class OperationRiskFlag(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    OPERATION_RISK_FLAG_UNSPECIFIED: _ClassVar[OperationRiskFlag]
    OPERATION_RISK_FLAG_FILESYSTEM_METADATA: _ClassVar[OperationRiskFlag]
    OPERATION_RISK_FLAG_FILESYSTEM_READ: _ClassVar[OperationRiskFlag]
    OPERATION_RISK_FLAG_FILESYSTEM_WRITE: _ClassVar[OperationRiskFlag]
    OPERATION_RISK_FLAG_FILESYSTEM_DELETE: _ClassVar[OperationRiskFlag]
    OPERATION_RISK_FLAG_DESTRUCTIVE: _ClassVar[OperationRiskFlag]
    OPERATION_RISK_FLAG_CODE_EXECUTION: _ClassVar[OperationRiskFlag]
    OPERATION_RISK_FLAG_PHYSICAL_MOTION: _ClassVar[OperationRiskFlag]
    OPERATION_RISK_FLAG_DEVICE_SESSION: _ClassVar[OperationRiskFlag]
    OPERATION_RISK_FLAG_DEVICE_CONFIG: _ClassVar[OperationRiskFlag]
    OPERATION_RISK_FLAG_INTERACTIVE_UI: _ClassVar[OperationRiskFlag]
    OPERATION_RISK_FLAG_EXTERNAL_IO: _ClassVar[OperationRiskFlag]

class OperationDurationClass(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    OPERATION_DURATION_CLASS_UNSPECIFIED: _ClassVar[OperationDurationClass]
    OPERATION_DURATION_CLASS_QUICK: _ClassVar[OperationDurationClass]
    OPERATION_DURATION_CLASS_LONG_RUNNING: _ClassVar[OperationDurationClass]
    OPERATION_DURATION_CLASS_INTERACTIVE: _ClassVar[OperationDurationClass]

class OperationValidationStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    OPERATION_VALIDATION_STATUS_UNSPECIFIED: _ClassVar[OperationValidationStatus]
    OPERATION_VALIDATION_STATUS_NO_RECORDED_GAP: _ClassVar[OperationValidationStatus]
    OPERATION_VALIDATION_STATUS_FIXTURE_PENDING: _ClassVar[OperationValidationStatus]
    OPERATION_VALIDATION_STATUS_AT_RISK_UNVALIDATED: _ClassVar[OperationValidationStatus]

class OperationAdmission(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    OPERATION_ADMISSION_UNSPECIFIED: _ClassVar[OperationAdmission]
    OPERATION_ADMISSION_ADMITTED: _ClassVar[OperationAdmission]
    OPERATION_ADMISSION_DENIED_PROFILE: _ClassVar[OperationAdmission]
    OPERATION_ADMISSION_DENIED_FLAG: _ClassVar[OperationAdmission]
    OPERATION_ADMISSION_DENIED_OVERRIDE: _ClassVar[OperationAdmission]
    OPERATION_ADMISSION_DENIED_EXCLUSIVE: _ClassVar[OperationAdmission]
    OPERATION_ADMISSION_DENIED_UNREVIEWED: _ClassVar[OperationAdmission]

class OperationExecutionScope(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    OPERATION_EXECUTION_SCOPE_UNSPECIFIED: _ClassVar[OperationExecutionScope]
    OPERATION_EXECUTION_SCOPE_SELF_CONTAINED: _ClassVar[OperationExecutionScope]
    OPERATION_EXECUTION_SCOPE_GLOBAL_STATE_READ: _ClassVar[OperationExecutionScope]
    OPERATION_EXECUTION_SCOPE_GLOBAL_STATE_MUTATION: _ClassVar[OperationExecutionScope]
    OPERATION_EXECUTION_SCOPE_EXCLUSIVE_WORKFLOW: _ClassVar[OperationExecutionScope]
    OPERATION_EXECUTION_SCOPE_UNKNOWN: _ClassVar[OperationExecutionScope]

class OperationEffect(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    OPERATION_EFFECT_UNSPECIFIED: _ClassVar[OperationEffect]
    OPERATION_EFFECT_READ_ONLY: _ClassVar[OperationEffect]
    OPERATION_EFFECT_MUTATING: _ClassVar[OperationEffect]
    OPERATION_EFFECT_UNKNOWN: _ClassVar[OperationEffect]
CONFIGURED_SPATIAL_ANALYZER_INTERACTION_MODE_UNSPECIFIED: ConfiguredSpatialAnalyzerInteractionMode
CONFIGURED_SPATIAL_ANALYZER_INTERACTION_MODE_UNCHANGED: ConfiguredSpatialAnalyzerInteractionMode
CONFIGURED_SPATIAL_ANALYZER_INTERACTION_MODE_SILENT: ConfiguredSpatialAnalyzerInteractionMode
CONFIGURED_SPATIAL_ANALYZER_INTERACTION_MODE_AUTOMATIC: ConfiguredSpatialAnalyzerInteractionMode
CONFIGURED_SPATIAL_ANALYZER_INTERACTION_MODE_MANUAL: ConfiguredSpatialAnalyzerInteractionMode
RUNTIME_IDENTITY_EVIDENCE_SOURCE_UNSPECIFIED: RuntimeIdentityEvidenceSource
RUNTIME_IDENTITY_EVIDENCE_SOURCE_UNAVAILABLE: RuntimeIdentityEvidenceSource
RUNTIME_IDENTITY_EVIDENCE_SOURCE_RUNTIME_VERIFICATION: RuntimeIdentityEvidenceSource
RUNTIME_IDENTITY_EVIDENCE_SOURCE_OPERATOR_ATTESTATION: RuntimeIdentityEvidenceSource
RUNTIME_IDENTITY_MATCH_STATE_UNSPECIFIED: RuntimeIdentityMatchState
RUNTIME_IDENTITY_MATCH_STATE_UNAVAILABLE: RuntimeIdentityMatchState
RUNTIME_IDENTITY_MATCH_STATE_EXACT_MATCH: RuntimeIdentityMatchState
RUNTIME_IDENTITY_MATCH_STATE_MISMATCH: RuntimeIdentityMatchState
TARGET_ISOLATION_MODE_UNSPECIFIED: TargetIsolationMode
TARGET_ISOLATION_MODE_SINGLE_TENANT: TargetIsolationMode
TARGET_ISOLATION_MODE_LEASE_ISOLATED: TargetIsolationMode
WORKER_RUNTIME_STATE_UNSPECIFIED: WorkerRuntimeState
WORKER_RUNTIME_STATE_STOPPED: WorkerRuntimeState
WORKER_RUNTIME_STATE_STARTING: WorkerRuntimeState
WORKER_RUNTIME_STATE_READY: WorkerRuntimeState
WORKER_RUNTIME_STATE_DEGRADED: WorkerRuntimeState
WORKER_RUNTIME_STATE_STOPPING: WorkerRuntimeState
SPATIAL_ANALYZER_CONNECTION_STATE_UNSPECIFIED: SpatialAnalyzerConnectionState
SPATIAL_ANALYZER_CONNECTION_STATE_DISCONNECTED: SpatialAnalyzerConnectionState
SPATIAL_ANALYZER_CONNECTION_STATE_CONNECTING: SpatialAnalyzerConnectionState
SPATIAL_ANALYZER_CONNECTION_STATE_CONNECTED: SpatialAnalyzerConnectionState
SPATIAL_ANALYZER_CONNECTION_STATE_FAULTED: SpatialAnalyzerConnectionState
SPATIAL_ANALYZER_CONNECTION_STATE_STOPPING: SpatialAnalyzerConnectionState
SPATIAL_ANALYZER_EXECUTION_READINESS_STATE_UNSPECIFIED: SpatialAnalyzerExecutionReadinessState
SPATIAL_ANALYZER_EXECUTION_READINESS_STATE_UNVERIFIED: SpatialAnalyzerExecutionReadinessState
SPATIAL_ANALYZER_EXECUTION_READINESS_STATE_VERIFYING: SpatialAnalyzerExecutionReadinessState
SPATIAL_ANALYZER_EXECUTION_READINESS_STATE_EXECUTION_READY: SpatialAnalyzerExecutionReadinessState
SPATIAL_ANALYZER_EXECUTION_READINESS_STATE_COMPETING_CLIENT_SUSPECTED: SpatialAnalyzerExecutionReadinessState
SPATIAL_ANALYZER_EXECUTION_READINESS_STATE_OPERATOR_RECOVERY_REQUIRED: SpatialAnalyzerExecutionReadinessState
CONNECTED_SPATIAL_ANALYZER_VERSION_STATE_UNSPECIFIED: ConnectedSpatialAnalyzerVersionState
CONNECTED_SPATIAL_ANALYZER_VERSION_STATE_UNAVAILABLE: ConnectedSpatialAnalyzerVersionState
CONNECTED_SPATIAL_ANALYZER_VERSION_STATE_VERIFIED_MATCH: ConnectedSpatialAnalyzerVersionState
CONNECTED_SPATIAL_ANALYZER_VERSION_STATE_VERIFIED_MISMATCH: ConnectedSpatialAnalyzerVersionState
CONNECTED_SPATIAL_ANALYZER_VERSION_STATE_OPERATOR_ATTESTED_MATCH: ConnectedSpatialAnalyzerVersionState
CONNECTED_SPATIAL_ANALYZER_VERSION_STATE_OPERATOR_ATTESTED_MISMATCH: ConnectedSpatialAnalyzerVersionState
OPERATION_REQUEST_OPTION_EFFECT_UNSPECIFIED: OperationRequestOptionEffect
OPERATION_REQUEST_OPTION_EFFECT_INTERACTIVE_UI: OperationRequestOptionEffect
OPERATION_REQUEST_OPTION_EFFECT_BACKGROUND_WORK: OperationRequestOptionEffect
OPERATION_REQUEST_OPTION_CONDITION_UNSPECIFIED: OperationRequestOptionCondition
OPERATION_REQUEST_OPTION_CONDITION_WHEN_TRUE: OperationRequestOptionCondition
OPERATION_REQUEST_OPTION_CONDITION_WHEN_FALSE: OperationRequestOptionCondition
OPERATION_REQUEST_OPTION_CONDITION_WHEN_PRESENT: OperationRequestOptionCondition
OPERATION_REQUEST_OPTION_CONDITION_WHEN_NON_EMPTY: OperationRequestOptionCondition
OPERATION_REQUEST_OPTION_CONDITION_WHEN_ONE_OF: OperationRequestOptionCondition
OPERATION_REQUEST_OPTION_OMISSION_UNSPECIFIED: OperationRequestOptionOmission
OPERATION_REQUEST_OPTION_OMISSION_DOES_NOT_ACTIVATE: OperationRequestOptionOmission
OPERATION_REQUEST_OPTION_OMISSION_ACTIVATES: OperationRequestOptionOmission
OPERATION_REQUEST_OPTION_OMISSION_REQUIRED: OperationRequestOptionOmission
OPERATION_RISK_FLAG_UNSPECIFIED: OperationRiskFlag
OPERATION_RISK_FLAG_FILESYSTEM_METADATA: OperationRiskFlag
OPERATION_RISK_FLAG_FILESYSTEM_READ: OperationRiskFlag
OPERATION_RISK_FLAG_FILESYSTEM_WRITE: OperationRiskFlag
OPERATION_RISK_FLAG_FILESYSTEM_DELETE: OperationRiskFlag
OPERATION_RISK_FLAG_DESTRUCTIVE: OperationRiskFlag
OPERATION_RISK_FLAG_CODE_EXECUTION: OperationRiskFlag
OPERATION_RISK_FLAG_PHYSICAL_MOTION: OperationRiskFlag
OPERATION_RISK_FLAG_DEVICE_SESSION: OperationRiskFlag
OPERATION_RISK_FLAG_DEVICE_CONFIG: OperationRiskFlag
OPERATION_RISK_FLAG_INTERACTIVE_UI: OperationRiskFlag
OPERATION_RISK_FLAG_EXTERNAL_IO: OperationRiskFlag
OPERATION_DURATION_CLASS_UNSPECIFIED: OperationDurationClass
OPERATION_DURATION_CLASS_QUICK: OperationDurationClass
OPERATION_DURATION_CLASS_LONG_RUNNING: OperationDurationClass
OPERATION_DURATION_CLASS_INTERACTIVE: OperationDurationClass
OPERATION_VALIDATION_STATUS_UNSPECIFIED: OperationValidationStatus
OPERATION_VALIDATION_STATUS_NO_RECORDED_GAP: OperationValidationStatus
OPERATION_VALIDATION_STATUS_FIXTURE_PENDING: OperationValidationStatus
OPERATION_VALIDATION_STATUS_AT_RISK_UNVALIDATED: OperationValidationStatus
OPERATION_ADMISSION_UNSPECIFIED: OperationAdmission
OPERATION_ADMISSION_ADMITTED: OperationAdmission
OPERATION_ADMISSION_DENIED_PROFILE: OperationAdmission
OPERATION_ADMISSION_DENIED_FLAG: OperationAdmission
OPERATION_ADMISSION_DENIED_OVERRIDE: OperationAdmission
OPERATION_ADMISSION_DENIED_EXCLUSIVE: OperationAdmission
OPERATION_ADMISSION_DENIED_UNREVIEWED: OperationAdmission
OPERATION_EXECUTION_SCOPE_UNSPECIFIED: OperationExecutionScope
OPERATION_EXECUTION_SCOPE_SELF_CONTAINED: OperationExecutionScope
OPERATION_EXECUTION_SCOPE_GLOBAL_STATE_READ: OperationExecutionScope
OPERATION_EXECUTION_SCOPE_GLOBAL_STATE_MUTATION: OperationExecutionScope
OPERATION_EXECUTION_SCOPE_EXCLUSIVE_WORKFLOW: OperationExecutionScope
OPERATION_EXECUTION_SCOPE_UNKNOWN: OperationExecutionScope
OPERATION_EFFECT_UNSPECIFIED: OperationEffect
OPERATION_EFFECT_READ_ONLY: OperationEffect
OPERATION_EFFECT_MUTATING: OperationEffect
OPERATION_EFFECT_UNKNOWN: OperationEffect

class GetServerInfoRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class GetServerInfoResponse(_message.Message):
    __slots__ = ("version", "worker_state", "spatial_analyzer_connection_state", "ready_for_mp", "connected_spatial_analyzer_version", "connected_spatial_analyzer_version_state", "spatial_analyzer_execution_readiness_state", "target_isolation_mode", "activated_sdk_identity", "connected_spatial_analyzer_identity", "compatibility", "lifecycle_bounds", "configured_spatial_analyzer_interaction_mode")
    VERSION_FIELD_NUMBER: _ClassVar[int]
    WORKER_STATE_FIELD_NUMBER: _ClassVar[int]
    SPATIAL_ANALYZER_CONNECTION_STATE_FIELD_NUMBER: _ClassVar[int]
    READY_FOR_MP_FIELD_NUMBER: _ClassVar[int]
    CONNECTED_SPATIAL_ANALYZER_VERSION_FIELD_NUMBER: _ClassVar[int]
    CONNECTED_SPATIAL_ANALYZER_VERSION_STATE_FIELD_NUMBER: _ClassVar[int]
    SPATIAL_ANALYZER_EXECUTION_READINESS_STATE_FIELD_NUMBER: _ClassVar[int]
    TARGET_ISOLATION_MODE_FIELD_NUMBER: _ClassVar[int]
    ACTIVATED_SDK_IDENTITY_FIELD_NUMBER: _ClassVar[int]
    CONNECTED_SPATIAL_ANALYZER_IDENTITY_FIELD_NUMBER: _ClassVar[int]
    COMPATIBILITY_FIELD_NUMBER: _ClassVar[int]
    LIFECYCLE_BOUNDS_FIELD_NUMBER: _ClassVar[int]
    CONFIGURED_SPATIAL_ANALYZER_INTERACTION_MODE_FIELD_NUMBER: _ClassVar[int]
    version: _version_coordinates_pb2.VersionCoordinates
    worker_state: WorkerRuntimeState
    spatial_analyzer_connection_state: SpatialAnalyzerConnectionState
    ready_for_mp: bool
    connected_spatial_analyzer_version: str
    connected_spatial_analyzer_version_state: ConnectedSpatialAnalyzerVersionState
    spatial_analyzer_execution_readiness_state: SpatialAnalyzerExecutionReadinessState
    target_isolation_mode: TargetIsolationMode
    activated_sdk_identity: RuntimeIdentityEvidence
    connected_spatial_analyzer_identity: RuntimeIdentityEvidence
    compatibility: CompatibilityContract
    lifecycle_bounds: LifecycleBounds
    configured_spatial_analyzer_interaction_mode: ConfiguredSpatialAnalyzerInteractionMode
    def __init__(self, version: _Optional[_Union[_version_coordinates_pb2.VersionCoordinates, _Mapping]] = ..., worker_state: _Optional[_Union[WorkerRuntimeState, str]] = ..., spatial_analyzer_connection_state: _Optional[_Union[SpatialAnalyzerConnectionState, str]] = ..., ready_for_mp: bool = ..., connected_spatial_analyzer_version: _Optional[str] = ..., connected_spatial_analyzer_version_state: _Optional[_Union[ConnectedSpatialAnalyzerVersionState, str]] = ..., spatial_analyzer_execution_readiness_state: _Optional[_Union[SpatialAnalyzerExecutionReadinessState, str]] = ..., target_isolation_mode: _Optional[_Union[TargetIsolationMode, str]] = ..., activated_sdk_identity: _Optional[_Union[RuntimeIdentityEvidence, _Mapping]] = ..., connected_spatial_analyzer_identity: _Optional[_Union[RuntimeIdentityEvidence, _Mapping]] = ..., compatibility: _Optional[_Union[CompatibilityContract, _Mapping]] = ..., lifecycle_bounds: _Optional[_Union[LifecycleBounds, _Mapping]] = ..., configured_spatial_analyzer_interaction_mode: _Optional[_Union[ConfiguredSpatialAnalyzerInteractionMode, str]] = ...) -> None: ...

class LifecycleBounds(_message.Message):
    __slots__ = ("start_sdk_milliseconds", "launch_spatial_analyzer_milliseconds", "connect_spatial_analyzer_milliseconds", "recover_sdk_milliseconds", "stop_sdk_milliseconds", "close_owned_spatial_analyzer_milliseconds", "startup_with_launch_milliseconds", "startup_without_launch_milliseconds", "host_graceful_shutdown")
    START_SDK_MILLISECONDS_FIELD_NUMBER: _ClassVar[int]
    LAUNCH_SPATIAL_ANALYZER_MILLISECONDS_FIELD_NUMBER: _ClassVar[int]
    CONNECT_SPATIAL_ANALYZER_MILLISECONDS_FIELD_NUMBER: _ClassVar[int]
    RECOVER_SDK_MILLISECONDS_FIELD_NUMBER: _ClassVar[int]
    STOP_SDK_MILLISECONDS_FIELD_NUMBER: _ClassVar[int]
    CLOSE_OWNED_SPATIAL_ANALYZER_MILLISECONDS_FIELD_NUMBER: _ClassVar[int]
    STARTUP_WITH_LAUNCH_MILLISECONDS_FIELD_NUMBER: _ClassVar[int]
    STARTUP_WITHOUT_LAUNCH_MILLISECONDS_FIELD_NUMBER: _ClassVar[int]
    HOST_GRACEFUL_SHUTDOWN_FIELD_NUMBER: _ClassVar[int]
    start_sdk_milliseconds: int
    launch_spatial_analyzer_milliseconds: int
    connect_spatial_analyzer_milliseconds: int
    recover_sdk_milliseconds: int
    stop_sdk_milliseconds: int
    close_owned_spatial_analyzer_milliseconds: int
    startup_with_launch_milliseconds: int
    startup_without_launch_milliseconds: int
    host_graceful_shutdown: GracefulShutdownBound
    def __init__(self, start_sdk_milliseconds: _Optional[int] = ..., launch_spatial_analyzer_milliseconds: _Optional[int] = ..., connect_spatial_analyzer_milliseconds: _Optional[int] = ..., recover_sdk_milliseconds: _Optional[int] = ..., stop_sdk_milliseconds: _Optional[int] = ..., close_owned_spatial_analyzer_milliseconds: _Optional[int] = ..., startup_with_launch_milliseconds: _Optional[int] = ..., startup_without_launch_milliseconds: _Optional[int] = ..., host_graceful_shutdown: _Optional[_Union[GracefulShutdownBound, _Mapping]] = ...) -> None: ...

class GracefulShutdownBound(_message.Message):
    __slots__ = ("finite_milliseconds", "unbounded")
    FINITE_MILLISECONDS_FIELD_NUMBER: _ClassVar[int]
    UNBOUNDED_FIELD_NUMBER: _ClassVar[int]
    finite_milliseconds: int
    unbounded: UnboundedShutdownWait
    def __init__(self, finite_milliseconds: _Optional[int] = ..., unbounded: _Optional[_Union[UnboundedShutdownWait, _Mapping]] = ...) -> None: ...

class UnboundedShutdownWait(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class CompatibilityContract(_message.Message):
    __slots__ = ("major", "revision")
    MAJOR_FIELD_NUMBER: _ClassVar[int]
    REVISION_FIELD_NUMBER: _ClassVar[int]
    major: int
    revision: int
    def __init__(self, major: _Optional[int] = ..., revision: _Optional[int] = ...) -> None: ...

class RuntimeIdentityEvidence(_message.Message):
    __slots__ = ("version", "source", "match_state")
    VERSION_FIELD_NUMBER: _ClassVar[int]
    SOURCE_FIELD_NUMBER: _ClassVar[int]
    MATCH_STATE_FIELD_NUMBER: _ClassVar[int]
    version: str
    source: RuntimeIdentityEvidenceSource
    match_state: RuntimeIdentityMatchState
    def __init__(self, version: _Optional[str] = ..., source: _Optional[_Union[RuntimeIdentityEvidenceSource, str]] = ..., match_state: _Optional[_Union[RuntimeIdentityMatchState, str]] = ...) -> None: ...

class ListCapabilitiesRequest(_message.Message):
    __slots__ = ("include_denied",)
    INCLUDE_DENIED_FIELD_NUMBER: _ClassVar[int]
    include_denied: bool
    def __init__(self, include_denied: bool = ...) -> None: ...

class ListCapabilitiesResponse(_message.Message):
    __slots__ = ("spatial_analyzer_target", "protocol_package", "operations", "admission_profile", "policy_fingerprint")
    SPATIAL_ANALYZER_TARGET_FIELD_NUMBER: _ClassVar[int]
    PROTOCOL_PACKAGE_FIELD_NUMBER: _ClassVar[int]
    OPERATIONS_FIELD_NUMBER: _ClassVar[int]
    ADMISSION_PROFILE_FIELD_NUMBER: _ClassVar[int]
    POLICY_FINGERPRINT_FIELD_NUMBER: _ClassVar[int]
    spatial_analyzer_target: str
    protocol_package: str
    operations: _containers.RepeatedCompositeFieldContainer[OperationCapability]
    admission_profile: str
    policy_fingerprint: str
    def __init__(self, spatial_analyzer_target: _Optional[str] = ..., protocol_package: _Optional[str] = ..., operations: _Optional[_Iterable[_Union[OperationCapability, _Mapping]]] = ..., admission_profile: _Optional[str] = ..., policy_fingerprint: _Optional[str] = ...) -> None: ...

class OperationCapability(_message.Message):
    __slots__ = ("operation_id", "grpc_service", "rpc", "fully_qualified_method", "effect", "replay_safety", "execution_scope", "risk_flags", "duration_class", "validation_status", "admission", "policy_denial", "request_options", "mp_step")
    OPERATION_ID_FIELD_NUMBER: _ClassVar[int]
    GRPC_SERVICE_FIELD_NUMBER: _ClassVar[int]
    RPC_FIELD_NUMBER: _ClassVar[int]
    FULLY_QUALIFIED_METHOD_FIELD_NUMBER: _ClassVar[int]
    EFFECT_FIELD_NUMBER: _ClassVar[int]
    REPLAY_SAFETY_FIELD_NUMBER: _ClassVar[int]
    EXECUTION_SCOPE_FIELD_NUMBER: _ClassVar[int]
    RISK_FLAGS_FIELD_NUMBER: _ClassVar[int]
    DURATION_CLASS_FIELD_NUMBER: _ClassVar[int]
    VALIDATION_STATUS_FIELD_NUMBER: _ClassVar[int]
    ADMISSION_FIELD_NUMBER: _ClassVar[int]
    POLICY_DENIAL_FIELD_NUMBER: _ClassVar[int]
    REQUEST_OPTIONS_FIELD_NUMBER: _ClassVar[int]
    MP_STEP_FIELD_NUMBER: _ClassVar[int]
    operation_id: str
    grpc_service: str
    rpc: str
    fully_qualified_method: str
    effect: OperationEffect
    replay_safety: _operation_outcomes_pb2.ReplaySafety
    execution_scope: OperationExecutionScope
    risk_flags: _containers.RepeatedScalarFieldContainer[OperationRiskFlag]
    duration_class: OperationDurationClass
    validation_status: OperationValidationStatus
    admission: OperationAdmission
    policy_denial: _operation_outcomes_pb2.PolicyDenialDetails
    request_options: OperationRequestOptions
    mp_step: str
    def __init__(self, operation_id: _Optional[str] = ..., grpc_service: _Optional[str] = ..., rpc: _Optional[str] = ..., fully_qualified_method: _Optional[str] = ..., effect: _Optional[_Union[OperationEffect, str]] = ..., replay_safety: _Optional[_Union[_operation_outcomes_pb2.ReplaySafety, str]] = ..., execution_scope: _Optional[_Union[OperationExecutionScope, str]] = ..., risk_flags: _Optional[_Iterable[_Union[OperationRiskFlag, str]]] = ..., duration_class: _Optional[_Union[OperationDurationClass, str]] = ..., validation_status: _Optional[_Union[OperationValidationStatus, str]] = ..., admission: _Optional[_Union[OperationAdmission, str]] = ..., policy_denial: _Optional[_Union[_operation_outcomes_pb2.PolicyDenialDetails, _Mapping]] = ..., request_options: _Optional[_Union[OperationRequestOptions, _Mapping]] = ..., mp_step: _Optional[str] = ...) -> None: ...

class OperationRequestOptions(_message.Message):
    __slots__ = ("options",)
    OPTIONS_FIELD_NUMBER: _ClassVar[int]
    options: _containers.RepeatedCompositeFieldContainer[OperationRequestOption]
    def __init__(self, options: _Optional[_Iterable[_Union[OperationRequestOption, _Mapping]]] = ...) -> None: ...

class OperationRequestOption(_message.Message):
    __slots__ = ("field_name", "effect", "condition", "enabling_enum_values", "omission", "admission", "policy_denial")
    FIELD_NAME_FIELD_NUMBER: _ClassVar[int]
    EFFECT_FIELD_NUMBER: _ClassVar[int]
    CONDITION_FIELD_NUMBER: _ClassVar[int]
    ENABLING_ENUM_VALUES_FIELD_NUMBER: _ClassVar[int]
    OMISSION_FIELD_NUMBER: _ClassVar[int]
    ADMISSION_FIELD_NUMBER: _ClassVar[int]
    POLICY_DENIAL_FIELD_NUMBER: _ClassVar[int]
    field_name: str
    effect: OperationRequestOptionEffect
    condition: OperationRequestOptionCondition
    enabling_enum_values: _containers.RepeatedScalarFieldContainer[str]
    omission: OperationRequestOptionOmission
    admission: OperationAdmission
    policy_denial: _operation_outcomes_pb2.PolicyDenialDetails
    def __init__(self, field_name: _Optional[str] = ..., effect: _Optional[_Union[OperationRequestOptionEffect, str]] = ..., condition: _Optional[_Union[OperationRequestOptionCondition, str]] = ..., enabling_enum_values: _Optional[_Iterable[str]] = ..., omission: _Optional[_Union[OperationRequestOptionOmission, str]] = ..., admission: _Optional[_Union[OperationAdmission, str]] = ..., policy_denial: _Optional[_Union[_operation_outcomes_pb2.PolicyDenialDetails, _Mapping]] = ...) -> None: ...
