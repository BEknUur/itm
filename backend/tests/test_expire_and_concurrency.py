"""Stage 2 tests: auto-expire worker, lazy expire on read, idempotency, race protection."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
import time

from fastapi.testclient import TestClient
from firebase_admin import auth
from pydantic import SecretStr
import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.application.use_cases.expire import ExpireDuePayments
from app.core.config import Settings
from app.core.di import build_container
from app.domain.errors import InvalidPaymentState
from app.infrastructure.db.models import PaymentModel
from app.infrastructure.db.repositories import SqlPaymentRepository
from app.main import create_app
from tests.conftest import TEST_DB, _reset_db
from tests.test_flows import confirm


async def _set_hold_until_past(payment_id: str) -> None:
    engine = create_async_engine(TEST_DB)
    async with async_sessionmaker(engine)() as session:
        await session.execute(
            update(PaymentModel)
            .where(PaymentModel.id == payment_id)
            .values(hold_until=datetime.now(UTC) - timedelta(seconds=5))
        )
        await session.commit()
    await engine.dispose()


def test_auto_expire_use_case_is_idempotent_and_audits_once(client, operator_client):
    payment = confirm(client)
    asyncio.run(_set_hold_until_past(payment["id"]))

    async def run_expire_twice():
        container = build_container(Settings(database_url=TEST_DB))
        try:
            async with container() as req:
                uc = await req.get(ExpireDuePayments)
                first = await uc()
            async with container() as req:
                uc = await req.get(ExpireDuePayments)
                second = await uc()
            return first, second
        finally:
            await container.close()

    first, second = asyncio.run(run_expire_twice())
    assert [p.id for p in first] == [payment["id"]]
    assert first[0].status.value == "EXPIRED"
    assert second == []

    audit = operator_client.get(f"/api/audit/{payment['id']}").json()
    expired_events = [e for e in audit if e["action"] == "EXPIRED"]
    assert len(expired_events) == 1
    assert expired_events[0]["actor"] == "safestep"
    assert expired_events[0]["details"] == {"reason": "hold timeout"}


def test_lazy_expire_on_read_updates_status_and_blocks_late_decisions(client, operator_client):
    payment = confirm(client)
    asyncio.run(_set_hold_until_past(payment["id"]))

    read_resp = client.get(f"/api/payments/{payment['id']}")
    assert read_resp.status_code == 200
    assert read_resp.json()["status"] == "EXPIRED"

    assert operator_client.get("/api/agent/holds").json() == []

    # Repeat reads or late decisions cannot create duplicate EXPIRED events or revive payment.
    assert client.get(f"/api/payments/{payment['id']}").json()["status"] == "EXPIRED"
    assert operator_client.post(
        f"/api/agent/holds/{payment['id']}/release",
        json={"agent": "Dana", "reason": "late release"},
    ).status_code == 409
    assert operator_client.post(
        f"/api/agent/holds/{payment['id']}/cancel",
        json={"agent": "Dana", "reason": "late cancel"},
    ).status_code == 409
    assert client.post(
        f"/api/payments/{payment['id']}/step-up/approve",
        json={"device_id": "iphone-aigerim"},
    ).status_code == 409

    audit = operator_client.get(f"/api/audit/{payment['id']}").json()
    assert [e["action"] for e in audit].count("EXPIRED") == 1


def test_lifespan_background_worker_expires_due_hold():
    asyncio.run(_reset_db())
    app = create_app(
        Settings(
            database_url=TEST_DB,
            firebase_project_id="test-project",
            qr_secret=SecretStr("test-qr-secret"),
            expire_poll_seconds=0.1,
        )
    )

    def verifier(token: str, _: Settings):
        if token == "operator-token":
            return {"uid": "op", "role": "operator"}
        if token == "test-token":
            return {"uid": "cust", "role": "customer"}
        raise auth.InvalidIdTokenError("invalid")

    app.state.firebase_token_verifier = verifier

    with TestClient(app, headers={"Authorization": "Bearer test-token"}) as c:
        payment = confirm(c)
        asyncio.run(_set_hold_until_past(payment["id"]))
        deadline = time.monotonic() + 2.0
        status = None
        while time.monotonic() < deadline:
            # Query directly in DB or via endpoint; wait for background tick first
            time.sleep(0.15)
            audit = c.get(
                f"/api/audit/{payment['id']}",
                headers={"Authorization": "Bearer operator-token"},
            ).json()
            if any(e["action"] == "EXPIRED" for e in audit):
                status = c.get(f"/api/payments/{payment['id']}").json()["status"]
                break
        assert status == "EXPIRED"


def test_concurrent_release_and_cancel_race_loser_gets_409(client, operator_client):
    payment = confirm(client)
    pid = payment["id"]

    def do_release():
        return operator_client.post(
            f"/api/agent/holds/{pid}/release",
            json={"agent": "Dana", "reason": "verified customer"},
        )

    def do_cancel():
        return operator_client.post(
            f"/api/agent/holds/{pid}/cancel",
            json={"agent": "Alex", "reason": "suspected fraud"},
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(do_release)
        f2 = pool.submit(do_cancel)
        r1, r2 = f1.result(), f2.result()

    assert sorted([r1.status_code, r2.status_code]) == [200, 409]

    audit = operator_client.get(f"/api/audit/{pid}").json()
    decisions = [e["action"] for e in audit if e["action"] in ("RELEASED", "CANCELLED")]
    assert len(decisions) == 1


def test_optimistic_lock_version_conflict_raises_invalid_state(client):
    payment = confirm(client)
    pid = payment["id"]

    async def collide():
        engine = create_async_engine(TEST_DB)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with factory() as s1, factory() as s2:
                repo1 = SqlPaymentRepository(s1)
                repo2 = SqlPaymentRepository(s2)
                p1 = await repo1.get(pid)
                p2 = await repo2.get(pid)
                assert p1 is not None and p2 is not None
                p1.release()
                p2.cancel()
                await repo1.update(p1)
                await s1.commit()
                with pytest.raises(InvalidPaymentState):
                    await repo2.update(p2)
        finally:
            await engine.dispose()

    asyncio.run(collide())
