"""Mobile-banking side: Confirm, hold warning, in-app step-up."""

from typing import Annotated, Any, Literal

from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter, Depends, HTTPException, Request

from app.application.interfaces import PaymentEventBus
from app.core.auth import require_authenticated_user
from app.application.use_cases.payments import (
    ConfirmPayment,
    ConfirmPaymentCommand,
    GetHoldWarning,
    GetPayment,
    ListCustomers,
)
from app.application.use_cases.step_up import ApproveStepUp, DenyStepUp
from app.presentation.api.schemas import (
    ConfirmPaymentIn,
    CustomerOut,
    PaymentOut,
    StepUpApproveIn,
    WarningOut,
)
from app.presentation.api.sse import serialize_payment, sse_response

router = APIRouter(
    route_class=DishkaRoute,
    tags=["mobile banking"],
    dependencies=[Depends(require_authenticated_user)],
)


@router.get("/customers", response_model=list[CustomerOut])
async def list_customers(uc: FromDishka[ListCustomers]):
    return await uc()


@router.post("/payments/confirm", response_model=PaymentOut)
async def confirm_payment(
    body: ConfirmPaymentIn,
    identity: Annotated[dict[str, Any], Depends(require_authenticated_user)],
    uc: FromDishka[ConfirmPayment],
):
    return await uc(
        ConfirmPaymentCommand(**body.model_dump(), created_by_uid=identity.get("uid"))
    )


@router.get("/payments/{payment_id}", response_model=PaymentOut)
async def get_payment(payment_id: str, uc: FromDishka[GetPayment]):
    return await uc(payment_id)


@router.get("/payments/{payment_id}/events")
async def stream_payment_events(
    payment_id: str,
    request: Request,
    identity: Annotated[dict[str, Any], Depends(require_authenticated_user)],
    uc: FromDishka[GetPayment],
    bus: FromDishka[PaymentEventBus],
):
    payment = await uc(payment_id)
    if (
        payment.created_by_uid is not None
        and identity.get("role") != "operator"
        and identity.get("uid") != payment.created_by_uid
    ):
        raise HTTPException(status_code=403, detail="Access denied for this payment")
    return sse_response(
        request=request,
        bus=bus,
        heartbeat_seconds=request.app.state.settings.sse_heartbeat_seconds,
        initial_event=("snapshot", {"event": "snapshot", "payment": serialize_payment(payment)}),
        predicate=lambda ev: ev.payment.id == payment_id,
    )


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
