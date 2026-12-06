import uuid
from fastapi import APIRouter, Depends, Query
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.config import settings
from app.core.deps import get_current_user
from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.core.security import verify_signed_state
from app.db.session import get_db
from app.models.outreach import EmailAccount
from app.models.user import User
from app.modules.integrations.calendar_provider import CALENDAR_SCOPES
from app.modules.integrations.gmail_provider import gmail_provider
from app.modules.integrations.outlook_provider import outlook_provider

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.get("/status")
def integration_status(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    accounts = db.query(EmailAccount).filter(EmailAccount.user_id == user.id).all()
    gmail_accounts = [a for a in accounts if a.provider == "gmail" and a.status == "connected"]
    outlook_accounts = [a for a in accounts if a.provider == "outlook" and a.status == "connected"]
    calendar_connected = any(
        any("calendar" in s for s in (a.scopes or []))
        for a in gmail_accounts
    )
    return {
        "google_oauth_configured": gmail_provider.is_configured,
        "microsoft_oauth_configured": outlook_provider.is_configured,
        "gmail_connected": len(gmail_accounts) > 0,
        "outlook_connected": len(outlook_accounts) > 0,
        "google_calendar_connected": calendar_connected,
        "accounts": [
            {
                "id": str(a.id),
                "provider": a.provider,
                "email_address": a.email_address,
                "status": a.status,
                "scopes": a.scopes or [],
                "last_error": a.last_error,
                "updated_at": a.updated_at.isoformat(),
            }
            for a in accounts
        ],
    }


@router.get("/google/authorize")
def authorize_google(
    include_calendar: bool = Query(default=False),
    user: User = Depends(get_current_user),
):
    if not gmail_provider.is_configured:
        raise BadRequestError(
            "Google OAuth is not configured on this server. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET."
        )
    extra = CALENDAR_SCOPES if include_calendar else None
    return gmail_provider.get_authorization_url(user_id=str(user.id), extra_scopes=extra)


@router.get("/google/callback")
def google_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: Session = Depends(get_db),
):
    try:
        parsed_state = verify_signed_state(state, expected_provider="google")
        user_id = uuid.UUID(parsed_state["user_id"])
    except ValueError as exc:
        raise BadRequestError(str(exc)) from exc

    token_data = gmail_provider.exchange_code(code)
    account = (
        db.query(EmailAccount)
        .filter(
            EmailAccount.user_id == user_id,
            EmailAccount.provider == "gmail",
            EmailAccount.email_address == token_data["email_address"],
        )
        .first()
    )
    if not account:
        account = EmailAccount(
            user_id=user_id,
            provider="gmail",
            email_address=token_data["email_address"],
        )
        db.add(account)

    account.encrypted_access_token = token_data["encrypted_access_token"]
    if token_data["encrypted_refresh_token"]:
        account.encrypted_refresh_token = token_data["encrypted_refresh_token"]
    account.scopes = token_data["scopes"]
    account.token_expires_at = token_data["token_expires_at"]
    account.status = "connected"
    account.last_error = None

    record_audit_log(db, action="integration.gmail_connected", resource_type="email_account", resource_id=str(account.id), user_id=user_id)
    db.commit()
    return RedirectResponse(url=f"{settings.FRONTEND_URL}/settings?connected=gmail")


@router.get("/microsoft/authorize")
def authorize_microsoft(user: User = Depends(get_current_user)):
    if not outlook_provider.is_configured:
        raise BadRequestError(
            "Microsoft Graph OAuth is not configured on this server. Set MICROSOFT_CLIENT_ID and MICROSOFT_CLIENT_SECRET."
        )
    return outlook_provider.get_authorization_url(user_id=str(user.id))


@router.get("/microsoft/callback")
def microsoft_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: Session = Depends(get_db),
):
    try:
        parsed_state = verify_signed_state(state, expected_provider="microsoft")
        user_id = uuid.UUID(parsed_state["user_id"])
    except ValueError as exc:
        raise BadRequestError(str(exc)) from exc

    token_data = outlook_provider.exchange_code(code)
    account = (
        db.query(EmailAccount)
        .filter(
            EmailAccount.user_id == user_id,
            EmailAccount.provider == "outlook",
            EmailAccount.email_address == token_data["email_address"],
        )
        .first()
    )
    if not account:
        account = EmailAccount(
            user_id=user_id,
            provider="outlook",
            email_address=token_data["email_address"],
        )
        db.add(account)

    account.encrypted_access_token = token_data["encrypted_access_token"]
    if token_data["encrypted_refresh_token"]:
        account.encrypted_refresh_token = token_data["encrypted_refresh_token"]
    account.scopes = token_data["scopes"]
    account.token_expires_at = token_data["token_expires_at"]
    account.status = "connected"
    account.last_error = None

    record_audit_log(db, action="integration.outlook_connected", resource_type="email_account", resource_id=str(account.id), user_id=user_id)
    db.commit()
    return RedirectResponse(url=f"{settings.FRONTEND_URL}/settings?connected=outlook")


@router.delete("/accounts/{account_id}")
def disconnect_account(
    account_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    account = db.query(EmailAccount).filter(EmailAccount.id == account_id).first()
    if not account:
        raise NotFoundError("Connected account")
    if account.user_id != user.id:
        raise ForbiddenError()

    account.status = "disconnected"
    account.encrypted_access_token = ""
    account.encrypted_refresh_token = ""
    record_audit_log(db, action="integration.disconnected", resource_type="email_account", resource_id=str(account_id), user_id=user.id)
    db.commit()
    return {"disconnected": True}
