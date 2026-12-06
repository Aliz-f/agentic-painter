"""Replay and live delivery from the same durable cursor (no transient event queue)."""

import asyncio
import json
import logging
from time import monotonic

from app.infrastructure.persistence.sqlite import TERMINAL

logger = logging.getLogger(__name__)
PAGE_SIZE = 200
POLL_SECONDS = 0.25
HEARTBEAT_SECONDS = 10.0


def image_url(run_id, number):
    return f"/api/v1/runs/{run_id}/rounds/{number}/image"


def public_event(event):
    if event["type"] == "canvas.updated":
        event = {
            **event,
            "payload": {
                **event["payload"],
                "image_url": image_url(event["run_id"], event["round_number"]),
            },
        }
    return event


def sse_frame(event):
    data = json.dumps(public_event(event), ensure_ascii=True, allow_nan=False)
    return f"id: {event['id']}\nevent: {event['type']}\ndata: {data}\n\n"


async def stream_events(
    store,
    run_id,
    after,
    disconnected,
    *,
    poll_seconds=POLL_SECONDS,
    heartbeat_seconds=HEARTBEAT_SECONDS,
):
    """Read an atomic status/high-water window, then drain only that window.

    A terminal event in historical replay is not a reason to stop early: a later
    integrity failure can supersede it. A disconnect never owns the run task.
    """
    last_output = monotonic()
    try:
        while not await disconnected():
            status, high_water = await asyncio.to_thread(store.event_window, run_id)
            while after < high_water:
                if await disconnected():
                    return
                page = await asyncio.to_thread(store.events_after, run_id, after, limit=PAGE_SIZE)
                page = [event for event in page if event["id"] <= high_water]
                if not page or page[0]["id"] != after + 1:
                    raise RuntimeError("Durable event sequence has a gap.")
                for event in page:
                    if event["id"] != after + 1:
                        raise RuntimeError("Durable event sequence has a gap.")
                    if await disconnected():
                        return
                    after = event["id"]
                    yield sse_frame(event)
                    last_output = monotonic()
            if status in TERMINAL:
                return
            if monotonic() - last_output >= heartbeat_seconds:
                yield ": heartbeat\n\n"
                last_output = monotonic()
            await asyncio.sleep(poll_seconds)
    except asyncio.CancelledError:
        raise
    except Exception:
        # Headers may already have been sent. Close; the client may replay the
        # last durable ID. Do not invent a run.failed event or expose exceptions.
        logger.warning("Event stream ended because storage could not be read.")
