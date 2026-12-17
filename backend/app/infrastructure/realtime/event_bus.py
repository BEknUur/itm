"""In-memory pub/sub adapter for real-time payment lifecycle events."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from app.application.interfaces import PaymentEvent


class QueuePaymentSubscription:
    def __init__(self, queue: asyncio.Queue[PaymentEvent]) -> None:
        self._queue = queue

    async def next_event(self, timeout: float | None = None) -> PaymentEvent | None:
        if timeout is None:
            return await self._queue.get()
        try:
            return await asyncio.wait_for(self._queue.get(), timeout=timeout)
        except TimeoutError:
            return None


class InMemoryPaymentEventBus:
    """Broadcasts payment events to connected SSE subscribers in the current process.

    Swap this adapter for a Redis pub/sub implementation behind PaymentEventBus
    when scaling beyond a single backend instance.
    """

    def __init__(self, max_queue_size: int = 256) -> None:
        self._max_queue_size = max_queue_size
        self._subscribers: set[asyncio.Queue[PaymentEvent]] = set()

    async def publish(self, event: PaymentEvent) -> None:
        for queue in tuple(self._subscribers):
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                pass

    @asynccontextmanager
    async def subscribe(self) -> AsyncIterator[QueuePaymentSubscription]:
        queue: asyncio.Queue[PaymentEvent] = asyncio.Queue(maxsize=self._max_queue_size)
        self._subscribers.add(queue)
        try:
            yield QueuePaymentSubscription(queue)
        finally:
            self._subscribers.discard(queue)
