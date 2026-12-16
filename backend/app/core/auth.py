import json
from typing import Annotated, Any

import firebase_admin
from firebase_admin import auth, credentials
from firebase_admin.exceptions import FirebaseError
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from google.auth.exceptions import DefaultCredentialsError

from app.core.config import Settings

_bearer = HTTPBearer(auto_error=False)


def _firebase_app(settings: Settings) -> firebase_admin.App:
    project_id = settings.firebase_project_id
    if not project_id:
        raise RuntimeError("SAFESTEP_FIREBASE_PROJECT_ID is not configured")

    name = f"safestep-{project_id}"
    try:
        return firebase_admin.get_app(name)
    except ValueError:
        account_json = settings.firebase_service_account_json
        credential = (
            credentials.Certificate(json.loads(account_json.get_secret_value()))
            if account_json
            else None
        )
        try:
            return firebase_admin.initialize_app(
                credential=credential,
                options={"projectId": project_id},
                name=name,
            )
        except ValueError:
            return firebase_admin.get_app(name)


def verify_firebase_id_token(token: str, settings: Settings) -> dict[str, Any]:
    return auth.verify_id_token(token, app=_firebase_app(settings), check_revoked=True)


def revoke_firebase_refresh_tokens(uid: str, settings: Settings) -> None:
    auth.revoke_refresh_tokens(uid, app=_firebase_app(settings))


def require_authenticated_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> dict[str, Any]:
    settings: Settings = request.app.state.settings
    if settings.local_demo_auth:
        return {"uid": "local-demo-user", "role": "customer"}
    if not settings.firebase_project_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firebase authentication is not configured",
        )
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        verifier = request.app.state.firebase_token_verifier
        return verifier(credentials.credentials, settings)
    except (auth.InvalidIdTokenError, auth.UserDisabledError, auth.UserNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Firebase ID token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except (FirebaseError, DefaultCredentialsError, RuntimeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firebase token verification is unavailable",
        ) from exc


def require_operator(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> dict[str, Any]:
    identity = require_authenticated_user(request, credentials)
    if identity.get("role") != "operator":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Operator role required",
        )
    return identity
