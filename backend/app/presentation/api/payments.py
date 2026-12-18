"""Mobile-banking side: Confirm, hold warning, in-app step-up."""

import hashlib
from typing import Literal

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.auth import require_authenticated_user
from app.application.use_cases.payments import (
    ConfirmPayment,
    ConfirmPaymentCommand,
    GetHoldWarning,
    GetPayment,
    ListCustomers,
)
from app.application.use_cases.qr_verification import (
    CreateQrVerification,
    DecideQrVerification,
    ReadQrVerification,
)
from app.application.use_cases.step_up import ApproveStepUp, DenyStepUp
from app.presentation.api.schemas import (
    ConfirmPaymentIn,
    CustomerOut,
    PaymentOut,
    QrVerificationCreateOut,
    QrVerificationDecisionIn,
    QrVerificationLookupIn,
    QrVerificationOut,
    StepUpApproveIn,
    WarningOut,
)

router = APIRouter(
    route_class=DishkaRoute,
    tags=["mobile banking"],
    dependencies=[Depends(require_authenticated_user)],
)


def _owner_uid_hash(identity: dict) -> str:
    uid = identity.get("uid")
    if not isinstance(uid, str) or not uid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user identity is unavailable",
        )
    return hashlib.sha256(uid.encode("utf-8")).hexdigest()


@router.get("/customers", response_model=list[CustomerOut])
async def list_customers(uc: FromDishka[ListCustomers]):
    return await uc()


@router.post("/payments/confirm", response_model=PaymentOut)
async def confirm_payment(body: ConfirmPaymentIn, uc: FromDishka[ConfirmPayment]):
    return await uc(ConfirmPaymentCommand(**body.model_dump()))


@router.get("/payments/{payment_id}", response_model=PaymentOut)
async def get_payment(payment_id: str, uc: FromDishka[GetPayment]):
    return await uc(payment_id)


@router.get("/payments/{payment_id}/warning", response_model=WarningOut)
async def get_warning(
    payment_id: str,
    uc: FromDishka[GetHoldWarning],
    lang: Literal["ru", "kk", "uz", "ky"] | None = None,
):
    return await uc(payment_id, lang)


@router.post("/payments/{payment_id}/step-up/approve", response_model=PaymentOut)
async def approve_step_up(
    payment_id: str, body: StepUpApproveIn, uc: FromDishka[ApproveStepUp]
):
    return await uc(payment_id, body.device_id)


@router.post("/payments/{payment_id}/step-up/deny", response_model=PaymentOut)
async def deny_step_up(payment_id: str, uc: FromDishka[DenyStepUp]):
    return await uc(payment_id)


@router.post(
    "/payments/{payment_id}/qr-verification",
    response_model=QrVerificationCreateOut,
)
async def create_qr_verification(
    payment_id: str,
    uc: FromDishka[CreateQrVerification],
    identity: dict = Depends(require_authenticated_user),
):
    token, expires_at = await uc(payment_id, _owner_uid_hash(identity))
    return {"token": token, "expires_at": expires_at}


@router.post("/qr-verifications/lookup", response_model=QrVerificationOut)
async def lookup_qr_verification(
    body: QrVerificationLookupIn,
    read_uc: FromDishka[ReadQrVerification],
    warning_uc: FromDishka[GetHoldWarning],
    identity: dict = Depends(require_authenticated_user),
):
    payment = await read_uc(body.token, _owner_uid_hash(identity))
    warning = await warning_uc(payment.id, body.language)
    return {"payment": payment, "warning": warning}


@router.post("/qr-verifications/decision", response_model=PaymentOut)
async def decide_qr_verification(
    body: QrVerificationDecisionIn,
    uc: FromDishka[DecideQrVerification],
    identity: dict = Depends(require_authenticated_user),
):
    return await uc(body.token, _owner_uid_hash(identity), body.decision)
