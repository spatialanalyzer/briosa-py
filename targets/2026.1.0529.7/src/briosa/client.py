"""Idiomatic asynchronous orchestration over Briosa's private gRPC transport."""

from __future__ import annotations

import asyncio
import math
import os
import socket
import subprocess
import sys
from collections.abc import Awaitable, Callable
from contextlib import suppress
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import timedelta
from types import TracebackType
from typing import Any, Protocol, TypedDict, TypeVar, cast

import grpc

from briosa.errors import (
    BriosaError,
    BriosaLifecycleError,
    BriosaStartupError,
    BriosaTransportError,
)
from briosa.installation_discovery import read_installation, resolve_installation
from briosa.installation_models import BriosaInstallation, BriosaServerSelection
from briosa.logging_options import BriosaLoggingOptions
from briosa.models import (
    BriosaCapabilityListing,
    BriosaClientOptions,
    BriosaLifecycleBounds,
    BriosaServerSnapshot,
    BriosaStartOptions,
    MpCompletionObserver,
    RpcStatusCode,
    SpatialAnalyzerLaunchOptions,
    SpatialAnalyzerLifecycleState,
    SpatialAnalyzerSdkLifecycleState,
    SpatialAnalyzerSdkRecoveryMode,
    SpatialAnalyzerSdkState,
    _startup_timeout_omitted,
)
from briosa.operation_protocol import (
    build_request,
    map_mp_completion,
    map_response,
    operation_method,
    response_type,
)
from briosa.transport import (
    ClientTransport,
    GrpcClientTransport,
    StartupCheckpoint,
    map_application_state,
    map_capability_listing,
    map_rpc_error,
    map_sdk_state,
    map_snapshot,
    validate_installation,
)
from briosa.wave_a_operations import WaveAOperationsMixin
from briosa.wave_b_operations import (
    ConstructionOperations,
    GdtOperations,
    InstrumentOperations,
    RobotCalibrationApplianceNodeOperations,
    RobotOperations,
    WaveBOperationsMixin,
)

_Result = TypeVar("_Result")

# An omitted startup budget never ends sooner than the 0.5.0 default, and a
# published allowance gains the client's margin for its own server startup,
# discovery, and round trips.
_STARTUP_BUDGET_FLOOR_SECONDS = 120.0
_STARTUP_BUDGET_MARGIN_SECONDS = 20.0

# Schedule each close's timeout outside the startup budget after a guarded
# startup fails.
_STARTUP_CLEANUP_CLOSE_SECONDS = 10.0


def _startup_timeout_error(
    diagnostic_code: str = "startup-timeout",
) -> BriosaStartupError:
    """The startup-budget expiry this Python version raises.

    Pickles of the Python 3.10 class load through this function, so they load
    on every version: as that class on Python 3.10, and as plain
    ``BriosaStartupError`` from Python 3.11.
    """
    if sys.version_info < (3, 11):
        return _StartupBudgetTimeout(diagnostic_code)
    return BriosaStartupError(diagnostic_code)


if sys.version_info < (3, 11):

    class _StartupBudgetTimeout(BriosaStartupError, asyncio.TimeoutError):
        """Startup-budget expiry on Python 3.10.

        It is ``BriosaStartupError`` with ``startup-timeout``, as on every
        version, and also ``asyncio.TimeoutError``, which client 0.5.0 raised
        on Python 3.10.
        """

        def __reduce__(self) -> tuple[Any, ...]:
            return (_startup_timeout_error, (self.diagnostic_code,), self.__dict__)


class _StartupBudgetExpired(Exception):
    """A budget check found the startup budget spent before its timer ran."""


def _published_startup_allowance(
    bounds: BriosaLifecycleBounds | None, options: BriosaStartOptions
) -> float | None:
    """The server's allowance, in seconds, for the selected startup phases.

    ``None`` when the server published no bounds, when no server phase is
    selected, or when any allowance the selection needs is unavailable: a partial
    budget is never summed.
    """
    if bounds is None:
        return None
    start = options.start_spatial_analyzer_sdk
    launch = options.launch_spatial_analyzer
    connect = options.connect_to_spatial_analyzer
    parts: tuple[timedelta | None, ...]
    if start and launch and connect:
        parts = (bounds.startup_with_launch,)
    elif start and connect:
        parts = (bounds.startup_without_launch,)
    elif start and launch:
        parts = (bounds.start_sdk, bounds.launch_spatial_analyzer)
    elif start:
        parts = (bounds.start_sdk,)
    elif launch:
        parts = (bounds.launch_spatial_analyzer,)
    else:
        return None
    if any(part is None for part in parts):
        return None
    return sum(part.total_seconds() for part in parts if part is not None)


def _resolved_launch_options(
    options: SpatialAnalyzerLaunchOptions,
) -> SpatialAnalyzerLaunchOptions:
    """Read every launch option once, before a guarded startup's last check.

    The exact type holds plain values. A subclass's attributes are read here, so
    nothing they run can act after that check.
    """
    if type(options) is SpatialAnalyzerLaunchOptions:
        return options
    return SpatialAnalyzerLaunchOptions(
        job_file_path=options.job_file_path,
        quick_start_instrument_name=options.quick_start_instrument_name,
        start_minimized=options.start_minimized,
    )


class _Deadline(Protocol):
    @property
    def when(self) -> float: ...

    @property
    def expired(self) -> bool: ...

    def replace(self, when: float) -> bool: ...

    def cancel(self) -> None: ...


class _NativeDeadline:
    """The deadline of an ``asyncio.timeout`` (Python 3.12 and later).

    The timeout's own timer is the bootstrap deadline. An adopted deadline runs
    on a timer of this object's, registered while the bootstrap timer is still
    armed; when it runs, it expires the timeout as the timeout's own timer would.
    """

    def __init__(
        self, loop: asyncio.AbstractEventLoop, timeout: Any, when: float
    ) -> None:
        self._loop = loop
        self._timeout = timeout
        self._when = when
        self._handle: asyncio.TimerHandle | None = None

    @property
    def when(self) -> float:
        return self._when

    @property
    def expired(self) -> bool:
        return cast(bool, self._timeout.expired())

    def replace(self, when: float) -> bool:
        original = self._when
        try:
            handle = self._loop.call_at(when, self._expire)
        except Exception:
            # Whatever the loop raises for a timer it cannot arm (qasync's
            # OverflowError beyond Qt's range, or anything else), the
            # bootstrap timer is still armed and stays the deadline.
            return False
        if self._loop.time() >= original:
            # The budget ran out while the timer was registered: never revive it.
            handle.cancel()
            return False
        # Only now that the new timer is armed does the bootstrap timer go;
        # reschedule(None) registers nothing.
        self._timeout.reschedule(None)
        self._handle = handle
        self._when = when
        return True

    def _expire(self) -> None:
        self._handle = None
        # A deadline already due runs the timeout's expiry on the next turn,
        # without registering a timer.
        self._timeout.reschedule(self._loop.time())

    def cancel(self) -> None:
        if self._handle is not None:
            self._handle.cancel()
            self._handle = None


class _LoopDeadline:
    """A deadline on one event loop timer (Python 3.10 and 3.11)."""

    def __init__(
        self,
        loop: asyncio.AbstractEventLoop,
        when: float,
        on_expire: Callable[[], None],
    ) -> None:
        self._loop = loop
        self._when = when
        self._on_expire = on_expire
        self._expired = False
        self._handle = loop.call_at(when, self._expire)

    @property
    def when(self) -> float:
        return self._when

    @property
    def expired(self) -> bool:
        return self._expired

    def _expire(self) -> None:
        if not self._expired:
            self._expired = True
            self._on_expire()

    def replace(self, when: float) -> bool:
        original = self._when
        try:
            handle = self._loop.call_at(when, self._expire)
        except Exception:
            # The current timer is still armed and stays the deadline.
            return False
        if self._loop.time() >= original:
            # The budget ran out while the timer was registered: never revive it.
            handle.cancel()
            return False
        self._handle.cancel()
        self._handle = handle
        self._when = when
        return True

    def cancel(self) -> None:
        self._handle.cancel()


class _StartupBudget:
    """Apply the shared startup-budget rule to one ``start()``'s deadline.

    The budget runs on the loop's monotonic clock from one start instant. With a
    server that publishes lifecycle bounds, the startup is guarded: before it
    takes ownership of the session, before it reports success, and between
    building each request and handing it to the generated stub, it passes a
    cancellation checkpoint and then reads the clock and the startup's
    cancellation. A startup whose budget ran out or that was cancelled stops
    there, even if its timer or cancellation has not been delivered yet. With a
    server that publishes none, such as Server 0.10.0, the startup proceeds
    exactly as client 0.5.0's did.
    """

    def __init__(
        self,
        loop: asyncio.AbstractEventLoop,
        started_at: float,
        deadline: _Deadline,
        cancel_requested: Callable[[], bool],
    ) -> None:
        self._loop = loop
        self.started_at = started_at
        self._deadline = deadline
        self._cancel_requested = cancel_requested
        self.guarded = False
        # A guarded phase's own failure before the deadline, classified once
        # where it occurred: it is raised as it is, whatever the clock reads
        # when the startup's waiter resumes.
        self.kept_failure: BaseException | None = None
        self._adopted = False

    def guard(self) -> None:
        self.guarded = True

    def spent(self) -> bool:
        """Whether the deadline has passed, read from the clock."""
        return self._deadline.expired or self._loop.time() >= self._deadline.when

    def adopt(self, allowance: float | None) -> None:
        """Lengthen the omitted budget once from the server's published allowance.

        Only the first validated snapshot counts. Adoption never revives a
        startup whose budget has run out, even if its timer has not run yet, and
        keeps the current deadline when the loop cannot arm the new one.
        """
        if self._adopted:
            return
        self._adopted = True
        if allowance is None or self._cancel_requested() or self.spent():
            return
        now = self._loop.time()
        current = self._deadline.when
        deadline = self.started_at + max(
            _STARTUP_BUDGET_FLOOR_SECONDS, allowance + _STARTUP_BUDGET_MARGIN_SECONDS
        )
        if deadline <= current or not math.isfinite(deadline - now):
            return
        self._deadline.replace(deadline)

    async def check(self) -> None:
        """Stop a guarded startup that was cancelled or whose budget is spent.

        A cancellation of the task running the startup, requested by anything
        it ran, arrives at the yield. The clock and the cancellation of the
        startup task are read after it, with nothing in between, so a request
        that follows this check is handed to the stub at once.
        """
        if not self.guarded:
            return
        await asyncio.sleep(0)
        if self._cancel_requested():
            # On Python 3.10 and 3.11 the cancelled task is the one waiting on
            # this startup, which cancels this one only when it next runs.
            raise asyncio.CancelledError
        if self.spent():
            raise _StartupBudgetExpired

    def handoff(self) -> _Handoff:
        """The transport arguments of a startup request: a checkpoint if guarded."""
        return {"checkpoint": self.check} if self.guarded else {}


class _Handoff(TypedDict, total=False):
    """Transport keyword arguments of a startup request; empty when unguarded."""

    checkpoint: StartupCheckpoint


@dataclass(slots=True)
class _ContextEntry:
    """Only the entry that starts a session owns its failed-start cleanup."""

    finished: asyncio.Event = field(default_factory=asyncio.Event)
    startup: asyncio.Task[None] | None = None
    failure: BaseException | None = None


# A start override may delegate to another task. Tasks created by shield or
# gather inherit this context, while an independent explicit start does not.
_entering: ContextVar[_ContextEntry | None] = ContextVar("briosa_entry", default=None)


@dataclass(slots=True)
class _StartupHold:
    """What a startup holds, and whether its session has taken ownership yet."""

    entry: _ContextEntry | None = None
    server: OwnedServer | None = None
    transport: ClientTransport | None = None
    session: _Session | None = None


def _add_note(primary: BaseException, note: str) -> None:
    if sys.version_info >= (3, 11):
        primary.add_note(note)
    else:
        setattr(primary, "__notes__", [*getattr(primary, "__notes__", ()), note])  # noqa: B010


def _abandon_close(closing: asyncio.Future[Any]) -> None:
    # Keep pending closes alive with their own loop. When the loop is released,
    # a close that ignored cancellation can be collected along with it.
    loop = closing.get_loop()
    pending: set[asyncio.Future[Any]] | None = getattr(
        loop, "_briosa_abandoned_closes", None
    )
    if pending is None:
        pending = set()
        setattr(loop, "_briosa_abandoned_closes", pending)  # noqa: B010
    pending.add(closing)

    def forget(done: asyncio.Future[Any]) -> None:
        pending.discard(done)
        if not done.cancelled():
            done.exception()

    closing.add_done_callback(forget)
    closing.cancel()


async def _close_within(
    close: Callable[[], Awaitable[None]],
    resource: str,
    primary: BaseException,
    *,
    retry_unentered: bool = True,
) -> bool:
    """Schedule a timeout for closing one resource.

    A close that has not finished by then is cancelled and abandoned, without
    waiting for it. A close that fails or is abandoned becomes a note on
    ``primary``.
    """
    entered = False

    async def enter() -> None:
        nonlocal entered
        entered = True
        await close()

    attempt = enter()
    try:
        closing = asyncio.create_task(attempt)
    except Exception as failure:
        attempt.close()
        failed: BaseException | None = failure
    else:
        abandoned = False
        timer_failure: Exception | None = None
        interrupted: asyncio.CancelledError | None = None
        try:
            try:
                await asyncio.wait({closing}, timeout=_STARTUP_CLEANUP_CLOSE_SECONDS)
            except Exception as failure:
                timer_failure = failure
                # Let the close enter even if the loop refused the timer.
                # Abandon it if it still needs the loop after that turn.
                await asyncio.sleep(0)
        except asyncio.CancelledError as cancellation:
            interrupted = cancellation
        finally:
            if not closing.done():
                abandoned = True
                _abandon_close(closing)
        if timer_failure is not None:
            note = (
                f"The client could not schedule a timeout for closing the {resource} "
                f"after this startup failure ({type(timer_failure).__name__})."
            )
            if abandoned:
                note += " The close was abandoned."
            _add_note(primary, note)
        if not entered:
            if retry_unentered and (abandoned or closing.cancelled()):
                entered = await _close_within(
                    close, resource, primary, retry_unentered=False
                )
            else:
                _add_note(primary, f"The {resource} close never entered.")
            if interrupted is not None and timer_failure is None:
                raise interrupted
            return entered
        if abandoned and interrupted is not None:
            _add_note(primary, f"Closing the {resource} was interrupted and abandoned.")
        elif abandoned and timer_failure is None:
            _add_note(
                primary,
                f"Closing the {resource} after this startup failure did not "
                f"finish within {_STARTUP_CLEANUP_CLOSE_SECONDS:g} seconds and "
                "was abandoned.",
            )
        if abandoned:
            if interrupted is not None and timer_failure is None:
                raise interrupted
            return entered
        failed = (
            asyncio.CancelledError() if closing.cancelled() else closing.exception()
        )
        if interrupted is not None and timer_failure is None:
            if failed is not None:
                _add_note(
                    primary, f"Closing the {resource} failed ({type(failed).__name__})."
                )
            raise interrupted
    if failed is not None:
        _add_note(
            primary,
            f"Closing the {resource} after this startup failure also failed "
            f"({type(failed).__name__}).",
        )
    return entered


async def _close_startup_resources(held: _StartupHold, primary: BaseException) -> None:
    """Close resources released by a failed startup or context entry.

    This runs once the startup's timer has ended, so the budget it cleans up
    after cannot cancel it, and its notes go on the exception the caller
    receives. Each close is bounded by ``_STARTUP_CLEANUP_CLOSE_SECONDS``. The
    server is closed even when closing the transport fails, and a cleanup
    failure becomes a note instead of replacing ``primary``.
    """
    try:
        if held.transport is not None and await _close_within(
            held.transport.close, "transport", primary
        ):
            held.transport = None
    finally:
        if held.server is not None and await _close_within(
            held.server.close, "owned server", primary
        ):
            held.server = None


async def _run_spent_start(startup_timeout: Any) -> None:
    """Time out a startup whose budget is nonpositive, before it begins.

    A pending future keeps ``asyncio.wait_for`` on its native timeout path
    even under an eager task factory. Nothing is launched, and each Python
    version keeps its own exception chain: ``startup-timeout`` from the
    ``TimeoutError``, and on Python 3.10, where 0.5.0 let ``wait_for``'s
    ``asyncio.TimeoutError`` through, the startup timeout of that version.
    """
    pending: asyncio.Future[None] = asyncio.get_running_loop().create_future()

    async def wait_pending() -> None:
        await pending

    try:
        await asyncio.wait_for(
            wait_pending() if sys.version_info < (3, 11) else pending,
            timeout=startup_timeout,
        )
    except asyncio.TimeoutError as error:
        if sys.version_info < (3, 11):
            timeout = _startup_timeout_error()
            timeout.__cause__ = error.__cause__
            timeout.__context__ = error.__context__
        else:
            raise BriosaStartupError("startup-timeout") from error
    else:
        return
    finally:
        pending.cancel()
    raise timeout


async def _cancel_and_wait(
    task: asyncio.Task[Any], loop: asyncio.AbstractEventLoop
) -> None:
    waiter = loop.create_future()

    def release(_: object) -> None:
        if not waiter.done():
            waiter.set_result(None)

    task.add_done_callback(release)
    try:
        task.cancel()
        await waiter
    finally:
        task.remove_done_callback(release)


class OwnedServer(Protocol):
    @property
    def target(self) -> str: ...

    @property
    def has_exited(self) -> bool: ...

    async def close(self) -> None: ...


class ServerLauncher(Protocol):
    async def launch(
        self,
        logging: BriosaLoggingOptions | None = None,
        selection: BriosaServerSelection | None = None,
    ) -> OwnedServer: ...


@dataclass(slots=True)
class _SubprocessServer:
    process: asyncio.subprocess.Process
    target: str
    installation: BriosaInstallation

    @property
    def has_exited(self) -> bool:
        return self.process.returncode is not None

    @property
    def exit_code(self) -> int | None:
        return self.process.returncode

    async def close(self) -> None:
        if self.process.returncode is None:
            self.process.kill()
            await self.process.wait()


class _LocalServerLauncher:
    async def launch(
        self,
        logging: BriosaLoggingOptions | None = None,
        selection: BriosaServerSelection | None = None,
    ) -> OwnedServer:
        options = selection or BriosaServerSelection()
        installation = await asyncio.to_thread(resolve_installation, options)
        verified = await asyncio.to_thread(
            read_installation, installation.executable_path, installation.scope
        )
        if verified != installation:
            raise BriosaStartupError("server-installation-changed")
        executable = installation.executable_path
        sa_arguments = (
            [
                f"--Briosa:SpatialAnalyzer:ExecutablePath={options.spatial_analyzer_executable_path}"
            ]
            if options.spatial_analyzer_executable_path is not None
            else []
        )
        port = _reserve_loopback_port()
        creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        try:
            process = await asyncio.create_subprocess_exec(
                str(executable),
                f"--Briosa:Endpoint:Port={port}",
                *sa_arguments,
                *(logging.to_arguments() if logging is not None else []),
                cwd=str(executable.parent),
                creationflags=creation_flags,
            )
        except OSError as error:
            raise BriosaStartupError("server-process-start-failed") from error
        return _SubprocessServer(process, f"127.0.0.1:{port}", installation)


@dataclass(slots=True)
class _Session:
    server: OwnedServer
    transport: ClientTransport
    snapshot: BriosaServerSnapshot
    application_state: SpatialAnalyzerLifecycleState | None = None
    sdk_state: SpatialAnalyzerSdkLifecycleState | None = None
    startup_completed: bool = False
    command_admission_open: bool = False
    # Set when a guarded startup fails after taking ownership; only a new
    # session, after stop() and start(), admits MP commands again.
    startup_failed: bool = False
    active_commands: int = 0
    commands_drained: asyncio.Event = field(default_factory=asyncio.Event)

    def __post_init__(self) -> None:
        self.commands_drained.set()

    def update_sdk_state(self, state: SpatialAnalyzerSdkLifecycleState) -> None:
        self.sdk_state = state
        self._refresh_command_admission()

    def update_snapshot(self, snapshot: BriosaServerSnapshot) -> None:
        self.snapshot = snapshot
        self._refresh_command_admission()

    def publish_startup(self) -> None:
        self.startup_completed = True
        self._refresh_command_admission()

    def _refresh_command_admission(self) -> None:
        self.command_admission_open = bool(
            not self.startup_failed
            and self.snapshot.ready_for_mp
            and self.sdk_state is not None
            and self.sdk_state.ready_for_mp
        )


class BriosaClient(WaveBOperationsMixin, WaveAOperationsMixin):
    """One reusable, event-loop-bound owner of a local Briosa server session."""

    def __init__(
        self,
        options: BriosaClientOptions | None = None,
        *,
        _server_launcher: ServerLauncher | None = None,
        _transport_factory: Callable[[str], ClientTransport] | None = None,
    ) -> None:
        self._options = options or BriosaClientOptions()
        self._server_launcher = _server_launcher or _LocalServerLauncher()
        self._transport_factory = _transport_factory or GrpcClientTransport
        self._loop: asyncio.AbstractEventLoop | None = None
        self._lock: asyncio.Lock | None = None
        self._session: _Session | None = None
        self.construction_operations = ConstructionOperations(self)
        self.gdt_operations = GdtOperations(self)
        self.instrument_operations = InstrumentOperations(self)
        self.robot_calibration_appliance_node_operations = (
            RobotCalibrationApplianceNodeOperations(self)
        )
        self.robot_operations = RobotOperations(self)
        self._start_task: asyncio.Task[None] | None = None
        self._stop_task: asyncio.Task[None] | None = None
        self._entry: _ContextEntry | None = None
        self._finally_closed = False

    async def __aenter__(self) -> BriosaClient:
        self._bind_loop()
        entry = self._entry
        if entry is not None:
            # The shared start can fail before its owner's cleanup completes.
            await entry.finished.wait()
            if isinstance(entry.failure, asyncio.CancelledError):
                # Cancellation belongs to the other waiter. Its own startup
                # was closed, but an explicit start may still be in progress.
                self._ensure_open()
                if self._start_task is not None:
                    await asyncio.shield(self._start_task)
                    self._ensure_open()
                if not self._require_session().startup_completed:
                    raise BriosaLifecycleError("startup-partially-completed")
            elif entry.failure is not None:
                raise entry.failure
            return self
        entry = self._entry = _ContextEntry()
        token = _entering.set(entry)
        try:
            # Subclasses may select control-plane-only startup.
            await self.start()
        except BaseException as error:
            # Python does not call __aexit__ when entry fails. A caller that
            # joined an explicit start must leave its diagnostics accessible.
            if entry.failure is None or not isinstance(error, asyncio.CancelledError):
                entry.failure = error
            failure = entry.failure
            if entry.startup is not None:
                try:
                    cleanup = asyncio.create_task(self.aclose())
                    while not cleanup.done():
                        try:
                            await asyncio.wait({cleanup})
                        except asyncio.CancelledError:
                            # The waiter was cancelled. Still join the bounded
                            # cleanup before propagating the original failure.
                            continue
                    cleanup.result()
                except BaseException as cause:
                    _add_note(
                        failure,
                        f"Context entry cleanup failed ({type(cause).__name__}).",
                    )
            if failure is error:
                raise
            raise failure from failure.__cause__
        finally:
            _entering.reset(token)
            self._entry = None
            entry.finished.set()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self.aclose()

    async def start(self, options: BriosaStartOptions | None = None) -> None:
        """Start one owned local server and the selected lifecycle phases."""
        selected = options or BriosaStartOptions()
        lock = self._bind_loop()
        async with lock:
            self._ensure_open()
            if self._session is not None and self._session.startup_completed:
                return
            if self._start_task is not None:
                task = self._start_task
            elif self._session is not None:
                raise BriosaLifecycleError("startup-partially-completed")
            elif self._stop_task is not None:
                raise BriosaLifecycleError("client-stop-in-progress")
            else:
                entry = _entering.get()
                if entry is not self._entry:
                    entry = None
                task = asyncio.create_task(self._run_start(selected, entry))
                self._start_task = task
                if entry is not None:
                    entry.startup = task
                task.add_done_callback(self._observe_start)
        await asyncio.shield(task)

    async def get_server_snapshot(
        self, *, timeout: float | None = None
    ) -> BriosaServerSnapshot:
        async def operation(session: _Session) -> BriosaServerSnapshot:
            try:
                raw = await session.transport.get_server_snapshot(
                    _validate_timeout(timeout)
                )
            except grpc.RpcError as error:
                raise map_rpc_error(error, session.application_state) from error
            snapshot = map_snapshot(*raw)
            session.update_snapshot(snapshot)
            return snapshot

        return await self._run_lifecycle(operation)

    async def list_capabilities(
        self, *, include_denied: bool = False, timeout: float | None = None
    ) -> BriosaCapabilityListing:
        """List the server's capabilities for diagnosis.

        With ``include_denied``, the listing also reports every registered
        operation the active policy denies, each with its denial reason in
        ``admission`` and, with Server 0.10.1 and later, its denial detail in
        ``policy_denial``. The listing never changes the generation's admitted set.
        """

        async def operation(session: _Session) -> BriosaCapabilityListing:
            try:
                raw = await session.transport.list_capabilities(
                    include_denied=include_denied, timeout=_validate_timeout(timeout)
                )
            except grpc.RpcError as error:
                raise map_rpc_error(error, session.application_state) from error
            return map_capability_listing(raw)

        return await self._run_lifecycle(operation)

    async def get_spatial_analyzer_state(
        self, *, timeout: float | None = None
    ) -> SpatialAnalyzerLifecycleState:
        async def operation(session: _Session) -> SpatialAnalyzerLifecycleState:
            return await self._refresh_application_state(session, timeout)

        return await self._run_lifecycle(operation)

    async def launch_spatial_analyzer(
        self,
        options: SpatialAnalyzerLaunchOptions | None = None,
        *,
        timeout: float | None = None,
    ) -> SpatialAnalyzerLifecycleState:
        selected = options or SpatialAnalyzerLaunchOptions()

        async def operation(session: _Session) -> SpatialAnalyzerLifecycleState:
            try:
                state = map_application_state(
                    await session.transport.launch_application(
                        selected, _validate_timeout(timeout)
                    )
                )
            except grpc.RpcError as error:
                raise map_rpc_error(error, session.application_state) from error
            session.application_state = state
            return state

        return await self._run_lifecycle(operation)

    async def close_owned_spatial_analyzer(
        self, *, timeout: float | None = None
    ) -> SpatialAnalyzerLifecycleState:
        async def operation(session: _Session) -> SpatialAnalyzerLifecycleState:
            current = await self._ensure_application_state(session, timeout)
            generation = _require_generation(
                current.application_generation, "application-generation-unavailable"
            )
            try:
                state = map_application_state(
                    await session.transport.close_application(
                        generation, _validate_timeout(timeout)
                    )
                )
            except grpc.RpcError as error:
                raise map_rpc_error(error, current) from error
            session.application_state = state
            return state

        return await self._run_lifecycle(operation)

    async def get_spatial_analyzer_sdk_state(
        self, *, timeout: float | None = None
    ) -> SpatialAnalyzerSdkLifecycleState:
        async def operation(session: _Session) -> SpatialAnalyzerSdkLifecycleState:
            return await self._refresh_sdk_state(session, timeout)

        return await self._run_lifecycle(operation)

    async def start_spatial_analyzer_sdk(
        self, *, timeout: float | None = None
    ) -> SpatialAnalyzerSdkLifecycleState:
        async def operation(session: _Session) -> SpatialAnalyzerSdkLifecycleState:
            try:
                state = map_sdk_state(
                    await session.transport.start_sdk(_validate_timeout(timeout))
                )
            except grpc.RpcError as error:
                raise map_rpc_error(error, session.application_state) from error
            session.update_sdk_state(state)
            return state

        return await self._run_lifecycle(operation)

    async def connect_to_spatial_analyzer(
        self, *, timeout: float | None = None
    ) -> SpatialAnalyzerSdkLifecycleState:
        return await self._connect_sdk(reconnect=False, timeout=timeout)

    async def reconnect_to_spatial_analyzer(
        self, *, timeout: float | None = None
    ) -> SpatialAnalyzerSdkLifecycleState:
        return await self._connect_sdk(reconnect=True, timeout=timeout)

    async def stop_spatial_analyzer_sdk(
        self, *, timeout: float | None = None
    ) -> SpatialAnalyzerSdkLifecycleState:
        return await self._sdk_generation_transition(
            lambda transport, generation, remaining: transport.stop_sdk(
                generation, remaining
            ),
            timeout,
        )

    async def recover_spatial_analyzer_sdk(
        self,
        mode: SpatialAnalyzerSdkRecoveryMode,
        *,
        timeout: float | None = None,
    ) -> SpatialAnalyzerSdkLifecycleState:
        if mode is not SpatialAnalyzerSdkRecoveryMode.REPLACE_WITHOUT_REPLAY:
            raise ValueError("mode must be REPLACE_WITHOUT_REPLAY")
        return await self._sdk_generation_transition(
            lambda transport, generation, remaining: transport.recover_sdk(
                generation, remaining
            ),
            timeout,
        )

    async def get_working_directory(
        self, *, on_mp_completion: MpCompletionObserver | None = None
    ) -> str:
        """Return SpatialAnalyzer's working directory."""
        return cast(
            str,
            await self._invoke_mp_operation(
                "briosa.FileOperations",
                "GetWorkingDirectory",
                "file_operations.get_working_directory",
                {},
                None,
                on_mp_completion=on_mp_completion,
            ),
        )

    async def get_active_collection_name(
        self, *, on_mp_completion: MpCompletionObserver | None = None
    ) -> str:
        """Return the name of the active SpatialAnalyzer collection."""
        return cast(
            str,
            await self._invoke_mp_operation(
                "briosa.ConstructionOperations",
                "GetActiveCollectionName",
                "construction_operations.get_active_collection_name",
                {},
                None,
                on_mp_completion=on_mp_completion,
            ),
        )

    async def _invoke_mp_operation(
        self,
        service: str,
        rpc: str,
        operation_id: str,
        values: dict[str, Any],
        result_type: type[Any] | None,
        *,
        on_mp_completion: MpCompletionObserver | None = None,
    ) -> Any:
        method = operation_method(service, rpc)
        request = build_request(method, values)
        path = f"/{service}/{rpc}"
        lock = self._bind_loop()
        async with lock:
            self._ensure_open()
            if self._start_task is not None:
                raise BriosaLifecycleError("client-start-in-progress")
            session = self._require_session()
            if not session.command_admission_open:
                raise BriosaLifecycleError("mp-command-admission-closed")
            session.active_commands += 1
            session.commands_drained.clear()
        try:
            try:
                response = await session.transport.invoke_operation(
                    path,
                    request,
                    response_type(method),
                    self._options.command_timeout,
                )
            except grpc.RpcError as error:
                raise map_rpc_error(error, session.application_state) from error
            # C1: every success is checked, observed or not, and the observer
            # hears of it before the outputs are mapped.
            completion = map_mp_completion(response)
            if on_mp_completion is not None:
                on_mp_completion(completion)
            return map_response(method, response, result_type)
        finally:
            await asyncio.shield(self._exit_command(session))

    async def stop(self) -> None:
        lock = self._bind_loop()
        async with lock:
            self._ensure_open()
            task = self._get_or_create_stop_task()
        await asyncio.shield(task)

    async def aclose(self) -> None:
        lock = self._bind_loop()
        async with lock:
            if self._finally_closed and self._stop_task is None:
                return
            self._finally_closed = True
            task = self._get_or_create_stop_task()
        await asyncio.shield(task)

    async def _run_start(
        self, options: BriosaStartOptions, entry: _ContextEntry | None
    ) -> None:
        # The budget is read once, as client 0.5.0's asyncio.wait_for read it.
        startup_timeout = options.startup_timeout
        if startup_timeout is not None and startup_timeout <= 0:
            await _run_spent_start(startup_timeout)
            return
        # One start instant on the loop's monotonic clock, before host launch or
        # discovery. Each Python version times the startup the way its
        # asyncio.wait_for timed it for client 0.5.0: asyncio.timeout from
        # Python 3.12, and a waiter on Python 3.10 and 3.11.
        loop = asyncio.get_running_loop()
        started_at = loop.time()
        budget: _StartupBudget | None = None
        held = _StartupHold(entry=entry)
        try:
            try:
                if sys.version_info >= (3, 12):
                    task = asyncio.current_task()
                    assert task is not None
                    when = started_at + startup_timeout
                    async with asyncio.timeout_at(when) as timeout:
                        deadline = _NativeDeadline(loop, timeout, when)
                        budget = _StartupBudget(
                            loop, started_at, deadline, lambda: task.cancelling() > 0
                        )
                        try:
                            await self._start_inner(options, budget, held)
                        finally:
                            deadline.cancel()
                else:
                    waiter: asyncio.Future[None] = loop.create_future()

                    def release(_: object = None) -> None:
                        if not waiter.done():
                            waiter.set_result(None)

                    waiting = _LoopDeadline(loop, started_at + startup_timeout, release)
                    budget = _StartupBudget(loop, started_at, waiting, waiter.cancelled)
                    await self._run_start_with_waiter(
                        options, budget, held, waiter, release, waiting
                    )
            except TimeoutError as error:
                if budget is not None and error is budget.kept_failure:
                    # A guarded phase's own TimeoutError before the deadline
                    # keeps its own error.
                    raise
                raise BriosaStartupError("startup-timeout") from error
        except BaseException as failure:
            if entry is not None or (budget is not None and budget.guarded):
                # Even a failure before discovery can leave the entering caller
                # with no client to close. Clean up outside the startup budget.
                # Establish the cause before bounded cleanup can yield to a
                # cancellation of the entry waiter.
                if entry is not None:
                    if entry.failure is None:
                        entry.failure = failure
                    failure = entry.failure
                await _close_startup_resources(held, failure)
            raise

    async def _run_start_with_waiter(
        self,
        options: BriosaStartOptions,
        budget: _StartupBudget,
        held: _StartupHold,
        waiter: asyncio.Future[None],
        release: Callable[[object], None],
        deadline: _LoopDeadline,
    ) -> None:
        """Time the startup the way ``asyncio.wait_for`` does on Python 3.10-3.11.

        The startup runs in its own task while this one waits on a future that
        the deadline or the startup's completion resolves. Cancelling this task
        therefore stays a cancellation, distinct from the budget's expiry. It
        cancels that future at once, which is how a guarded startup sees the
        cancellation before this task has run to pass it on.
        """
        loop = asyncio.get_running_loop()
        startup = loop.create_task(self._start_inner(options, budget, held))
        startup.add_done_callback(release)
        try:
            try:
                await waiter
            except asyncio.CancelledError:
                if startup.done():
                    return startup.result()
                startup.remove_done_callback(release)
                await _cancel_and_wait(startup, loop)
                raise
            if startup.done():
                return startup.result()
            startup.remove_done_callback(release)
            await _cancel_and_wait(startup, loop)
            try:
                return startup.result()
            except asyncio.CancelledError as cancelled:
                if sys.version_info < (3, 11):
                    raise _startup_timeout_error() from cancelled
                raise TimeoutError from cancelled
        finally:
            deadline.cancel()

    async def _start_inner(
        self, options: BriosaStartOptions, budget: _StartupBudget, held: _StartupHold
    ) -> None:
        # Context entry and guarded startups leave untransferred resources in
        # ``held``, for _run_start to close once the startup's timer has ended.
        try:
            await self._start_held(options, budget, held)
        finally:
            if held.session is None and held.entry is None and not budget.guarded:
                # Preserve the original explicit-start timing for older servers.
                if held.transport is not None:
                    await held.transport.close()
                if held.server is not None:
                    await held.server.close()

    async def _start_held(
        self, options: BriosaStartOptions, budget: _StartupBudget, held: _StartupHold
    ) -> None:
        try:
            try:
                held.server = await self._server_launcher.launch(
                    options.logging, options.server_selection
                )
                held.transport = self._transport_factory(held.server.target)
                snapshot = await self._wait_for_server(held.server, held.transport)
                # A server that publishes lifecycle bounds (Server 0.10.1 and
                # later) guards the rest of the startup. The first validated
                # snapshot is the only adoption point, and an explicit
                # startup_timeout always wins.
                if snapshot.lifecycle_bounds is not None:
                    budget.guard()
                if _startup_timeout_omitted(options):
                    budget.adopt(
                        _published_startup_allowance(snapshot.lifecycle_bounds, options)
                    )
                await budget.check()
                session = _Session(held.server, held.transport, snapshot)
                lock = self._required_lock()
                async with lock:
                    self._ensure_open()
                    # The last check before the client takes ownership: until
                    # then, a failure closes the transport and the server.
                    await budget.check()
                    self._session = session
                    held.session = session
                held.server = None
                held.transport = None
                await self._start_phases(options, session, budget)
                await budget.check()
                session.publish_startup()
            except grpc.RpcError as error:
                raise map_rpc_error(
                    error,
                    held.session.application_state
                    if held.session is not None
                    else None,
                ) from error
        except _StartupBudgetExpired:
            self._close_admission(held.session, budget)
            raise _startup_timeout_error() from None
        except Exception as failure:
            self._close_admission(held.session, budget)
            if budget.guarded:
                # Classified once, here: a phase that fails once the budget has
                # run out, even before its timer runs, ends the startup as a
                # timeout; one that fails before keeps its own failure.
                if budget.spent():
                    raise _startup_timeout_error() from failure
                budget.kept_failure = failure
            raise
        except BaseException:
            self._close_admission(held.session, budget)
            raise

    async def _start_phases(
        self, options: BriosaStartOptions, session: _Session, budget: _StartupBudget
    ) -> None:
        """Run the selected startup phases.

        A guarded startup reads every option a request needs, then the transport
        builds the request, then the budget's checkpoint runs, and only then is
        the request handed to the stub: StartSpatialAnalyzerSdk,
        LaunchSpatialAnalyzer, GetSpatialAnalyzerSdkState (when no SDK state is
        known before Connect), ConnectToSpatialAnalyzer, and the post-Connect
        GetServerInfo and ListCapabilities. Unguarded, the phases run as client
        0.5.0's did.
        """
        handoff = budget.handoff()
        if options.start_spatial_analyzer_sdk:
            session.update_sdk_state(
                map_sdk_state(await session.transport.start_sdk(**handoff))
            )
        if options.launch_spatial_analyzer:
            launch_options = options.launch_options
            if budget.guarded:
                launch_options = _resolved_launch_options(launch_options)
            session.application_state = map_application_state(
                await session.transport.launch_application(launch_options, **handoff)
            )
        if options.connect_to_spatial_analyzer:
            sdk = await self._ensure_sdk_state(session, None, handoff)
            generation = _require_generation(
                sdk.sdk_generation, "sdk-generation-unavailable"
            )
            connected_state = map_sdk_state(
                await session.transport.connect_sdk(
                    generation, reconnect=False, **handoff
                )
            )
            session.update_sdk_state(connected_state)
            if budget.guarded:
                server = await session.transport.get_server_info(**handoff)
                refreshed = map_snapshot(
                    server, await session.transport.list_capabilities(**handoff)
                )
            else:
                refreshed = map_snapshot(
                    *(await session.transport.get_server_snapshot())
                )
            session.update_snapshot(refreshed)
            if not session.snapshot.ready_for_mp or not connected_state.ready_for_mp:
                raise BriosaLifecycleError("startup-readiness-not-established")

    @staticmethod
    def _close_admission(session: _Session | None, budget: _StartupBudget) -> None:
        # A guarded startup that fails after taking ownership leaves its session
        # admitting no MP command, whatever later state refreshes report.
        if session is not None and budget.guarded:
            session.startup_failed = True
            session.command_admission_open = False

    async def _wait_for_server(
        self, server: OwnedServer, transport: ClientTransport
    ) -> BriosaServerSnapshot:
        if not isinstance(server, _SubprocessServer):
            return await self._probe_server(server, transport)

        # An unrelated listener on the chosen port may stall discovery, or
        # even answer it. Only the owned process can establish this session.
        self._check_server_process(server)
        exited = asyncio.create_task(server.process.wait())
        discovery = asyncio.create_task(self._probe_server(server, transport))
        try:
            await asyncio.wait({discovery, exited}, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in (discovery, exited):
                if not task.done():
                    task.cancel()
            await asyncio.gather(discovery, exited, return_exceptions=True)
        self._check_server_process(server)
        return discovery.result()

    @staticmethod
    def _check_server_process(server: OwnedServer) -> None:
        if not server.has_exited:
            return
        code = getattr(server, "exit_code", None)
        if code == 2:
            raise BriosaStartupError("server-configuration-invalid")
        if code == 3:
            raise BriosaStartupError("server-endpoint-bind-failed")
        raise BriosaStartupError("server-process-exited")

    async def _probe_server(
        self, server: OwnedServer, transport: ClientTransport
    ) -> BriosaServerSnapshot:
        while True:
            self._check_server_process(server)
            try:
                snapshot = await transport.get_server_snapshot()
                validate_installation(
                    snapshot[0], getattr(server, "installation", None)
                )
                return map_snapshot(*snapshot)
            except grpc.RpcError as error:
                if error.code() is not grpc.StatusCode.UNAVAILABLE:
                    raise map_rpc_error(error) from error
                await asyncio.sleep(0.05)

    async def _connect_sdk(
        self, *, reconnect: bool, timeout: float | None
    ) -> SpatialAnalyzerSdkLifecycleState:
        async def operation(session: _Session) -> SpatialAnalyzerSdkLifecycleState:
            current = await self._ensure_sdk_state(session, timeout)
            generation = _require_generation(
                current.sdk_generation, "sdk-generation-unavailable"
            )
            try:
                state = map_sdk_state(
                    await session.transport.connect_sdk(
                        generation,
                        reconnect=reconnect,
                        timeout=_validate_timeout(timeout),
                    )
                )
            except grpc.RpcError as error:
                raise map_rpc_error(error, session.application_state) from error
            session.update_sdk_state(state)
            return state

        return await self._run_lifecycle(operation)

    async def _sdk_generation_transition(
        self,
        transition: Callable[
            [ClientTransport, int, float | None],
            Awaitable[Any],
        ],
        timeout: float | None,
    ) -> SpatialAnalyzerSdkLifecycleState:
        async def operation(session: _Session) -> SpatialAnalyzerSdkLifecycleState:
            remaining = _validate_timeout(timeout)
            loop = asyncio.get_running_loop()
            started = loop.time()
            current = await self._ensure_sdk_state(session, remaining)
            if remaining is not None:
                remaining -= loop.time() - started
                if remaining <= 0:
                    raise BriosaTransportError(
                        RpcStatusCode.DEADLINE_EXCEEDED, "transport-deadline-exceeded"
                    )
            generation = _require_generation(
                current.sdk_generation, "sdk-generation-unavailable"
            )
            try:
                state = map_sdk_state(
                    await transition(session.transport, generation, remaining)
                )
            except grpc.RpcError as error:
                raise map_rpc_error(error, session.application_state) from error
            session.update_sdk_state(state)
            return state

        return await self._run_lifecycle(operation)

    async def _run_lifecycle(
        self,
        operation: Callable[[_Session], Awaitable[_Result]],
    ) -> _Result:
        lock = self._bind_loop()
        async with lock:
            self._ensure_open()
            if self._start_task is not None:
                raise BriosaLifecycleError("client-start-in-progress")
            if self._stop_task is not None:
                raise BriosaLifecycleError("client-stop-in-progress")
            return await operation(self._require_session())

    async def _refresh_application_state(
        self, session: _Session, timeout: float | None
    ) -> SpatialAnalyzerLifecycleState:
        try:
            state = map_application_state(
                await session.transport.get_application_state(
                    _validate_timeout(timeout)
                )
            )
        except grpc.RpcError as error:
            raise map_rpc_error(error, session.application_state) from error
        session.application_state = state
        return state

    async def _ensure_application_state(
        self, session: _Session, timeout: float | None
    ) -> SpatialAnalyzerLifecycleState:
        return session.application_state or await self._refresh_application_state(
            session, timeout
        )

    async def _refresh_sdk_state(
        self,
        session: _Session,
        timeout: float | None,
        handoff: _Handoff | None = None,
    ) -> SpatialAnalyzerSdkLifecycleState:
        extra: _Handoff = handoff if handoff is not None else {}
        try:
            state = map_sdk_state(
                await session.transport.get_sdk_state(
                    _validate_timeout(timeout), **extra
                )
            )
        except grpc.RpcError as error:
            raise map_rpc_error(error, session.application_state) from error
        session.update_sdk_state(state)
        return state

    async def _ensure_sdk_state(
        self,
        session: _Session,
        timeout: float | None,
        handoff: _Handoff | None = None,
    ) -> SpatialAnalyzerSdkLifecycleState:
        return session.sdk_state or await self._refresh_sdk_state(
            session, timeout, handoff
        )

    async def _exit_command(self, session: _Session) -> None:
        lock = self._required_lock()
        async with lock:
            session.active_commands -= 1
            if session.active_commands == 0:
                session.commands_drained.set()

    def _get_or_create_stop_task(self) -> asyncio.Task[None]:
        if self._stop_task is None:
            self._stop_task = asyncio.create_task(
                self._stop_inner(self._start_task, self._entry)
            )
            self._stop_task.add_done_callback(self._observe_stop)
        return self._stop_task

    async def _stop_inner(
        self,
        pending_start: asyncio.Task[None] | None,
        entry: _ContextEntry | None,
    ) -> None:
        startup_failure: BaseException | None = None
        if entry is not None and entry.startup is not None:
            # A stop that overlapped entry must see the same failure, even if
            # its waiter runs before __aenter__ resumes after a failed start.
            await asyncio.wait({entry.startup})
            startup_failure = entry.failure
            if startup_failure is None and not entry.startup.cancelled():
                startup_failure = entry.startup.exception()
        elif pending_start is not None:
            with suppress(BriosaError, TimeoutError):
                await asyncio.shield(pending_start)
        lock = self._required_lock()
        async with lock:
            session = self._session
            self._session = None
            if session is not None:
                session.command_admission_open = False
                if session.active_commands == 0:
                    session.commands_drained.set()
        if session is None:
            return
        await session.commands_drained.wait()
        if startup_failure is not None:
            # Use the same bounded closes and value-free notes as a failure
            # before handoff. A stalled SDK must not retain the server.
            held = _StartupHold(server=session.server, transport=session.transport)
            try:
                await _close_within(
                    lambda: self._stop_sdk_if_running(session), "SDK", startup_failure
                )
            finally:
                await _close_startup_resources(held, startup_failure)
            return
        with suppress(BriosaError, grpc.RpcError):
            await self._stop_sdk_if_running(session)
        await session.transport.close()
        await session.server.close()

    async def _stop_sdk_if_running(self, session: _Session) -> None:
        state = await self._ensure_sdk_state(session, None)
        if (
            state.sdk_generation is not None
            and state.sdk_state is not SpatialAnalyzerSdkState.STOPPED
        ):
            await session.transport.stop_sdk(state.sdk_generation)

    def _observe_start(self, task: asyncio.Task[None]) -> None:
        if not task.cancelled():
            task.exception()
        if self._start_task is task:
            self._start_task = None

    def _observe_stop(self, task: asyncio.Task[None]) -> None:
        if not task.cancelled():
            task.exception()
        if self._stop_task is task:
            self._stop_task = None

    def _bind_loop(self) -> asyncio.Lock:
        loop = asyncio.get_running_loop()
        if self._loop is None:
            self._loop = loop
            self._lock = asyncio.Lock()
        elif self._loop is not loop:
            raise BriosaLifecycleError("different-event-loop")
        return self._required_lock()

    def _required_lock(self) -> asyncio.Lock:
        if self._lock is None:
            raise BriosaLifecycleError("client-not-bound")
        return self._lock

    def _require_session(self) -> _Session:
        if self._session is None:
            raise BriosaLifecycleError("client-not-started")
        return self._session

    def _ensure_open(self) -> None:
        if self._finally_closed:
            raise BriosaLifecycleError("client-finally-closed")


def _validate_timeout(timeout: float | None) -> float | None:
    if timeout is not None and timeout <= 0:
        raise ValueError("timeout must be positive when supplied")
    return timeout


def _require_generation(generation: int | None, diagnostic_code: str) -> int:
    if generation is None or generation <= 0:
        raise BriosaLifecycleError(diagnostic_code)
    return generation


def _reserve_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])
