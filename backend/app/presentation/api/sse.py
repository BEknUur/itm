"""Server-Sent Events formatting and streaming helpers."""

from collections.abc import AsyncIterator, Callable
import json
from typing import Any

from fastapi import Request
from fastapi.responses import StreamingResponse

from app.application.interfaces import PaymentEvent, PaymentEventBus
from app.domain.entities import Payment
from app.presentation.api.schemas import PaymentOut

SSE_HEADERS = {
    "Cache-Control": "no-store",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


def serialize_payment(payment: Payment) -> dict[str, Any]:
    return PaymentOut.model_validate(payment).model_dump(mode="json")


def format_sse(event_name: str, payload: dict[str, Any]) -> str:
    body = json.dumps(payload, ensure_ascii=False)
    return f"event: {event_name}\ndata: {body}\n\n"


def sse_response(
    *,
    request: Request,
    bus: PaymentEventBus,
    heartbeat_seconds: float,
    initial_event: tuple[str, dict[str, Any]],
    predicate: Callable[[PaymentEvent], bool] | None = None,
) -> StreamingResponse:
    async def _stream() -> AsyncIterator[str]:
        yield "retry: 3000\n\n"
        yield format_sse(initial_event[0], initial_event[1])
        async with bus.subscribe() as sub:
            while not await request.is_disconnected():
                event = await sub.next_event(timeout=heartbeat_seconds)
                if event is None:
                    if await request.is_disconnected():
                        break
                    yield ": keep-alive\n\n"
                    continue
                if predicate is not None and not predicate(event):
                    continue
                yield format_sse(
                    event.event_type,
                    {
                        "event": event.event_type,
                        "payment": serialize_payment(event.payment),
                        "occurred_at": event.occurred_at.isoformat(),
                    },
                )

    return StreamingResponse(
        _stream(),
        media_type="text/event-stream",
        headers=SSE_HEADERS,
    )
