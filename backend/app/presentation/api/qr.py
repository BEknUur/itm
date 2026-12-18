"""QR transfer generation and verification endpoints."""

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends

from app.application.use_cases.qr import GenerateQr, GenerateQrCommand, VerifyQr
from app.core.auth import require_authenticated_user
from app.domain.qr import QrPayload
from app.presentation.api.schemas import QrGenerateIn, QrGenerateOut, QrVerifyIn, QrVerifyOut

router = APIRouter(
    route_class=DishkaRoute,
    tags=["qr payments"],
    dependencies=[Depends(require_authenticated_user)],
)


def _qr_out(qr: QrPayload) -> QrGenerateOut:
    return QrGenerateOut(
        qr_id=qr.qr_id,
        payee=qr.payee,
        amount=str(qr.amount) if qr.amount is not None else None,
        amount_minor=qr.amount_minor,
        currency=qr.currency,
        purpose=qr.purpose,
        expires_at=qr.expires_at,
        sig=qr.sig,
        payload=qr.to_dict(),
        qr_text=qr.to_json(),
    )


@router.post("/qr/generate", response_model=QrGenerateOut)
async def generate_qr(body: QrGenerateIn, uc: FromDishka[GenerateQr]):
    qr = await uc(
        GenerateQrCommand(
            payee=body.payee,
            amount=body.amount,
            purpose=body.purpose,
            currency=body.currency,
            expires_in_seconds=body.expires_in_seconds,
        )
    )
    return _qr_out(qr)


@router.post("/qr/verify", response_model=QrVerifyOut)
async def verify_qr(body: QrVerifyIn, uc: FromDishka[VerifyQr]):
    raw = body.qr_text if body.qr_text is not None else body.payload
    assert raw is not None
    qr = await uc(raw)
    return QrVerifyOut(
        valid=True,
        qr_id=qr.qr_id,
        payee=qr.payee,
        amount=str(qr.amount) if qr.amount is not None else None,
        amount_minor=qr.amount_minor,
        currency=qr.currency,
        purpose=qr.purpose,
        expires_at=qr.expires_at,
    )
