"""A call refused on a retired worker keeps its own typed failure (briosa#563).

A watchdog expiry or a worker failure retires the worker generation. Server
0.14.0 then refuses each later MP call before dispatch until the lifecycle
owner recovers the SDK. The refusal describes the refused call only: the
interrupted call keeps its unknown outcome, and the client neither sends a
call again nor starts recovery by itself.
"""

from __future__ import annotations

import asyncio
from typing import Any

import grpc
import pytest
from facade_support import FakeRpcError, RecordingTransport, started_client

from briosa import (
    BriosaClient,
    BriosaOperationError,
    CollectionName,
    ExecutionDisposition,
    OperationFailure,
    OperationFailureKind,
    RecoveryGuidance,
    ReplayGuidance,
    ReplaySafety,
    RpcStatusCode,
    SpatialAnalyzerSdkIncident,
    SpatialAnalyzerSdkRecoveryMode,
    SpatialAnalyzerSdkRecoveryState,
    SpatialAnalyzerSdkState,
    SpatialAnalyzerSdkTerminationKind,
    discovery_pb2,
    lifecycle_pb2,
    operation_outcomes_pb2,
)

DELETE_COLLECTION = "/briosa.ConstructionOperations/DeleteCollection"
GET_WORKING_DIRECTORY = "/briosa.FileOperations/GetWorkingDirectory"
RETIRED = 1

# How the server reports the call that was running when the worker was lost:
# the wire kind, its public member and the diagnostic code.
WATCHDOG = (
    operation_outcomes_pb2.OPERATION_FAILURE_KIND_WORKER_WATCHDOG_TIMEOUT,
    OperationFailureKind.WORKER_WATCHDOG_TIMEOUT,
    "worker-execution-watchdog-timeout",
)
WORKER_EXIT = (
    operation_outcomes_pb2.OPERATION_FAILURE_KIND_WORKER_FAILURE,
    OperationFailureKind.WORKER_FAILURE,
    "worker-exited-during-execution",
)


class RetiredWorkerTransport(RecordingTransport):
    """Record SDK lifecycle transitions and report a generation as retired."""

    def __init__(self) -> None:
        super().__init__()
        self.transitions: list[tuple[str, int | None]] = []
        self.generation = RETIRED
        self.retired = False

    async def start_sdk(
        self, *args: Any, **kwargs: Any
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState:
        self.transitions.append(("start", None))
        return await super().start_sdk(*args, **kwargs)

    async def connect_sdk(
        self, expected_generation: int, **kwargs: Any
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState:
        self.transitions.append(("connect", expected_generation))
        return await super().connect_sdk(expected_generation, **kwargs)

    async def stop_sdk(
        self, expected_generation: int, timeout: float | None = None
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState:
        self.transitions.append(("stop", expected_generation))
        return await super().stop_sdk(expected_generation, timeout)

    async def recover_sdk(
        self, expected_generation: int, timeout: float | None = None
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState:
        self.transitions.append(("recover", expected_generation))
        self.generation = expected_generation + 1
        return self._retired_state()

    async def get_sdk_state(
        self, *args: Any, **kwargs: Any
    ) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState:
        if not self.retired:
            return await super().get_sdk_state(*args, **kwargs)
        return self._retired_state()

    def _retired_state(self) -> lifecycle_pb2.SpatialAnalyzerSdkLifecycleState:
        """Report the faulted generation, or its disconnected replacement."""
        replaced = self.generation != RETIRED
        available = lifecycle_pb2.SPATIAL_ANALYZER_SDK_RECOVERY_STATE_RECOVERY_AVAILABLE
        return lifecycle_pb2.SpatialAnalyzerSdkLifecycleState(
            state_revision=2 + self.generation,
            sdk_state=(
                lifecycle_pb2.SPATIAL_ANALYZER_SDK_STATE_RUNNING
                if replaced
                else lifecycle_pb2.SPATIAL_ANALYZER_SDK_STATE_FAULTED
            ),
            sdk_generation=self.generation,
            connection_state=(
                discovery_pb2.SPATIAL_ANALYZER_CONNECTION_STATE_DISCONNECTED
                if replaced
                else discovery_pb2.SPATIAL_ANALYZER_CONNECTION_STATE_FAULTED
            ),
            execution_readiness_state=(
                discovery_pb2.SPATIAL_ANALYZER_EXECUTION_READINESS_STATE_UNVERIFIED
            ),
            ready_for_mp=False,
            recovery_state=(
                lifecycle_pb2.SPATIAL_ANALYZER_SDK_RECOVERY_STATE_NOT_REQUIRED
                if replaced
                else available
            ),
            last_incident={
                "sdk_generation": RETIRED,
                "termination_kind": (
                    lifecycle_pb2.SPATIAL_ANALYZER_SDK_TERMINATION_KIND_WATCHDOG_TERMINATED
                ),
                "execution_disposition": (
                    operation_outcomes_pb2.EXECUTION_DISPOSITION_STARTED_OUTCOME_UNKNOWN
                ),
                "operation_id": "construction_operations.delete_collection",
                "diagnostic_code": WATCHDOG[2],
            },
        )


def failed(detail: operation_outcomes_pb2.OperationError) -> FakeRpcError:
    return FakeRpcError(
        grpc.StatusCode.UNAVAILABLE,
        (("briosa-operation-error-bin", detail.SerializeToString()),),
    )


def refusal(
    diagnostic_code: str,
    guidance: operation_outcomes_pb2.RecoveryGuidance,
    generation: int,
) -> operation_outcomes_pb2.OperationError:
    """Build the detail of a call the server refused before dispatch."""
    return operation_outcomes_pb2.OperationError(
        worker_generation=generation,
        operation_id="file_operations.get_working_directory",
        kind=operation_outcomes_pb2.OPERATION_FAILURE_KIND_WORKER_UNAVAILABLE,
        diagnostic_code=diagnostic_code,
        execution_disposition=operation_outcomes_pb2.EXECUTION_DISPOSITION_NOT_STARTED,
        recovery_guidance=guidance,
        replay_guidance=operation_outcomes_pb2.REPLAY_GUIDANCE_MAY_REPLAY,
        replay_safety=operation_outcomes_pb2.REPLAY_SAFETY_SAFE,
    )


async def lose_a_call_then_send_another(
    client: BriosaClient,
    transport: RetiredWorkerTransport,
    kind: operation_outcomes_pb2.OperationFailureKind,
    code: str,
) -> tuple[BriosaOperationError, BriosaOperationError]:
    """Fail one call with an unknown outcome and have the next one refused."""
    transport.queue(
        DELETE_COLLECTION,
        failed(
            operation_outcomes_pb2.OperationError(
                operation_id="construction_operations.delete_collection",
                kind=kind,
                diagnostic_code=code,
                worker_generation=RETIRED,
                execution_disposition=(
                    operation_outcomes_pb2.EXECUTION_DISPOSITION_STARTED_OUTCOME_UNKNOWN
                ),
                recovery_guidance=(
                    operation_outcomes_pb2.RECOVERY_GUIDANCE_WORKER_REPLACEMENT
                ),
                replay_guidance=(
                    operation_outcomes_pb2.REPLAY_GUIDANCE_RECONCILE_BEFORE_REPLAY
                ),
                replay_safety=operation_outcomes_pb2.REPLAY_SAFETY_UNSAFE,
            )
        ),
    )
    transport.queue(
        GET_WORKING_DIRECTORY,
        failed(
            refusal(
                "sdk-recovery-required",
                operation_outcomes_pb2.RECOVERY_GUIDANCE_WORKER_REPLACEMENT,
                RETIRED,
            )
        ),
    )
    with pytest.raises(BriosaOperationError) as interrupted:
        await client.construction_operations.delete_collection(
            CollectionName(name="Scratch")
        )
    transport.retired = True
    with pytest.raises(BriosaOperationError) as refused:
        await client.get_working_directory()
    return interrupted.value, refused.value


async def sent_paths(transport: RecordingTransport) -> list[str]:
    """List the MP requests sent so far, once nothing else is running."""
    for _ in range(3):
        await asyncio.sleep(0)
    assert asyncio.all_tasks() == {asyncio.current_task()}
    return [path for path, _request, _timeout in transport.requests]


@pytest.mark.parametrize(
    ("kind", "public_kind", "code"),
    [WATCHDOG, WORKER_EXIT],
    ids=["watchdog", "worker-exit"],
)
async def test_a_later_call_on_a_retired_worker_is_refused_as_its_own_outcome(
    kind: operation_outcomes_pb2.OperationFailureKind,
    public_kind: OperationFailureKind,
    code: str,
) -> None:
    transport = RetiredWorkerTransport()
    client = await started_client(transport)
    try:
        startup = list(transport.transitions)
        interrupted, refused = await lose_a_call_then_send_another(
            client, transport, kind, code
        )
        # Each call went out once, and the client started no recovery, restart
        # or reconnect.
        assert await sent_paths(transport) == [DELETE_COLLECTION, GET_WORKING_DIRECTORY]
        assert transport.transitions == startup
    finally:
        await client.aclose()

    assert refused.status_code is RpcStatusCode.UNAVAILABLE
    assert refused.failure == OperationFailure(
        operation_id="file_operations.get_working_directory",
        kind=OperationFailureKind.WORKER_UNAVAILABLE,
        diagnostic_code="sdk-recovery-required",
        execution_disposition=ExecutionDisposition.NOT_STARTED,
        recovery_guidance=RecoveryGuidance.WORKER_REPLACEMENT,
        replay_guidance=ReplayGuidance.MAY_REPLAY,
        replay_safety=ReplaySafety.SAFE,
        mp_execution=None,
        worker_generation=RETIRED,
    )
    assert refused.completion_unknown is False
    assert refused.reconciliation_required is False

    # The refusal leaves the interrupted call as the server reported it.
    assert interrupted.status_code is RpcStatusCode.UNAVAILABLE
    assert interrupted.failure == OperationFailure(
        operation_id="construction_operations.delete_collection",
        kind=public_kind,
        diagnostic_code=code,
        execution_disposition=ExecutionDisposition.STARTED_OUTCOME_UNKNOWN,
        recovery_guidance=RecoveryGuidance.WORKER_REPLACEMENT,
        replay_guidance=ReplayGuidance.RECONCILE_BEFORE_REPLAY,
        replay_safety=ReplaySafety.UNSAFE,
        mp_execution=None,
        worker_generation=RETIRED,
    )
    assert interrupted.completion_unknown is True
    assert interrupted.reconciliation_required is True


async def test_explicit_recovery_names_the_retired_generation_and_replays_nothing() -> (
    None
):
    kind, _public_kind, code = WATCHDOG
    transport = RetiredWorkerTransport()
    client = await started_client(transport)
    try:
        startup = list(transport.transitions)
        interrupted, _refused = await lose_a_call_then_send_another(
            client, transport, kind, code
        )
        faulted = await client.get_spatial_analyzer_sdk_state()
        assert transport.transitions == startup
        recovered = await client.recover_spatial_analyzer_sdk(
            SpatialAnalyzerSdkRecoveryMode.REPLACE_WITHOUT_REPLAY
        )
        assert transport.transitions == [*startup, ("recover", RETIRED)]
        assert await sent_paths(transport) == [DELETE_COLLECTION, GET_WORKING_DIRECTORY]
    finally:
        await client.aclose()

    assert faulted.sdk_state is SpatialAnalyzerSdkState.FAULTED
    assert faulted.recovery_state is SpatialAnalyzerSdkRecoveryState.RECOVERY_AVAILABLE
    assert faulted.sdk_generation == RETIRED
    assert not faulted.ready_for_mp
    # The replacement is a new, disconnected generation. It does not settle
    # the interrupted call, whose record the lifecycle state keeps.
    assert recovered.sdk_generation == RETIRED + 1
    assert recovered.recovery_state is SpatialAnalyzerSdkRecoveryState.NOT_REQUIRED
    assert not recovered.ready_for_mp
    assert faulted.last_incident == recovered.last_incident
    assert recovered.last_incident == SpatialAnalyzerSdkIncident(
        sdk_generation=RETIRED,
        termination_kind=SpatialAnalyzerSdkTerminationKind.WATCHDOG_TERMINATED,
        execution_disposition=ExecutionDisposition.STARTED_OUTCOME_UNKNOWN,
        operation_id="construction_operations.delete_collection",
        diagnostic_code=code,
    )
    assert interrupted.completion_unknown is True
    assert interrupted.reconciliation_required is True


async def test_an_operator_hold_without_a_connection_is_not_offered_as_recovery() -> (
    None
):
    transport = RetiredWorkerTransport()
    client = await started_client(transport)
    try:
        startup = list(transport.transitions)
        transport.queue(
            GET_WORKING_DIRECTORY,
            failed(
                refusal(
                    "sdk-operator-action-required",
                    operation_outcomes_pb2.RECOVERY_GUIDANCE_OPERATOR_INTERVENTION_REQUIRED,
                    RETIRED,
                )
            ),
        )
        with pytest.raises(BriosaOperationError) as held:
            await client.get_working_directory()
        assert await sent_paths(transport) == [GET_WORKING_DIRECTORY]
        assert transport.transitions == startup
    finally:
        await client.aclose()

    assert held.value.status_code is RpcStatusCode.UNAVAILABLE
    assert held.value.failure == OperationFailure(
        operation_id="file_operations.get_working_directory",
        kind=OperationFailureKind.WORKER_UNAVAILABLE,
        diagnostic_code="sdk-operator-action-required",
        execution_disposition=ExecutionDisposition.NOT_STARTED,
        recovery_guidance=RecoveryGuidance.OPERATOR_INTERVENTION_REQUIRED,
        replay_guidance=ReplayGuidance.MAY_REPLAY,
        replay_safety=ReplaySafety.SAFE,
        mp_execution=None,
        worker_generation=RETIRED,
    )
    assert held.value.completion_unknown is False
    assert held.value.reconciliation_required is False
