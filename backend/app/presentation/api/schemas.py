from datetime import date, datetime
from decimal import Decimal
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.entities import PaymentStatus
from app.domain.qr import normalize_amount


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CustomerOut(_Out):
    id: str
    name: str
    language: str
    trusted_devices: list[str]
    known_payees: list[str]
    avg_amount: float


class ConfirmPaymentIn(BaseModel):
    customer_id: str = Field(min_length=1)
    payee: str | None = Field(default=None, max_length=200)
    amount: Decimal | None = Field(default=None, gt=0, le=Decimal("1000000000000"))
    device_id: str = Field(min_length=1, max_length=200)
    failed_otp: int = Field(0, ge=0, le=10)
    qr_text: str | None = None
    qr_payload: dict[str, Any] | None = None

    @field_validator("customer_id", "device_id")
    @classmethod
    def trim_and_reject_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("A nonblank value is required")
        return value

    @field_validator("payee")
    @classmethod
    def trim_optional_payee(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("A nonblank value is required")
        return value

    @model_validator(mode="after")
    def validate_source_fields(self) -> "ConfirmPaymentIn":
        if self.qr_text is None and self.qr_payload is None:
            if not self.payee or self.amount is None:
                raise ValueError("payee and amount are required for non-QR payments")
        return self


class PaymentOut(_Out):
    id: str
    customer_id: str
    payee: str
    amount: float
    device_id: str
    score: int
    signals: list[str]
    status: PaymentStatus
    hold_until: datetime | None
    step_up_attempts: int
    created_at: datetime
    source: str = "transfer"
    qr_id: str | None = None
    purpose: str | None = None
    amount_minor: int | None = None


class QrGenerateIn(BaseModel):
    payee: str = Field(min_length=1, max_length=200)
    amount: Decimal | None = Field(default=None, gt=0, le=Decimal("1000000000000"))
    purpose: str = Field(default="", max_length=200)
    currency: str = Field(default="KZT", min_length=3, max_length=10)
    expires_in_seconds: int = Field(default=600, ge=10, le=86400)

    @field_validator("payee", "currency")
    @classmethod
    def strip_required(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("A nonblank value is required")
        return value

    @field_validator("purpose")
    @classmethod
    def strip_purpose(cls, value: str) -> str:
        return value.strip()

    @field_validator("amount", mode="before")
    @classmethod
    def validate_decimal_amount(cls, value: Any) -> Decimal | None:
        if value is None:
            return None
        if isinstance(value, float):
            raise ValueError("Pass QR amount as string or integer, not float")
        return normalize_amount(value)


class QrGenerateOut(_Out):
    qr_id: str
    payee: str
    amount: str | None
    amount_minor: int | None
    currency: str
    purpose: str
    expires_at: datetime
    sig: str
    payload: dict[str, Any]
    qr_text: str


class QrVerifyIn(BaseModel):
    qr_text: str | None = None
    payload: dict[str, Any] | None = None

    @model_validator(mode="after")
    def require_one(self) -> "QrVerifyIn":
        if self.qr_text is None and self.payload is None:
            raise ValueError("Provide qr_text or payload")
        return self


class QrVerifyOut(_Out):
    valid: bool = True
    qr_id: str
    payee: str
    amount: str | None
    amount_minor: int | None
    currency: str
    purpose: str
    expires_at: datetime


class WarningOut(_Out):
    language: str
    title: str
    body: str
    action: str
    confirm_label: str
    deny_label: str
    reasons: list[str]


class StepUpApproveIn(BaseModel):
    device_id: str = Field(min_length=1, max_length=200)

    @field_validator("device_id")
    @classmethod
    def trim_device(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("A nonblank device ID is required")
        return value


class AgentDecisionIn(BaseModel):
    agent: str = Field(min_length=1)
    reason: str = Field(min_length=1)

    @field_validator("agent", "reason")
    @classmethod
    def explicit_nonblank_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("An explicit nonblank value is required")
        return value


class AuditEventOut(_Out):
    id: str
    payment_id: str
    action: str
    actor: str
    details: dict
    created_at: datetime


class IncidentOut(_Out):
    id: str
    payment_id: str
    customer_id: str
    payee: str
    amount: float
    signals: list[str]
    reason: str
    created_at: datetime


class AnalyticsQuery(BaseModel):
    start_date: date | None = None
    end_date: date | None = None

    @field_validator("start_date", "end_date", mode="before")
    @classmethod
    def iso_date_only(cls, value):
        if isinstance(value, str) and not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError("Use an ISO date in YYYY-MM-DD format")
        return value


class DailyAnalyticsOut(_Out):
    date: date
    total: int
    held: int
    released: int
    cancelled: int


class OperationsAnalyticsOut(_Out):
    start_date: date
    end_date: date
    total_payments: int
    held_payments: int
    current_held: int
    released_payments: int
    cancelled_payments: int
    cancelled_amount: float
    average_resolution_seconds: float | None
    daily: list[DailyAnalyticsOut]
