from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request

from app.core.auth import require_authenticated_user

router = APIRouter(
    tags=["account"],
    dependencies=[Depends(require_authenticated_user)],
)


@router.post("/account/revoke-sessions")
async def revoke_sessions(
    request: Request,
    identity: Annotated[dict[str, Any], Depends(require_authenticated_user)],
):
    request.app.state.firebase_token_revoker(
        identity["uid"],
        request.app.state.settings,
    )
    return {"revoked": True}
