"""Features 1, 2, 4: risk score at Confirm, automatic hold, multilingual warning."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

from app.application.common import HoldPolicy, get_payment_or_raise
from app.application.interfaces import (
    AuditLog,
    CustomerRepository,
    PaymentEvent,
    PaymentEventBus,
    PaymentRepository,
    TransactionManager,
)
from app.application.use_cases.expire import ExpireDuePayments
from app.domain.entities import AuditEvent, Customer, Payment, PaymentStatus
from app.domain.errors import InvalidQrPayload, NotFound
from app.domain.qr import QrService, normalize_amount, to_minor_units
from app.domain.risk_rules import PaymentContext, RiskScorer
from app.domain.warnings import HoldWarning, build_warning


@dataclass(frozen=True)
class ConfirmPaymentCommand:
    customer_id: str
    payee: str | None = None
    amount: float | Decimal | None = None
    device_id: str = ""
    failed_otp: int = 0
    qr_text: str | None = None
    qr_payload: dict[str, Any] | None = None
    created_by_uid: str | None = None


class ConfirmPayment:
    def __init__(
        self,
        customers: CustomerRepository,
        payments: PaymentRepository,
        audit: AuditLog,
        scorer: RiskScorer,
        policy: HoldPolicy,
        tx: TransactionManager,
        qr_service: QrService,
        events: PaymentEventBus,
    ) -> None:
        self._customers = customers
        self._payments = payments
        self._audit = audit
        self._scorer = scorer
        self._policy = policy
        self._tx = tx
        self._qr = qr_service
        self._events = events

    async def __call__(self, cmd: ConfirmPaymentCommand) -> Payment:
        customer = await self._customers.get(cmd.customer_id)
        if customer is None:
            raise NotFound(f"Customer {cmd.customer_id} not found")

        is_qr = cmd.qr_text is not None or cmd.qr_payload is not None
        if is_qr:
            if self._qr is None:
                raise RuntimeError("QrService is not configured")
            raw_qr = cmd.qr_text if cmd.qr_text is not None else cmd.qr_payload
            verified = self._qr.verify(raw_qr)  # verifies HMAC + expiration
            payee = verified.payee
            if verified.amount is not None:
                if cmd.amount is not None:
                    submitted = normalize_amount(Decimal(str(cmd.amount)) if isinstance(cmd.amount, Decimal) else cmd.amount)
                    if submitted != verified.amount:
                        raise InvalidQrPayload("Submitted amount does not match signed QR amount")
                dec_amount = verified.amount
            else:
                if cmd.amount is None:
                    raise InvalidQrPayload("Amount is required for open-amount QR payment")
                dec_amount = normalize_amount(Decimal(str(cmd.amount)) if isinstance(cmd.amount, Decimal) else cmd.amount)

            amount_minor = to_minor_units(dec_amount)
            amount_for_legacy = float(dec_amount)
            source = "qr"
            qr_id = verified.qr_id
            purpose = verified.purpose
        else:
            if not cmd.payee or cmd.amount is None:
                raise InvalidQrPayload("payee and amount are required")
            payee = cmd.payee
            amount_for_legacy = float(cmd.amount)
            amount_minor = None
            source = "transfer"
            qr_id = None
            purpose = None

        risk = self._scorer.score(
            PaymentContext(customer, payee, amount_for_legacy, cmd.device_id, cmd.failed_otp)
        )
        payment = Payment(
            customer_id=customer.id,
            payee=payee,
            amount=amount_for_legacy,
            device_id=cmd.device_id,
            failed_otp=cmd.failed_otp,
            score=risk.score,
            signals=risk.signals,
            source=source,
            qr_id=qr_id,
            purpose=purpose,
            amount_minor=amount_minor,
            created_by_uid=cmd.created_by_uid,
        )
        if is_qr:
            # QR transfers always enter HELD immediately for operator/step-up review.
            payment.hold(datetime.now(UTC) + timedelta(seconds=self._policy.qr_hold_seconds))
        elif risk.score >= self._policy.risk_threshold:
            payment.hold(datetime.now(UTC) + timedelta(minutes=self._policy.hold_minutes))

        await self._payments.add(payment)
        await self._audit.record(
            AuditEvent(
                payment.id,
                "SCORED",
                "safestep",
                {
                    "score": risk.score,
                    "signals": risk.signals,
                    "threshold": self._policy.risk_threshold,
                    "source": source,
                    **({"qr_id": qr_id, "purpose": purpose} if is_qr else {}),
                },
            )
        )
        await self._audit.record(
            AuditEvent(
                payment.id,
                payment.status.value,
                "safestep",
                {
                    "hold_until": payment.hold_until.isoformat() if payment.hold_until else None,
                    "source": source,
                },
            )
        )
        await self._tx.commit()
        await self._events.publish(PaymentEvent("created", payment))
        if payment.status is PaymentStatus.HELD:
            await self._events.publish(PaymentEvent("held", payment))
        return payment


class GetPayment:
    def __init__(self, payments: PaymentRepository, expire: ExpireDuePayments) -> None:
        self._payments = payments
        self._expire = expire

    async def __call__(self, payment_id: str) -> Payment:
        payment = await get_payment_or_raise(self._payments, payment_id)
        if (
            payment.status is PaymentStatus.HELD
            and payment.hold_until is not None
            and payment.hold_until <= datetime.now(UTC)
        ):
            expired = await self._expire.expire_one(payment_id)
            if expired is not None:
                return expired
            return await get_payment_or_raise(self._payments, payment_id)
        return payment


class GetHoldWarning:
    def __init__(
        self, payments: PaymentRepository, customers: CustomerRepository, policy: HoldPolicy
    ) -> None:
        self._payments = payments
        self._customers = customers
        self._policy = policy

    async def __call__(self, payment_id: str, language: str | None) -> HoldWarning:
        payment = await get_payment_or_raise(self._payments, payment_id)
        if language is None:
            customer = await self._customers.get(payment.customer_id)
            language = customer.language if customer else "ru"
        minutes = (
            max(1, (self._policy.qr_hold_seconds + 59) // 60)
            if payment.source == "qr"
            else self._policy.hold_minutes
        )
        return build_warning(language, payment.signals, minutes)


class ListCustomers:
    def __init__(self, customers: CustomerRepository) -> None:
        self._customers = customers

    async def __call__(self) -> list[Customer]:
        return await self._customers.list()
