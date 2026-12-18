"""Signed QR payment payload generation and HMAC-SHA256 verification."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import hashlib
import hmac
import json
from typing import Any
from uuid import uuid4

from app.domain.errors import (
    InvalidQrPayload,
    InvalidQrSignature,
    QrExpired,
    QrSecretNotConfigured,
)

_MAX_AMOUNT = Decimal("1000000000000.00")
_CENT = Decimal("0.01")


def normalize_amount(value: Decimal | int | str) -> Decimal:
    """Parse and validate a positive monetary Decimal with up to 2 decimal places."""
    if isinstance(value, float):
        raise InvalidQrPayload("Monetary amount must not be a float")
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise InvalidQrPayload("Invalid monetary amount") from exc
    if not dec.is_finite() or dec <= 0 or dec > _MAX_AMOUNT:
        raise InvalidQrPayload("Amount must be greater than 0 and at most 1e12")
    exponent = dec.as_tuple().exponent
    if isinstance(exponent, int) and exponent < -2:
        raise InvalidQrPayload("Amount cannot have more than 2 decimal places")
    return dec.quantize(_CENT, rounding=ROUND_HALF_UP)


def to_minor_units(amount: Decimal) -> int:
    return int((amount * 100).to_integral_exact())


@dataclass(frozen=True)
class QrPayload:
    qr_id: str
    payee: str
    amount: Decimal | None
    currency: str
    purpose: str
    expires_at: datetime
    sig: str

    @property
    def amount_minor(self) -> int | None:
        return to_minor_units(self.amount) if self.amount is not None else None

    def to_dict(self) -> dict[str, Any]:
        return {
            "qr_id": self.qr_id,
            "payee": self.payee,
            "amount": str(self.amount) if self.amount is not None else None,
            "currency": self.currency,
            "purpose": self.purpose,
            "expires_at": self.expires_at.astimezone(UTC).isoformat(),
            "sig": self.sig,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, separators=(",", ":"))


class QrService:
    """Issues and verifies HMAC-SHA256 signed QR transfer payloads."""

    def __init__(self, secret: str | None) -> None:
        self._secret = (secret or "").encode("utf-8")

    def _require_secret(self) -> bytes:
        if not self._secret:
            raise QrSecretNotConfigured("SAFESTEP_QR_SECRET is not configured")
        return self._secret

    def _sign(
        self,
        *,
        qr_id: str,
        payee: str,
        amount: Decimal | None,
        currency: str,
        purpose: str,
        expires_at: datetime,
    ) -> str:
        canonical = json.dumps(
            {
                "qr_id": qr_id,
                "payee": payee,
                "amount": str(amount) if amount is not None else None,
                "currency": currency,
                "purpose": purpose,
                "expires_at": expires_at.astimezone(UTC).isoformat(),
            },
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
        return hmac.new(self._require_secret(), canonical, hashlib.sha256).hexdigest()

    def generate(
        self,
        *,
        payee: str,
        amount: Decimal | None = None,
        purpose: str = "",
        currency: str = "KZT",
        expires_in_seconds: int = 600,
        now: datetime | None = None,
    ) -> QrPayload:
        clean_payee = payee.strip()
        if not clean_payee:
            raise InvalidQrPayload("Payee is required")
        clean_currency = currency.strip().upper() or "KZT"
        clean_purpose = purpose.strip()
        normalized_amount = normalize_amount(amount) if amount is not None else None
        issued_at = (now or datetime.now(UTC)).astimezone(UTC)
        expires_at = issued_at + timedelta(seconds=expires_in_seconds)
        qr_id = uuid4().hex[:16]
        sig = self._sign(
            qr_id=qr_id,
            payee=clean_payee,
            amount=normalized_amount,
            currency=clean_currency,
            purpose=clean_purpose,
            expires_at=expires_at,
        )
        return QrPayload(
            qr_id=qr_id,
            payee=clean_payee,
            amount=normalized_amount,
            currency=clean_currency,
            purpose=clean_purpose,
            expires_at=expires_at,
            sig=sig,
        )

    def verify(
        self,
        raw: str | dict[str, Any],
        *,
        now: datetime | None = None,
    ) -> QrPayload:
        self._require_secret()
        data = self._parse_raw(raw)

        qr_id = self._require_str(data, "qr_id")
        payee = self._require_str(data, "payee")
        currency = self._require_str(data, "currency").upper()
        sig = self._require_str(data, "sig")
        purpose_raw = data.get("purpose", "")
        if not isinstance(purpose_raw, str):
            raise InvalidQrPayload("QR field 'purpose' must be a string")
        purpose = purpose_raw.strip()

        raw_amount = data.get("amount")
        if raw_amount is None:
            amount: Decimal | None = None
        else:
            if isinstance(raw_amount, bool):
                raise InvalidQrPayload("QR field 'amount' is invalid")
            amount = normalize_amount(raw_amount)

        expires_raw = self._require_str(data, "expires_at")
        try:
            expires_at = datetime.fromisoformat(expires_raw)
        except ValueError as exc:
            raise InvalidQrPayload("Invalid QR expires_at timestamp") from exc
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        else:
            expires_at = expires_at.astimezone(UTC)

        expected_sig = self._sign(
            qr_id=qr_id,
            payee=payee,
            amount=amount,
            currency=currency,
            purpose=purpose,
            expires_at=expires_at,
        )
        if not hmac.compare_digest(sig, expected_sig):
            raise InvalidQrSignature("Invalid QR signature")

        current = (now or datetime.now(UTC)).astimezone(UTC)
        if expires_at <= current:
            raise QrExpired("QR code has expired")

        return QrPayload(
            qr_id=qr_id,
            payee=payee,
            amount=amount,
            currency=currency,
            purpose=purpose,
            expires_at=expires_at,
            sig=sig,
        )

    @staticmethod
    def _parse_raw(raw: str | dict[str, Any]) -> dict[str, Any]:
        if isinstance(raw, dict):
            return raw
        if isinstance(raw, str):
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise InvalidQrPayload("Malformed QR JSON") from exc
            if not isinstance(parsed, dict):
                raise InvalidQrPayload("QR payload must be a JSON object")
            return parsed
        raise InvalidQrPayload("Unsupported QR payload format")

    @staticmethod
    def _require_str(data: dict[str, Any], key: str) -> str:
        val = data.get(key)
        if not isinstance(val, str) or not val.strip():
            raise InvalidQrPayload(f"Missing or invalid QR field '{key}'")
        return val.strip()
