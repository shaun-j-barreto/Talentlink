from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any


class EventBroker:
    """Tiny in-process pub/sub used by the SSE endpoint.

    Events are best-effort: a slow subscriber gets dropped messages rather
    than blocking the orchestrator. The database remains the source of truth.
    """

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[dict[str, Any]]]] = (
            defaultdict(set)
        )

    def subscribe(self, search_id: str) -> asyncio.Queue[dict[str, Any]]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=512)
        self._subscribers[search_id].add(queue)
        return queue

    def unsubscribe(
        self, search_id: str, queue: asyncio.Queue[dict[str, Any]]
    ) -> None:
        subscribers = self._subscribers.get(search_id)
        if not subscribers:
            return
        subscribers.discard(queue)
        if not subscribers:
            self._subscribers.pop(search_id, None)

    def publish(self, search_id: str, event: dict[str, Any]) -> None:
        for queue in list(self._subscribers.get(search_id, ())):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                continue
