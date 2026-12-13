"""Handwritten failures exposed by the Briosa Python client."""

from __future__ import annotations

from typing import Any

from briosa.models import (
    ExecutionDisposition,
    LifecycleRecoveryGuidance,
    OperationFailure,
    RpcStatusCode,
    SpatialAnalyzerLifecycleFailureKind,
    SpatialAnalyzerLifecycleState,
    SpatialAnalyzerSdkLifecycleFailureKind,
    SpatialAnalyzerSdkLifecycleState,
)


class BriosaError(Exception):
    """Base class for Briosa client failures."""

    def __reduce__(self) -> tuple[Any, ...]:
        # args contains the formatted message. Restore it and the typed
        # attributes without feeding that message back to the constructor.
        return Exception.__new__, (type(self), *self.args), self.__dict__


class BriosaStartupError(BriosaError):
    """Reports failure to establish an owned local server session."""

    _guidance = ""

    def __init__(self, diagnostic_code: str) -> None:
        super().__init__(f"Briosa startup failed ({diagnostic_code}).")
        self.diagnostic_code = diagnostic_code

    def __reduce__(self) -> tuple[Any, ...]:
        # Startup errors retain the exact pickle format written by 0.5.0.
        return type(self), self.args, self.__dict__

    def __setstate__(self, state: dict[str, Any] | None) -> None:
        # The old format invokes the constructor with an already formatted
        # message. Rebuild it from the original code when restoring state.
        if state is not None and "diagnostic_code" in state:
            BriosaStartupError.__init__(self, state["diagnostic_code"])
        super().__setstate__(state)

    @classmethod
    def _path_scope_excluded(cls) -> BriosaStartupError:
        error = cls("server-installation-incompatible")
        error._guidance = (
            " An executable_path pin requires portable in allowed_scopes."
            " Pin a store installation by installation_id."
        )
        return error

    def __str__(self) -> str:
        return super().__str__() + self._guidance


class BriosaLifecycleError(BriosaError):
    """Reports invalid client lifecycle use or a competing transition."""

    def __init__(self, diagnostic_code: str) -> None:
        super().__init__(
            f"Briosa lifecycle operation is unavailable ({diagnostic_code})."
        )
        self.diagnostic_code = diagnostic_code


class BriosaProtocolError(BriosaError):
    """Reports an invalid value or shape returned by the server."""

    def __init__(self, diagnostic_code: str) -> None:
        super().__init__(f"Briosa returned invalid protocol data ({diagnostic_code}).")
        self.diagnostic_code = diagnostic_code


class BriosaCompatibilityError(BriosaError):
    """Reports a mismatch with this package's pinned protocol identity."""

    def __init__(self, diagnostic_code: str) -> None:
        super().__init__(
            f"The Briosa server is incompatible with this client ({diagnostic_code})."
        )
        self.diagnostic_code = diagnostic_code


class BriosaSpatialAnalyzerError(BriosaError):
    """Reports a typed SpatialAnalyzer application lifecycle failure."""

    def __init__(
        self,
        kind: SpatialAnalyzerLifecycleFailureKind,
        diagnostic_code: str,
        recovery_guidance: LifecycleRecoveryGuidance,
        state: SpatialAnalyzerLifecycleState,
    ) -> None:
        super().__init__(
            f"SpatialAnalyzer lifecycle operation failed ({diagnostic_code})."
        )
        self.kind = kind
        self.diagnostic_code = diagnostic_code
        self.recovery_guidance = recovery_guidance
        self.state = state


class BriosaSpatialAnalyzerSdkError(BriosaError):
    """Reports a typed SpatialAnalyzer SDK lifecycle failure."""

    def __init__(
        self,
        kind: SpatialAnalyzerSdkLifecycleFailureKind,
        diagnostic_code: str,
        recovery_guidance: LifecycleRecoveryGuidance,
        state: SpatialAnalyzerSdkLifecycleState,
    ) -> None:
        super().__init__(
            f"SpatialAnalyzer SDK lifecycle operation failed ({diagnostic_code})."
        )
        self.kind = kind
        self.diagnostic_code = diagnostic_code
        self.recovery_guidance = recovery_guidance
        self.state = state


class BriosaOperationError(BriosaError):
    """Reports a valid typed Briosa operation failure."""

    def __init__(
        self,
        status_code: RpcStatusCode,
        failure: OperationFailure,
    ) -> None:
        super().__init__(
            f"Briosa operation '{failure.operation_id}' failed "
            f"({failure.diagnostic_code})."
        )
        self.status_code = status_code
        self.failure = failure

    @property
    def completion_unknown(self) -> bool:
        return (
            self.failure.execution_disposition
            is ExecutionDisposition.STARTED_OUTCOME_UNKNOWN
        )

    @property
    def reconciliation_required(self) -> bool:
        return (
            self.completion_unknown
            and self.failure.replay_guidance.value == "reconcile_before_replay"
        )


class BriosaTransportError(BriosaError):
    """Reports a transport failure without a valid typed operation detail."""

    def __init__(self, status_code: RpcStatusCode, diagnostic_code: str) -> None:
        super().__init__(f"Briosa transport failed ({diagnostic_code}).")
        self.status_code = status_code
        self.diagnostic_code = diagnostic_code
