import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from firebase_admin import auth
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
    app = create_app(Settings(database_url=TEST_DB, firebase_project_id="test-project"))

    def test_token_verifier(token: str, _: Settings):
        if token != "test-token":
            if token == "other-token":
                return {"uid": "other-user", "role": "operator"}
            raise auth.InvalidIdTokenError("Invalid test token")
        return {"uid": "test-user", "role": "operator"}

    app.state.firebase_token_verifier = test_token_verifier
    with TestClient(app, headers={"Authorization": "Bearer test-token"}) as c:
        yield c
