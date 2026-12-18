from dataclasses import fields
from datetime import datetime

from sqlalchemy import select, update as sa_update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities import AuditEvent, Customer, Incident, Payment, PaymentStatus
from app.domain.errors import InvalidPaymentState
from app.infrastructure.db.models import (
    AuditEventModel,
    CustomerModel,
    IncidentOutboxModel,
    PaymentModel,
)


# Entities and rows share field names, so one pair of mappers serves every table.
def to_row(model_cls, entity):
    return model_cls(**{f.name: getattr(entity, f.name) for f in fields(entity)})


def to_entity(entity_cls, row):
    return entity_cls(**{f.name: getattr(row, f.name) for f in fields(entity_cls)})


class SqlCustomerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def get(self, customer_id: str) -> Customer | None:
        row = await self._s.get(CustomerModel, customer_id)
        return to_entity(Customer, row) if row else None

    async def list(self) -> list[Customer]:
        rows = await self._s.scalars(select(CustomerModel).order_by(CustomerModel.name))
        return [to_entity(Customer, r) for r in rows]


class SqlPaymentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def get(self, payment_id: str) -> Payment | None:
        row = await self._s.get(PaymentModel, payment_id)
        return to_entity(Payment, row) if row else None

    async def get_for_update(self, payment_id: str) -> Payment | None:
        query = select(PaymentModel).where(PaymentModel.id == payment_id).with_for_update()
        row = await self._s.scalar(query)
        return to_entity(Payment, row) if row else None

    async def claim_due_holds(self, now: datetime, limit: int = 100) -> list[Payment]:
        query = (
            select(PaymentModel)
            .where(
                PaymentModel.status == PaymentStatus.HELD.value,
                PaymentModel.hold_until.is_not(None),
                PaymentModel.hold_until <= now,
            )
            .order_by(PaymentModel.hold_until)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        return [to_entity(Payment, r) for r in await self._s.scalars(query)]

    async def claim_due_hold_by_id(self, payment_id: str, now: datetime) -> Payment | None:
        query = (
            select(PaymentModel)
            .where(
                PaymentModel.id == payment_id,
                PaymentModel.status == PaymentStatus.HELD.value,
                PaymentModel.hold_until.is_not(None),
                PaymentModel.hold_until <= now,
            )
            .with_for_update(skip_locked=True)
        )
        row = await self._s.scalar(query)
        return to_entity(Payment, row) if row else None

    async def add(self, payment: Payment) -> None:
        self._s.add(to_row(PaymentModel, payment))

    async def update(self, payment: Payment) -> None:
        expected_version = payment.version
        next_version = expected_version + 1
        stmt = (
            sa_update(PaymentModel)
            .where(PaymentModel.id == payment.id, PaymentModel.version == expected_version)
            .values(
                status=payment.status.value,
                hold_until=payment.hold_until,
                step_up_attempts=payment.step_up_attempts,
                version=next_version,
            )
            .execution_options(synchronize_session=False)
        )
        result = await self._s.execute(stmt)
        if result.rowcount != 1:
            raise InvalidPaymentState(f"Payment {payment.id} was modified concurrently")
        payment.version = next_version

    async def list(self, status: PaymentStatus | None = None) -> list[Payment]:
        query = select(PaymentModel).order_by(PaymentModel.created_at.desc())
        if status is not None:
            query = query.where(PaymentModel.status == status.value)
        return [to_entity(Payment, r) for r in await self._s.scalars(query)]


class SqlAuditLog:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def record(self, event: AuditEvent) -> None:
        self._s.add(to_row(AuditEventModel, event))

    async def for_payment(self, payment_id: str) -> list[AuditEvent]:
        query = (
            select(AuditEventModel)
            .where(AuditEventModel.payment_id == payment_id)
            .order_by(AuditEventModel.created_at)
        )
        return [to_entity(AuditEvent, r) for r in await self._s.scalars(query)]

    async def all(self) -> list[AuditEvent]:
        query = select(AuditEventModel).order_by(AuditEventModel.created_at)
        return [to_entity(AuditEvent, r) for r in await self._s.scalars(query)]


class OutboxIncidentGateway:
    """ponytail: writes to an outbox table instead of calling the real Center API.
    Live national wiring is post-MVP; swap this class for an HTTP client then."""

    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def report(self, incident: Incident) -> None:
        self._s.add(to_row(IncidentOutboxModel, incident))

    async def list(self) -> list[Incident]:
        query = select(IncidentOutboxModel).order_by(IncidentOutboxModel.created_at.desc())
        return [to_entity(Incident, r) for r in await self._s.scalars(query)]


class SqlTransactionManager:
    def __init__(self, session: AsyncSession) -> None:
        self._s = session

    async def commit(self) -> None:
        await self._s.commit()
