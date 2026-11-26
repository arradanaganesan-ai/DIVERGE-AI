"""In-process event hub for live run progress.

The orchestrator publishes stage/progress events while it works (from a
worker thread); the ``/api/runs/{id}/ws`` endpoint subscribes one queue
per run and replays persisted DecisionEvents first, so a late joiner or
a page refresh still sees the full trail.

Thread-safety: publishers may run outside the event loop thread, so
cross-thread publishes are marshalled with ``loop.call_soon_threadsafe``.
"""
from __future__ import annotations

import asyncio
import logging
import threading
from collections import defaultdict
from typing import Any, Dict, Set

logger = logging.getLogger(__name__)


class EventHub:
    def __init__(self) -> None:
        self._queues: Dict[str, Set[asyncio.Queue]] = defaultdict(set)
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._loop_thread: int | None = None

    async def subscribe(self, run_id: str) -> asyncio.Queue:
        queue: asyncio.Queue = asyncio.Queue(maxsize=2000)
        self._loop = asyncio.get_running_loop()
        self._loop_thread = threading.get_ident()
        with self._lock:
            self._queues[run_id].add(queue)
        return queue

    async def unsubscribe(self, run_id: str, queue: asyncio.Queue) -> None:
        with self._lock:
            self._queues[run_id].discard(queue)
            if not self._queues[run_id]:
                self._queues.pop(run_id, None)

    @staticmethod
    def _safe_put(queue: asyncio.Queue, event: Dict[str, Any]) -> None:
        try:
            queue.put_nowait(event)
        except asyncio.QueueFull:  # pragma: no cover - defensive
            logger.warning("event queue full; dropping event %s", event.get("type"))

    def publish_nowait(self, run_id: str, event: Dict[str, Any]) -> None:
        """Fan out an event; safe to call from any thread."""
        with self._lock:
            targets = list(self._queues.get(run_id, ()))
        if not targets:
            return
        loop, loop_thread = self._loop, self._loop_thread
        if loop is not None and loop_thread is not None and \
                threading.get_ident() != loop_thread and not loop.is_closed():
            for queue in targets:
                try:
                    loop.call_soon_threadsafe(self._safe_put, queue, event)
                except RuntimeError:  # pragma: no cover - loop already closed
                    logger.debug("event loop closed; dropping event")
        else:
            for queue in targets:
                self._safe_put(queue, event)

    async def publish(self, run_id: str, event: Dict[str, Any]) -> None:
        self.publish_nowait(run_id, event)


hub = EventHub()
