from datetime import datetime, timedelta, timezone
from typing import Optional
from urllib.parse import urlencode
import uuid

import httpx
from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from app.core.audit import record_audit_log
from app.core.config import settings
from app.core.deps import get_current_user
from app.core.exceptions import BadRequestError, ConflictError, UnauthorizedError
from app.core.rate_limit import limiter
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_random_token,
    generate_signed_state,
    hash_password,
    verify_password,
    verify_signed_state,
)
from app.db.session import get_db
from app.models.user import CareerPreference, User, UserProfile

router = APIRouter(prefix="/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=200)
    timezone: str = Field(default="UTC", max_length=64)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class CallbackRequest(BaseModel):
    access_token: Optional[str] = None
    supabase_uid: Optional[str] = None
    email: Optional[EmailStr] = None
    full_name: Optional[str] = ""


class VerifyEmailRequest(BaseModel):
    token: str


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str


def _user_summary(user: User) -> dict:
    return {
        "id": str(user.id),
        "email": user.email,
        "role": user.role,
        "is_verified": user.is_verified,
        "onboarding_completed": user.onboarding_completed,
        "timezone": user.timezone,
        "full_name": user.profile.full_name if user.profile else "",
        "headline": user.profile.headline if user.profile else "",
    }


def _issue_session(response: Response, user: User) -> dict:
    access_token = create_access_token(
        subject=str(user.id),
        extra_claims={"email": user.email, "role": user.role},
    )
    refresh_token = create_refresh_token(subject=str(user.id))
    response.set_cookie(
        key="ping_access_token",
        value=access_token,
        httponly=True,
        samesite="lax",
        secure=settings.APP_ENV == "production",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "user": _user_summary(user),
    }


@router.get("/providers")
def auth_providers():
    return {
        "supabase_configured": settings.supabase_configured,
        "google_oauth_configured": settings.supabase_configured or settings.google_configured,
        "supabase_url": settings.SUPABASE_URL or None,
    }


@router.post("/register")
@limiter.limit("20/minute")
def register(request: Request, payload: RegisterRequest, response: Response, db: Session = Depends(get_db)):
    normalized_email = payload.email.lower().strip()
    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        raise ConflictError("An account with this email already exists")

    verification_token = generate_random_token()
    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        role="USER",
        is_active=True,
        # In local dev without external SMTP, keep verification token inspectable and mark unverified until verified via link/endpoint
        is_verified=False,
        verification_token=verification_token,
        onboarding_completed=False,
        timezone=payload.timezone or "UTC",
        notification_preferences={"matches": True, "followups": True, "meetings": True},
        email_preferences={"daily_digest": True, "require_approval": True},
    )
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        full_name=payload.full_name.strip(),
        public_profile_url=f"ping.app/p/{str(user.id)[:8]}",
    )
    prefs = CareerPreference(user_id=user.id)
    db.add(profile)
    db.add(prefs)

    record_audit_log(
        db,
        action="user.registered",
        resource_type="user",
        resource_id=str(user.id),
        user_id=user.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(user)

    session_data = _issue_session(response, user)
    # Expose verification token only in non-production for local testing/verification workflow
    if settings.APP_ENV != "production":
        session_data["dev_verification_token"] = verification_token
    return session_data


@router.post("/login")
@limiter.limit("30/minute")
def login(request: Request, payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    normalized_email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == normalized_email).first()
    if not user or not user.password_hash or not verify_password(payload.password, user.password_hash):
        raise UnauthorizedError("Invalid email or password")
    if not user.is_active:
        raise UnauthorizedError("Account has been deactivated")

    record_audit_log(
        db,
        action="user.login",
        resource_type="user",
        resource_id=str(user.id),
        user_id=user.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return _issue_session(response, user)


@router.post("/callback")
def auth_callback(payload: CallbackRequest, response: Response, db: Session = Depends(get_db)):
    """Synchronizes a verified Supabase OAuth/email session with PING's local user record."""
    email: Optional[str] = str(payload.email).lower().strip() if payload.email else None
    supabase_uid: Optional[str] = payload.supabase_uid

    if payload.access_token:
        try:
            claims = decode_token(payload.access_token)
            supabase_uid = claims.get("sub") or supabase_uid
            email = (claims.get("email") or email or "").lower().strip() or None
        except ValueError as exc:
            raise UnauthorizedError("Invalid callback token") from exc

    if not email:
        raise BadRequestError("Email is required for auth callback")

    user = db.query(User).filter(User.email == email).first()
    if not user:
        user = User(
            email=email,
            supabase_uid=supabase_uid,
            role="USER",
            is_active=True,
            is_verified=True,
            onboarding_completed=False,
        )
        db.add(user)
        db.flush()
        db.add(UserProfile(user_id=user.id, full_name=(payload.full_name or "").strip(), public_profile_url=f"ping.app/p/{str(user.id)[:8]}"))
        db.add(CareerPreference(user_id=user.id))
    else:
        if supabase_uid and not user.supabase_uid:
            user.supabase_uid = supabase_uid
        user.is_verified = True

    record_audit_log(db, action="user.auth_callback", resource_type="user", resource_id=str(user.id), user_id=user.id)
    db.commit()
    db.refresh(user)
    return _issue_session(response, user)


@router.post("/verify-email")
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.verification_token == payload.token).first()
    if not user:
        raise BadRequestError("Invalid or expired verification token")
    user.is_verified = True
    user.verification_token = None
    record_audit_log(db, action="user.email_verified", resource_type="user", resource_id=str(user.id), user_id=user.id)
    db.commit()
    return {"verified": True, "user_id": str(user.id)}


@router.post("/resend-verification")
def resend_verification(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if user.is_verified:
        return {"already_verified": True}
    token = generate_random_token()
    user.verification_token = token
    db.commit()
    res = {"sent": True}
    if settings.APP_ENV != "production":
        res["dev_verification_token"] = token
    return res


@router.post("/forgot-password")
@limiter.limit("10/minute")
def forgot_password(request: Request, payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    token = generate_random_token()
    if user:
        user.reset_token = token
        user.reset_token_expires_at = datetime.now(timezone.utc) + timedelta(hours=1)
        record_audit_log(db, action="user.password_reset_requested", resource_type="user", resource_id=str(user.id), user_id=user.id)
        db.commit()
    resp = {"message": "If an account exists for that email, reset instructions have been issued."}
    if user and settings.APP_ENV != "production":
        resp["dev_reset_token"] = token
    return resp


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.reset_token == payload.token).first()
    if not user or not user.reset_token_expires_at:
        raise BadRequestError("Invalid or expired reset token")
    expires = user.reset_token_expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > expires:
        raise BadRequestError("Reset token has expired")
    user.password_hash = hash_password(payload.new_password)
    user.reset_token = None
    user.reset_token_expires_at = None
    record_audit_log(db, action="user.password_reset_completed", resource_type="user", resource_id=str(user.id), user_id=user.id)
    db.commit()
    return {"reset": True}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.password_hash and not verify_password(payload.current_password, user.password_hash):
        raise UnauthorizedError("Current password is incorrect")
    user.password_hash = hash_password(payload.new_password)
    record_audit_log(db, action="user.password_changed", resource_type="user", resource_id=str(user.id), user_id=user.id)
    db.commit()
    return {"changed": True}


@router.post("/refresh")
def refresh_session(payload: RefreshRequest, response: Response, db: Session = Depends(get_db)):
    try:
        claims = decode_token(payload.refresh_token)
        if claims.get("type") != "refresh":
            raise ValueError("Not a refresh token")
        uid = uuid.UUID(str(claims["sub"]))
    except Exception as exc:
        raise UnauthorizedError("Invalid refresh token") from exc

    user = db.query(User).filter(User.id == uid, User.is_active == True).first()  # noqa: E712
    if not user:
        raise UnauthorizedError("User not found")
    return _issue_session(response, user)


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie("ping_access_token")
    return {"logged_out": True}


@router.get("/google/login")
def google_login_url():
    if not settings.google_configured:
        raise BadRequestError("Google OAuth is not configured on the server")
    state = generate_signed_state(user_id="anon", provider="google_login")
    redirect_uri = f"{settings.FRONTEND_URL.rstrip('/')}/auth/callback"
    backend_cb = settings.GOOGLE_REDIRECT_URI.replace("/integrations/google/callback", "/auth/google/callback")
    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": backend_cb,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
    }
    return {"authorization_url": f"https://accounts.google.com/o/oauth2/v2/auth?{urlencode(params)}", "redirect_hint": redirect_uri}


@router.get("/google/callback")
def google_login_callback(
    code: str = Query(...),
    state: str = Query(...),
    db: Session = Depends(get_db),
):
    if not settings.google_configured:
        raise BadRequestError("Google OAuth is not configured")
    try:
        verify_signed_state(state, expected_provider="google_login")
    except ValueError as exc:
        raise BadRequestError(str(exc)) from exc

    backend_cb = settings.GOOGLE_REDIRECT_URI.replace("/integrations/google/callback", "/auth/google/callback")
    with httpx.Client(timeout=20.0) as client:
        tok_resp = client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "redirect_uri": backend_cb,
                "grant_type": "authorization_code",
            },
        )
        tok_resp.raise_for_status()
        tokens = tok_resp.json()
        info_resp = client.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {tokens['access_token']}"},
        )
        info_resp.raise_for_status()
        info = info_resp.json()

    email = (info.get("email") or "").lower().strip()
    if not email:
        raise BadRequestError("Google account did not return an email address")

    user = db.query(User).filter(User.email == email).first()
    if not user:
        user = User(email=email, role="USER", is_active=True, is_verified=True, onboarding_completed=False)
        db.add(user)
        db.flush()
        db.add(UserProfile(user_id=user.id, full_name=info.get("name", ""), photo_url=info.get("picture"), public_profile_url=f"ping.app/p/{str(user.id)[:8]}"))
        db.add(CareerPreference(user_id=user.id))
    else:
        user.is_verified = True
        if user.profile and info.get("picture") and not user.profile.photo_url:
            user.profile.photo_url = info["picture"]
    db.commit()
    db.refresh(user)

    jwt_token = create_access_token(subject=str(user.id), extra_claims={"email": user.email, "role": user.role})
    return RedirectResponse(url=f"{settings.FRONTEND_URL.rstrip('/')}/auth/callback?token={jwt_token}&onboarding={str(user.onboarding_completed).lower()}")
