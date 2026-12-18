"""Stage 3 tests: payment event bus and client/operator SSE endpoints."""

import asyncio
from datetime import UTC, datetime, timedelta
import json

from firebase_admin import auth
import httpx
from pydantic import SecretStr
from sqlalchemy import update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.application.interfaces import PaymentEventBus
from app.application.use_cases.expire import ExpireDuePayments
from app.core.config import Settings
from app.infrastructure.db.models import PaymentModel
from app.main import create_app
from tests.conftest import TEST_DB, _reset_db


def _make_sse_app():
    app = create_app(
        Settings(
            database_url=TEST_DB,
            firebase_project_id="test-project",
            qr_secret=SecretStr("test-qr-secret"),
            expire_poll_seconds=60.0,
            sse_heartbeat_seconds=1.0,
        )
    )

    def verifier(token: str, _: Settings):
        if token == "operator-token":
            return {"uid": "operator-user", "role": "operator"}
        if token == "other-token":
            return {"uid": "other-user", "role": "customer"}
        if token == "test-token":
            return {"uid": "test-user", "role": "customer"}
        raise auth.InvalidIdTokenError("Invalid test token")

    app.state.firebase_token_verifier = verifier
    return app


class _AsgiSseReader:
    def __init__(self, app, path: str, token: str) -> None:
        self._app = app
        self._path = path
        self._token = token
        self._in_q: asyncio.Queue[dict] = asyncio.Queue()
        self._out_q: asyncio.Queue[dict] = asyncio.Queue()
        self._task: asyncio.Task | None = None
        self.status_code: int | None = None
        self.headers: dict[str, str] = {}
        self._buffer = ""

    async def __aenter__(self):
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": self._path,
            "raw_path": self._path.encode(),
            "query_string": b"",
            "headers": [(b"authorization", f"Bearer {self._token}".encode())],
            "client": ("127.0.0.1", 12345),
            "server": ("testserver", 80),
        }

        async def receive():
            return await self._in_q.get()

        async def send(msg):
            await self._out_q.put(msg)

        self._task = asyncio.create_task(self._app(scope, receive, send))
        start = await asyncio.wait_for(self._out_q.get(), timeout=2.0)
        assert start["type"] == "http.response.start"
        self.status_code = start["status"]
        self.headers = {
            k.decode().lower(): v.decode() for k, v in start.get("headers", [])
        }
        return self

    async def next_event(self, timeout: float = 2.0) -> tuple[str, dict]:
        while True:
            while "\n\n" in self._buffer:
                frame, self._buffer = self._buffer.split("\n\n", 1)
                event_name = "message"
                data_lines: list[str] = []
                for line in frame.splitlines():
                    if line.startswith("event:"):
                        event_name = line[6:].strip()
                    elif line.startswith("data:"):
                        data_lines.append(line[5:].strip())
                if data_lines:
                    return event_name, json.loads("\n".join(data_lines))

            msg = await asyncio.wait_for(self._out_q.get(), timeout=timeout)
            assert msg["type"] == "http.response.body"
            self._buffer += msg.get("body", b"").decode("utf-8")
            if not msg.get("more_body", False):
                raise EOFError("SSE stream closed")

    async def __aexit__(self, *_):
        await self._in_q.put({"type": "http.disconnect"})
        if self._task:
            await asyncio.wait_for(self._task, timeout=2.0)


def test_sse_operator_receives_all_lifecycle_events():
    async def run():
        await _reset_db()
        app = _make_sse_app()
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as api:
                async with _AsgiSseReader(app, "/api/agent/events", "operator-token") as sse:
                    assert sse.status_code == 200
                    assert sse.headers["x-accel-buffering"] == "no"
                    name, payload = await sse.next_event()
                    assert name == "ready"
                    assert payload["event"] == "ready"

                    # 1. Routine payment -> created
                    r1 = await api.post(
                        "/api/payments/confirm",
                        headers={"Authorization": "Bearer test-token"},
                        json={
                            "customer_id": "aigerim",
                            "payee": "KZ12 Mother",
                            "amount": 10_000,
                            "device_id": "iphone-aigerim",
                            "failed_otp": 0,
                        },
                    )
                    assert r1.status_code == 200
                    ev_name, ev_data = await sse.next_event()
                    assert ev_name == "created"
                    assert ev_data["payment"]["id"] == r1.json()["id"]

                    # 2. Risky payment -> created + held, then released
                    r2 = await api.post(
                        "/api/payments/confirm",
                        headers={"Authorization": "Bearer test-token"},
                        json={
                            "customer_id": "aigerim",
                            "payee": "KZ99 Unknown",
                            "amount": 900_000,
                            "device_id": "unknown-android",
                            "failed_otp": 2,
                        },
                    )
                    p2_id = r2.json()["id"]
                    assert (await sse.next_event())[0] == "created"
                    ev_held, ev_held_data = await sse.next_event()
                    assert ev_held == "held"
                    assert ev_held_data["payment"]["id"] == p2_id

                    rel = await api.post(
                        f"/api/agent/holds/{p2_id}/release",
                        headers={"Authorization": "Bearer operator-token"},
                        json={"agent": "Dana", "reason": "verified"},
                    )
                    assert rel.status_code == 200
                    ev_rel, ev_rel_data = await sse.next_event()
                    assert ev_rel == "released"
                    assert ev_rel_data["payment"]["status"] == "RELEASED"

                    # 3. Another risky payment -> cancelled
                    r3 = await api.post(
                        "/api/payments/confirm",
                        headers={"Authorization": "Bearer test-token"},
                        json={
                            "customer_id": "aigerim",
                            "payee": "KZ99 Fraud",
                            "amount": 900_000,
                            "device_id": "unknown-android",
                            "failed_otp": 2,
                        },
                    )
                    p3_id = r3.json()["id"]
                    assert (await sse.next_event())[0] == "created"
                    assert (await sse.next_event())[0] == "held"

                    can = await api.post(
                        f"/api/agent/holds/{p3_id}/cancel",
                        headers={"Authorization": "Bearer operator-token"},
                        json={"agent": "Dana", "reason": "fraud"},
                    )
                    assert can.status_code == 200
                    ev_can, ev_can_data = await sse.next_event()
                    assert ev_can == "cancelled"
                    assert ev_can_data["payment"]["id"] == p3_id

                    # 4. Expired payment -> expired
                    r4 = await api.post(
                        "/api/payments/confirm",
                        headers={"Authorization": "Bearer test-token"},
                        json={
                            "customer_id": "aigerim",
                            "payee": "KZ99 Timeout",
                            "amount": 900_000,
                            "device_id": "unknown-android",
                            "failed_otp": 2,
                        },
                    )
                    p4_id = r4.json()["id"]
                    assert (await sse.next_event())[0] == "created"
                    assert (await sse.next_event())[0] == "held"

                    engine = create_async_engine(TEST_DB)
                    async with async_sessionmaker(engine)() as session:
                        await session.execute(
                            update(PaymentModel)
                            .where(PaymentModel.id == p4_id)
                            .values(hold_until=datetime.now(UTC) - timedelta(seconds=5))
                        )
                        await session.commit()
                    await engine.dispose()

                    # Trigger lazy expire on read via GET /api/payments/{p4_id}
                    g4 = await api.get(
                        f"/api/payments/{p4_id}",
                        headers={"Authorization": "Bearer test-token"},
                    )
                    assert g4.json()["status"] == "EXPIRED"
                    ev_exp, ev_exp_data = await sse.next_event()
                    assert ev_exp == "expired"
                    assert ev_exp_data["payment"]["id"] == p4_id
                    assert ev_exp_data["payment"]["status"] == "EXPIRED"

    asyncio.run(run())


def test_sse_client_stream_filters_to_own_payment_only():
    async def run():
        await _reset_db()
        app = _make_sse_app()
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as api:
                r1 = await api.post(
                    "/api/payments/confirm",
                    headers={"Authorization": "Bearer test-token"},
                    json={
                        "customer_id": "aigerim",
                        "payee": "KZ99 First",
                        "amount": 900_000,
                        "device_id": "unknown-android",
                        "failed_otp": 2,
                    },
                )
                r2 = await api.post(
                    "/api/payments/confirm",
                    headers={"Authorization": "Bearer other-token"},
                    json={
                        "customer_id": "aigerim",
                        "payee": "KZ99 Second",
                        "amount": 900_000,
                        "device_id": "unknown-android",
                        "failed_otp": 2,
                    },
                )
                p1_id = r1.json()["id"]
                p2_id = r2.json()["id"]

                async with _AsgiSseReader(app, f"/api/payments/{p1_id}/events", "test-token") as sse:
                    assert sse.status_code == 200
                    snap_name, snap_data = await sse.next_event()
                    assert snap_name == "snapshot"
                    assert snap_data["payment"]["id"] == p1_id

                    # Resolve OTHER payment p2 first -> must NOT appear on p1's stream
                    await api.post(
                        f"/api/agent/holds/{p2_id}/cancel",
                        headers={"Authorization": "Bearer operator-token"},
                        json={"agent": "Dana", "reason": "fraud"},
                    )
                    # Now resolve p1 -> MUST appear next on p1's stream
                    await api.post(
                        f"/api/agent/holds/{p1_id}/release",
                        headers={"Authorization": "Bearer operator-token"},
                        json={"agent": "Dana", "reason": "ok"},
                    )

                    ev_name, ev_data = await sse.next_event()
                    assert ev_name == "released"
                    assert ev_data["payment"]["id"] == p1_id
                    assert ev_data["payment"]["status"] == "RELEASED"

    asyncio.run(run())


def test_sse_authorization_and_foreign_payment_isolation(client, operator_client):
    p1 = client.post(
        "/api/payments/confirm",
        json={
            "customer_id": "aigerim",
            "payee": "KZ99 Private",
            "amount": 900_000,
            "device_id": "unknown-android",
            "failed_otp": 2,
        },
    ).json()

    # Customer cannot open operator stream
    assert client.get("/api/agent/events").status_code == 403
    assert client.get("/api/agent/events", headers={"Authorization": ""}).status_code == 401

    # Another customer cannot open p1's SSE stream
    foreign = client.get(
        f"/api/payments/{p1['id']}/events",
        headers={"Authorization": "Bearer other-token"},
    )
    assert foreign.status_code == 403

    # Unknown payment -> 404
    assert client.get("/api/payments/missing-id/events").status_code == 404
