"""Shared painting use case, independent of ADK and storage implementations."""

from typing import Protocol

from app.domain.painting import RunRequest, RunResult


class PaintingEngine(Protocol):
    async def run(self, request: RunRequest) -> RunResult: ...


async def paint(engine: PaintingEngine, request: RunRequest) -> RunResult:
    return await engine.run(request)
