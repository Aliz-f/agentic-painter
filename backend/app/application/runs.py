"""Application-owned run reservations and small persistence ports."""

import asyncio
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from typing import Protocol
from uuid import uuid4

from app.domain.painting import RunRequest, RunResult


class ActiveRunError(RuntimeError):
    """The selected local store already has an active owner."""


class RunJournal(Protocol):
    path: Path
    created_at: str
    terminal: bool
    cancellation_reason: str

    def json_file(self, name: str, data: dict, *, immutable: bool = False): ...
    def png_file(self, name: str, png: bytes, *, immutable: bool = False): ...
    def emit(self, kind: str, round_number: int, **payload): ...
    def finish(self, summary: dict): ...
    def flush(self): ...
    def start(self): ...
    def abort_if_active(self, status: str, reason: str): ...


class RunStore(Protocol):
    def exclusive(self) -> AbstractContextManager: ...
    def reconcile_locked(self): ...
    def create(self, run_id: str, request: RunRequest) -> RunJournal: ...


class JournalEngine(Protocol):
    async def execute(self, request: RunRequest, journal: RunJournal) -> RunResult: ...


class PreparedRun:
    """Queued reservation valid only within the service's exclusive context."""

    def __init__(self, engine: JournalEngine, request: RunRequest, journal: RunJournal):
        self.engine = engine
        self.request = request
        self.journal = journal
        self.run_id = journal.path.name
        self.used = False
        self.closed = False

    async def execute(self) -> RunResult:
        if self.used or self.closed:
            raise RuntimeError("Run reservation is no longer executable.")
        self.used = True
        self.journal.start()
        result = await self.engine.execute(self.request, self.journal)
        if not self.journal.terminal:
            raise RuntimeError("Engine returned without a terminal record.")
        return result


class RunService:
    def __init__(self, engine: JournalEngine, store: RunStore):
        self.engine = engine
        self.store = store

    @contextmanager
    def reserve(self, request: RunRequest):
        """Hold ownership from queued allocation through execution or abandonment."""
        with self.store.exclusive():
            self.store.reconcile_locked()
            journal = self.store.create(uuid4().hex, request)
            prepared = PreparedRun(self.engine, request, journal)
            try:
                yield prepared
            except BaseException as exc:
                interrupted = isinstance(exc, (asyncio.CancelledError, KeyboardInterrupt))
                journal.abort_if_active(
                    "interrupted" if interrupted else "failed",
                    getattr(journal, "cancellation_reason", "cancelled")
                    if interrupted
                    else type(exc).__name__,
                )
                raise
            finally:
                prepared.closed = True
                journal.abort_if_active("interrupted", "reservation_abandoned")

    async def run(self, request: RunRequest) -> RunResult:
        with self.reserve(request) as prepared:
            return await prepared.execute()
