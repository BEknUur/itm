"""Feature 5: contact-centre agent clears a genuine payment (or stops a fraud) in seconds."""

from app.application.common import HoldResolver, get_payment_for_update_or_raise
from app.application.interfaces import PaymentEvent, PaymentEventBus, PaymentRepository, TransactionManager
from app.application.use_cases.expire import ExpireDuePayments
from app.domain.entities import Payment, PaymentStatus


class ListHolds:
    def __init__(self, payments: PaymentRepository, expire: ExpireDuePayments) -> None:
        self._payments = payments
        self._expire = expire

    async def __call__(self) -> list[Payment]:
        await self._expire()
        return await self._payments.list(PaymentStatus.HELD)


class ListPayments:
    def __init__(self, payments: PaymentRepository, expire: ExpireDuePayments) -> None:
        self._payments = payments
        self._expire = expire

    async def __call__(self) -> list[Payment]:
        await self._expire()
        return await self._payments.list()


class ReleaseHold:
    def __init__(
        self,
        payments: PaymentRepository,
        resolver: HoldResolver,
        tx: TransactionManager,
        events: PaymentEventBus,
    ) -> None:
        self._payments = payments
        self._resolver = resolver
        self._tx = tx
        self._events = events

    async def __call__(self, payment_id: str, agent: str, reason: str) -> Payment:
        payment = await get_payment_for_update_or_raise(self._payments, payment_id)
        await self._resolver.release(payment, f"agent:{agent}", reason)
        await self._tx.commit()
        await self._events.publish(PaymentEvent("released", payment))
        return payment


class CancelHold:
    def __init__(
        self,
        payments: PaymentRepository,
        resolver: HoldResolver,
        tx: TransactionManager,
        events: PaymentEventBus,
    ) -> None:
        self._payments = payments
        self._resolver = resolver
        self._tx = tx
        self._events = events

    async def __call__(self, payment_id: str, agent: str, reason: str) -> Payment:
        payment = await get_payment_for_update_or_raise(self._payments, payment_id)
        await self._resolver.cancel_as_fraud(payment, f"agent:{agent}", reason)
        await self._tx.commit()
        await self._events.publish(PaymentEvent("cancelled", payment))
        return payment
