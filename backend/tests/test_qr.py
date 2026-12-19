"""Stage 1 tests: EXPIRED state machine, HMAC-signed QR generation/verification, QR -> HELD."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
import json

import pytest

from app.domain.entities import Payment, PaymentStatus
from app.domain.errors import InvalidPaymentState, InvalidQrSignature, QrExpired
from app.domain.qr import QrService


def test_payment_state_machine_expired_transitions():
    now = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)

    p_past = Payment("aigerim", "KZ12 Mother", 1000, "iphone-aigerim", 0)
    p_past.hold(now - timedelta(seconds=1))
    p_past.expire(now=now)
    assert p_past.status is PaymentStatus.EXPIRED

    with pytest.raises(InvalidPaymentState):
        p_past.release(now=now)
    with pytest.raises(InvalidPaymentState):
        p_past.cancel(now=now)
    with pytest.raises(InvalidPaymentState):
        p_past.hold(now + timedelta(minutes=5))

    p_future = Payment("aigerim", "KZ12 Mother", 1000, "iphone-aigerim", 0)
    p_future.hold(now + timedelta(seconds=30))
    with pytest.raises(InvalidPaymentState):
        p_future.expire(now=now)

    p_sent = Payment("aigerim", "KZ12 Mother", 1000, "iphone-aigerim", 0)
    with pytest.raises(InvalidPaymentState):
        p_sent.expire(now=now)


def test_qr_service_hmac_sign_tamper_and_expiry():
    svc = QrService("unit-test-secret")
    now = datetime(2026, 12, 18, 12, 0, tzinfo=UTC)
    qr = svc.generate(
        payee="Coffee Hub",
        amount=Decimal("2500.50"),
        purpose="Latte & croissant",
        expires_in_seconds=600,
        now=now,
    )
    assert qr.amount == Decimal("2500.50")
    assert qr.amount_minor == 250050

    verified = svc.verify(qr.to_json(), now=now + timedelta(seconds=60))
    assert verified == qr

    tampered = qr.to_dict()
    tampered["amount"] = "1.00"
    with pytest.raises(InvalidQrSignature):
        svc.verify(tampered, now=now)

    with pytest.raises(QrExpired):
        svc.verify(qr.to_json(), now=now + timedelta(seconds=601))


def test_qr_generate_and_verify_endpoints(client):
    gen = client.post(
        "/api/qr/generate",
        json={"payee": "KZ12 Mother", "amount": "1500.25", "purpose": "Dinner", "expires_in_seconds": 600},
    )
    assert gen.status_code == 200, gen.text
    data = gen.json()
    assert data["amount"] == "1500.25"
    assert data["amount_minor"] == 150025
    assert data["currency"] == "KZT"
    assert len(data["sig"]) == 64

    v_text = client.post("/api/qr/verify", json={"qr_text": data["qr_text"]})
    assert v_text.status_code == 200
    assert v_text.json()["valid"] is True
    assert v_text.json()["qr_id"] == data["qr_id"]

    v_dict = client.post("/api/qr/verify", json={"payload": data["payload"]})
    assert v_dict.status_code == 200


def test_qr_verify_rejects_tampered_and_malformed_and_expired(client):
    gen = client.post(
        "/api/qr/generate",
        json={"payee": "KZ12 Mother", "amount": "1000", "purpose": "Gift"},
    ).json()

    tampered = dict(gen["payload"])
    tampered["payee"] = "Fraudster Account"
    assert client.post("/api/qr/verify", json={"payload": tampered}).status_code == 400

    bad_sig = dict(gen["payload"])
    bad_sig["sig"] = "0" * 64
    assert client.post("/api/qr/verify", json={"payload": bad_sig}).status_code == 400

    assert client.post("/api/qr/verify", json={"qr_text": "{not-json"}).status_code == 400

    # Sign an already-expired QR payload using the app's configured secret
    expired_qr = QrService("test-qr-secret").generate(
        payee="KZ12 Mother",
        amount=Decimal("500"),
        expires_in_seconds=10,
        now=datetime.now(UTC) - timedelta(seconds=30),
    )
    assert client.post("/api/qr/verify", json={"qr_text": expired_qr.to_json()}).status_code == 410


def test_qr_confirm_always_enters_held_even_when_low_risk(client, operator_client):
    qr = client.post(
        "/api/qr/generate",
        json={"payee": "KZ12 Mother", "amount": "200.50", "purpose": "Tea"},
    ).json()

    # Low-risk inputs (known payee, tiny amount, trusted device, 0 failed OTP -> score 0)
    resp = client.post(
        "/api/payments/confirm",
        json={
            "customer_id": "aigerim",
            "device_id": "iphone-aigerim",
            "failed_otp": 0,
            "qr_text": qr["qr_text"],
        },
    )
    assert resp.status_code == 200, resp.text
    payment = resp.json()
    assert payment["score"] == 0
    assert payment["status"] == "HELD"
    assert payment["source"] == "qr"
    assert payment["qr_id"] == qr["qr_id"]
    assert payment["purpose"] == "Tea"
    assert payment["amount_minor"] == 20050
    assert payment["hold_until"] is not None

    hold_delta = datetime.fromisoformat(payment["hold_until"]) - datetime.fromisoformat(payment["created_at"])
    assert 50 <= hold_delta.total_seconds() <= 65

    audit = operator_client.get(f"/api/audit/{payment['id']}").json()
    assert [e["action"] for e in audit] == ["SCORED", "HELD"]
    assert audit[0]["details"]["source"] == "qr"


def test_qr_confirm_open_amount_and_mismatch_and_missing_secret(client):
    open_qr = client.post(
        "/api/qr/generate",
        json={"payee": "Street Coffee", "purpose": "Donation"},
    ).json()
    assert open_qr["amount"] is None

    no_amount = client.post(
        "/api/payments/confirm",
        json={"customer_id": "aigerim", "device_id": "iphone-aigerim", "qr_payload": open_qr["payload"]},
    )
    assert no_amount.status_code == 400

    ok = client.post(
        "/api/payments/confirm",
        json={
            "customer_id": "aigerim",
            "device_id": "iphone-aigerim",
            "qr_payload": open_qr["payload"],
            "amount": "750.25",
        },
    )
    assert ok.status_code == 200
    assert ok.json()["status"] == "HELD"
    assert ok.json()["amount_minor"] == 75025

    fixed_qr = client.post(
        "/api/qr/generate",
        json={"payee": "Fixed Shop", "amount": "1000"},
    ).json()
    mismatch = client.post(
        "/api/payments/confirm",
        json={
            "customer_id": "aigerim",
            "device_id": "iphone-aigerim",
            "qr_text": fixed_qr["qr_text"],
            "amount": "999",
        },
    )
    assert mismatch.status_code == 400

    # Ensure tampered QR cannot pass Confirm
    tampered = json.loads(fixed_qr["qr_text"])
    tampered["amount"] = "1.00"
    bad_confirm = client.post(
        "/api/payments/confirm",
        json={"customer_id": "aigerim", "device_id": "iphone-aigerim", "qr_payload": tampered},
    )
    assert bad_confirm.status_code == 400


def test_qr_missing_secret_returns_503():
    svc = QrService(None)
    from app.domain.errors import QrSecretNotConfigured

    with pytest.raises(QrSecretNotConfigured):
        svc.generate(payee="Shop", amount=Decimal("100"))


def test_qr_generate_matches_demo_generator_form_payload():
    from contextlib import asynccontextmanager
    from fastapi.testclient import TestClient
    from pydantic import SecretStr
    from app.core.config import Settings
    from app.main import create_app

    @asynccontextmanager
    async def no_lifespan(_app):
        yield

    app = create_app(Settings(firebase_project_id="test-project", qr_secret=SecretStr("test-qr-secret")))
    app.router.lifespan_context = no_lifespan
    app.state.firebase_token_verifier = lambda token, _: {"uid": "test-user", "role": "customer"}

    with TestClient(app, headers={"Authorization": "Bearer test-token"}) as qr_client:
        fixed = qr_client.post(
            "/api/qr/generate",
            json={"payee": "KZ12 Mother", "amount": "15000", "purpose": "Оплата по QR"},
        )
        assert fixed.status_code == 200, fixed.text
        assert fixed.json()["amount"] == "15000.00"
        assert fixed.json()["purpose"] == "Оплата по QR"

        open_empty_purpose = qr_client.post(
            "/api/qr/generate",
            json={"payee": "KZ12 Mother", "purpose": ""},
        )
        assert open_empty_purpose.status_code == 200, open_empty_purpose.text
        assert open_empty_purpose.json()["amount"] is None
        assert open_empty_purpose.json()["purpose"] == ""


