from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient
from firebase_admin import auth

from app.core.auth import require_authenticated_user, require_operator
from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def auth_client():
    app = create_app(Settings(firebase_project_id="test-project"))
    app.router.lifespan_context = no_lifespan

    def test_token_verifier(token: str, _: Settings):
        if token == "disabled-token":
            raise auth.UserDisabledError("Disabled test user")
        if token == "operator-token":
            return {"uid": "operator-user", "role": "operator"}
        if token == "customer-token":
            return {"uid": "customer-user", "role": "customer"}
        if token != "test-token":
            raise auth.InvalidIdTokenError("Invalid test token")
        return {"uid": "test-user"}

    app.state.firebase_token_verifier = test_token_verifier
    revoked_users = []
    app.state.firebase_token_revoker = lambda uid, _: revoked_users.append(uid)
    app.state.revoked_users = revoked_users
    with TestClient(app, headers={"Authorization": "Bearer test-token"}) as client:
        yield client


@asynccontextmanager
async def no_lifespan(_app):
    yield


def test_health_endpoint_remains_public(auth_client):
    response = auth_client.get("/api/health", headers={"Authorization": ""})

    assert response.status_code == 200


def test_dependency_returns_only_verified_firebase_identity(auth_client):
    identity = require_authenticated_user(
        SimpleNamespace(app=auth_client.app),
        HTTPAuthorizationCredentials(scheme="Bearer", credentials="test-token"),
    )

    assert identity == {"uid": "test-user"}


def test_operator_dependency_accepts_operator_claim(auth_client):
    identity = require_operator(
        SimpleNamespace(app=auth_client.app),
        HTTPAuthorizationCredentials(scheme="Bearer", credentials="operator-token"),
    )

    assert identity == {"uid": "operator-user", "role": "operator"}


def test_operator_dependency_rejects_customer_role(auth_client):
    with pytest.raises(HTTPException) as exc_info:
        require_operator(
            SimpleNamespace(app=auth_client.app),
            HTTPAuthorizationCredentials(scheme="Bearer", credentials="customer-token"),
        )

    assert exc_info.value.status_code == 403


def test_operator_api_rejects_customer_role(auth_client):
    response = auth_client.get(
        "/api/agent/holds",
        headers={"Authorization": "Bearer customer-token"},
    )

    assert response.status_code == 403


def test_account_revokes_refresh_tokens(auth_client):
    response = auth_client.post("/api/account/revoke-sessions")

    assert response.status_code == 200
    assert response.json() == {"revoked": True}
    assert auth_client.app.state.revoked_users == ["test-user"]


def test_api_rejects_missing_bearer_token(auth_client):
    response = auth_client.get("/api/customers", headers={"Authorization": ""})

    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_api_rejects_invalid_firebase_token(auth_client):
    response = auth_client.get(
        "/api/customers",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401


def test_api_rejects_disabled_firebase_user(auth_client):
    response = auth_client.get(
        "/api/customers",
        headers={"Authorization": "Bearer disabled-token"},
    )

    assert response.status_code == 401


def test_api_reports_missing_firebase_project_configuration(auth_client):
    auth_client.app.state.settings.firebase_project_id = None

    response = auth_client.get("/api/customers")

    assert response.status_code == 503
