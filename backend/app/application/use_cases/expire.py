"""Idempotent expiration of HELD payments whose hold_until deadline has passed."""

from datetime import UTC, datetime

from app.application.interfaces import (
    AuditLog,
    PaymentEvent,
    PaymentEventBus,
    PaymentRepository,
    TransactionManager,
)
from app.domain.entities import AuditEvent, Payment


class ExpireDuePayments:
    def __init__(
        self,
        payments: PaymentRepository,
        audit: AuditLog,
        tx: TransactionManager,
        events: PaymentEventBus,
    ) -> None:
        self._payments = payments
        self._audit = audit
        self._tx = tx
        self._events = events

    async def __call__(self, now: datetime | None = None, limit: int = 100) -> list[Payment]:
        current = now or datetime.now(UTC)
        due = await self._payments.claim_due_holds(current, limit=limit)
        if not due:
            return []

        for payment in due:
            payment.expire(now=current)
            await self._payments.update(payment)
            await self._audit.record(
                AuditEvent(payment.id, "EXPIRED", "safestep", {"reason": "hold timeout"})
            )
        await self._tx.commit()
        for payment in due:
            await self._events.publish(PaymentEvent("expired", payment))
        return due

    async def expire_one(
        self, payment_id: str, now: datetime | None = None
    ) -> Payment | None:
        current = now or datetime.now(UTC)
        payment = await self._payments.claim_due_hold_by_id(payment_id, current)
        if payment is None:
            return None

        payment.expire(now=current)
        await self._payments.update(payment)
        await self._audit.record(
            AuditEvent(payment.id, "EXPIRED", "safestep", {"reason": "hold timeout"})
        )
        await self._tx.commit()
        await self._events.publish(PaymentEvent("expired", payment))
        return payment
