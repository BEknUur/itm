import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from firebase_admin import auth
from pydantic import SecretStr
from app.core.config import Settings
from app.infrastructure.db.models import Base
from app.main import create_app

TEST_DB = Settings().test_database_url


async def _reset_db() -> None:
    # These integration tests DROP ALL TABLES. Refuse every non-test database.
    if make_url(TEST_DB).database not in {"safestep_test", "safestep_sis1011_test"}:
        raise RuntimeError("Refusing to reset a database not explicitly named for SafeStep tests")
    engine = create_async_engine(TEST_DB)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture
def client():
    asyncio.run(_reset_db())
    app = create_app(
        Settings(
            database_url=TEST_DB,
            firebase_project_id="test-project",
            qr_secret=SecretStr("test-qr-secret"),
        )
    )

    def test_token_verifier(token: str, _: Settings):
        if token == "operator-token":
            return {"uid": "operator-user", "role": "operator"}
        if token == "other-token":
            return {"uid": "other-user", "role": "customer"}
        if token == "test-token":
            return {"uid": "test-user", "role": "customer"}
        raise auth.InvalidIdTokenError("Invalid test token")

    app.state.firebase_token_verifier = test_token_verifier
    with TestClient(app, headers={"Authorization": "Bearer test-token"}) as c:
        yield c


class _RoleClient:
    def __init__(self, base: TestClient, token: str) -> None:
        self._base = base
        self._headers = {"Authorization": f"Bearer {token}"}

    def request(self, method: str, url: str, **kwargs):
        headers = {**self._headers, **kwargs.pop("headers", {})}
        return self._base.request(method, url, headers=headers, **kwargs)

    def get(self, url: str, **kwargs):
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs):
        return self.request("POST", url, **kwargs)


@pytest.fixture
def operator_client(client):
    return _RoleClient(client, "operator-token")
