"""Use cases for signed QR generation and verification."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.domain.qr import QrPayload, QrService


@dataclass(frozen=True)
class GenerateQrCommand:
    payee: str
    amount: Decimal | None = None
    purpose: str = ""
    currency: str = "KZT"
    expires_in_seconds: int = 600


class GenerateQr:
    def __init__(self, qr_service: QrService) -> None:
        self._qr = qr_service

    async def __call__(self, cmd: GenerateQrCommand) -> QrPayload:
        return self._qr.generate(
            payee=cmd.payee,
            amount=cmd.amount,
            purpose=cmd.purpose,
            currency=cmd.currency,
            expires_in_seconds=cmd.expires_in_seconds,
        )


class VerifyQr:
    def __init__(self, qr_service: QrService) -> None:
        self._qr = qr_service

    async def __call__(self, raw: str | dict[str, Any]) -> QrPayload:
        return self._qr.verify(raw)
