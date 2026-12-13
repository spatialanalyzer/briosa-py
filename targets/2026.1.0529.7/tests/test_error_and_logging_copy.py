"""Copying and interprocess transfer must preserve typed failures and options."""

from __future__ import annotations

import copy
import dataclasses
import multiprocessing
import pickle
from concurrent.futures import ProcessPoolExecutor
from typing import Any

import pytest
from facade_support import RecordingTransport

from briosa import (
    BriosaCompatibilityError,
    BriosaError,
    BriosaLifecycleError,
    BriosaLoggingOptions,
    BriosaLogLevel,
    BriosaOperationError,
    BriosaProtocolError,
    BriosaSpatialAnalyzerError,
    BriosaSpatialAnalyzerSdkError,
    BriosaStartOptions,
    BriosaStartupError,
    BriosaTransportError,
    ExecutionDisposition,
    LifecycleRecoveryGuidance,
    OperationFailure,
    OperationFailureKind,
    RecoveryGuidance,
    ReplayGuidance,
    ReplaySafety,
    RpcStatusCode,
    SpatialAnalyzerLifecycleFailureKind,
    SpatialAnalyzerSdkLifecycleFailureKind,
)
from briosa.models import _startup_timeout_omitted
from briosa.transport import map_application_state, map_sdk_state


def operation_error() -> BriosaOperationError:
    return BriosaOperationError(
        RpcStatusCode.UNAVAILABLE,
        OperationFailure(
            operation_id="file_operations.get_working_directory",
            kind=OperationFailureKind.WORKER_FAILURE,
            diagnostic_code="worker-exited",
            execution_disposition=ExecutionDisposition.STARTED_OUTCOME_UNKNOWN,
            recovery_guidance=RecoveryGuidance.WORKER_REPLACEMENT,
            replay_guidance=ReplayGuidance.RECONCILE_BEFORE_REPLAY,
            replay_safety=ReplaySafety.SAFE,
            worker_generation=3,
        ),
    )


@pytest.mark.parametrize(
    "error",
    [
        BriosaStartupError("startup-timeout"),
        BriosaLifecycleError("already-started"),
        BriosaCompatibilityError("server-incompatible"),
        BriosaProtocolError("mp-completion-invalid"),
        BriosaTransportError(RpcStatusCode.UNAVAILABLE, "transport-unavailable"),
        BriosaSpatialAnalyzerError(
            SpatialAnalyzerLifecycleFailureKind.NOT_OWNED,
            "sa-not-owned",
            LifecycleRecoveryGuidance.REFRESH_STATE,
            map_application_state(RecordingTransport._application_state()),
        ),
        BriosaSpatialAnalyzerSdkError(
            SpatialAnalyzerSdkLifecycleFailureKind.SDK_ALREADY_CONNECTED,
            "sdk-already-connected",
            LifecycleRecoveryGuidance.REFRESH_STATE,
            map_sdk_state(RecordingTransport._sdk_state()),
        ),
        operation_error(),
    ],
)
def test_pickling_and_copying_preserve_typed_errors(error: BriosaError) -> None:
    for restored in (pickle.loads(pickle.dumps(error)), copy.copy(error)):
        assert restored is not error
        assert type(restored) is type(error)
        assert str(restored) == str(error)
        assert restored.args == error.args
        assert vars(restored) == vars(error)


def fail_in_child() -> None:
    raise operation_error()


def test_operation_failure_crosses_a_spawned_process_pool() -> None:
    with ProcessPoolExecutor(
        max_workers=1, mp_context=multiprocessing.get_context("spawn")
    ) as pool:
        with pytest.raises(BriosaOperationError) as caught:
            pool.submit(fail_in_child).result(timeout=30)
        assert caught.value.status_code is RpcStatusCode.UNAVAILABLE
        assert caught.value.failure == operation_error().failure
        assert caught.value.reconciliation_required
        assert pool.submit(abs, -1).result(timeout=30) == 1


@pytest.mark.parametrize("populated", [False, True])
@pytest.mark.parametrize("explicit", [False, True])
def test_logging_options_round_trip(populated: bool, explicit: bool) -> None:
    levels = {"Microsoft": BriosaLogLevel.WARNING} if populated else {}
    logging = BriosaLoggingOptions(category_levels=levels, console_enabled=False)
    timeout: dict[str, Any] = {"startup_timeout": 120.0} if explicit else {}
    options = BriosaStartOptions(logging=logging, **timeout)
    levels["Other"] = BriosaLogLevel.DEBUG
    assert "Other" not in logging.category_levels

    for original in (logging, options):
        for restored in (copy.deepcopy(original), pickle.loads(pickle.dumps(original))):
            assert restored == original
            if isinstance(restored, BriosaStartOptions):
                assert _startup_timeout_omitted(restored) is not explicit
                restored = restored.logging
            assert isinstance(restored, BriosaLoggingOptions)
            assert restored.to_arguments() == logging.to_arguments()
            with pytest.raises(TypeError):
                restored.category_levels["Other"] = BriosaLogLevel.DEBUG  # type: ignore[index]

    fields = dataclasses.asdict(logging)
    assert fields["category_levels"] == dict(logging.category_levels)
    assert dataclasses.asdict(options)["logging"] == fields
