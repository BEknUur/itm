import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Literal

from app.application.common import HoldResolver, get_payment_or_raise
from app.application.interfaces import (
    AuditLog,
    PaymentRepository,
    QrVerificationRepository,
    TransactionManager,
)
from app.domain.entities import AuditEvent, Payment, PaymentStatus, QrVerification
from app.domain.errors import InvalidPaymentState, NotFound

_TOKEN_TTL = timedelta(minutes=5)


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class CreateQrVerification:
    def __init__(
        self,
        payments: PaymentRepository,
        verifications: QrVerificationRepository,
        audit: AuditLog,
        tx: TransactionManager,
    ) -> None:
        self._payments = payments
        self._verifications = verifications
        self._audit = audit
        self._tx = tx

    async def __call__(self, payment_id: str, owner_uid_hash: str) -> tuple[str, datetime]:
        payment = await get_payment_or_raise(self._payments, payment_id)
        now = datetime.now(UTC)
        if payment.status is not PaymentStatus.HELD or payment.hold_until is None or payment.hold_until <= now:
            raise InvalidPaymentState("A QR verification can only be created for an active hold")

        expires_at = min(now + _TOKEN_TTL, payment.hold_until)
        token = secrets.token_urlsafe(32)
        await self._verifications.invalidate_active_for_payment(payment_id, now)
        await self._verifications.add(
            QrVerification(
                token_hash=_token_hash(token),
                payment_id=payment_id,
                owner_uid_hash=owner_uid_hash,
                expires_at=expires_at,
            )
        )
        await self._audit.record(
            AuditEvent(
                payment_id,
                "QR_VERIFICATION_CREATED",
                f"customer:{payment.customer_id}:qr",
                {"expires_at": expires_at.isoformat()},
            )
        )
        await self._tx.commit()
        return token, expires_at


class ReadQrVerification:
    def __init__(
        self,
        payments: PaymentRepository,
        verifications: QrVerificationRepository,
    ) -> None:
        self._payments = payments
        self._verifications = verifications

    async def __call__(self, token: str, owner_uid_hash: str) -> Payment:
        verification = await self._verifications.get_for_update(_token_hash(token))
        if verification is None or verification.owner_uid_hash != owner_uid_hash:
            raise NotFound("QR verification not found")
        if verification.consumed_at is not None or verification.expires_at <= datetime.now(UTC):
            raise NotFound("QR verification not found")
        payment = await self._payments.get(verification.payment_id)
        if payment is None or payment.status is not PaymentStatus.HELD:
            raise NotFound("QR verification not found")
        return payment


class DecideQrVerification:
    def __init__(
        self,
        payments: PaymentRepository,
        verifications: QrVerificationRepository,
        audit: AuditLog,
        resolver: HoldResolver,
        tx: TransactionManager,
    ) -> None:
        self._payments = payments
        self._verifications = verifications
        self._audit = audit
        self._resolver = resolver
        self._tx = tx

    async def __call__(
        self, token: str, owner_uid_hash: str, decision: Literal["approve", "deny"]
    ) -> Payment:
        verification = await self._verifications.get_for_update(_token_hash(token))
        if verification is None or verification.owner_uid_hash != owner_uid_hash:
            raise NotFound("QR verification not found")
        now = datetime.now(UTC)
        if verification.consumed_at is not None or verification.expires_at <= now:
            raise NotFound("QR verification not found")

        payment = await get_payment_or_raise(self._payments, verification.payment_id)
        if payment.status is not PaymentStatus.HELD:
            raise NotFound("QR verification not found")

        verification.consumed_at = now
        await self._verifications.update(verification)
        actor = f"customer:{payment.customer_id}:qr"
        if decision == "approve":
            await self._resolver.release(payment, actor, "customer approved on a second device via QR")
        else:
            await self._resolver.cancel_as_fraud(
                payment, actor, "customer denied payment on a second device via QR"
            )
        await self._audit.record(
            AuditEvent(payment.id, "QR_VERIFICATION_DECIDED", actor, {"decision": decision})
        )
        await self._tx.commit()
        return payment
