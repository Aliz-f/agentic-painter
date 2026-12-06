"""Own asynchronous painting reservations independently of request/stream lifetimes."""

import asyncio
import logging

from app.application.runs import ActiveRunError, PreparedRun, RunService
from app.domain.painting import RunRequest

logger = logging.getLogger(__name__)


class RunTaskOwner:
    """One local worker task; the shared store lock also excludes other processes."""

    def __init__(self, service: RunService):
        self.service = service
        self.task: asyncio.Task | None = None
        self.closed = False
        self.prepared: PreparedRun | None = None

    async def start(self, request: RunRequest) -> str:
        if self.closed:
            raise RuntimeError("Run service is shutting down.")
        if self.task is not None and not self.task.done():
            raise ActiveRunError("Another run is active.")
        ready = asyncio.get_running_loop().create_future()
        self.task = asyncio.create_task(self._run(request, ready))
        # An abandoned HTTP request must not cancel the accepted reservation.
        ready.add_done_callback(self._consume_exception)
        self.task.add_done_callback(lambda _: self._settle_ready(ready))
        return await asyncio.shield(ready)

    @staticmethod
    def _settle_ready(ready):
        # A task cancelled before its coroutine starts never enters its finally block.
        if not ready.done():
            ready.cancel()

    @staticmethod
    def _consume_exception(future):
        if not future.cancelled():
            future.exception()

    async def _run(self, request, ready):
        try:
            with self.service.reserve(request) as prepared:
                self.prepared = prepared
                ready.set_result(prepared.run_id)
                await asyncio.sleep(0)
                await prepared.execute()
        except asyncio.CancelledError:
            if not ready.done():
                ready.cancel()
            raise
        except Exception as exc:
            if not ready.done():
                ready.set_exception(exc)
            else:
                # The run service persists failure/interruption. Never log provider text.
                logger.warning("Painting task ended without a normal result.")
        finally:
            self.prepared = None
            if not ready.done():
                ready.set_exception(RuntimeError("Run reservation did not complete."))

    def cancel(self, run_id: str) -> None:
        """Request interruption only for the currently owned, nonterminal run."""
        prepared, task = self.prepared, self.task
        if (
            self.closed
            or prepared is None
            or prepared.run_id != run_id
            or prepared.journal.terminal
            or task is None
            or task.done()
            or task.cancelling()
        ):
            raise ActiveRunError("Run is not cancellable by this API owner.")
        # No await between ownership check and cancellation; repeated requests
        # cannot cancel a different run or interrupt terminal cleanup.
        prepared.journal.cancellation_reason = "cancelled_by_user"
        task.cancel()

    async def close(self):
        self.closed = True
        if self.task is not None:
            if not self.task.done() and not self.task.cancelling():
                self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
