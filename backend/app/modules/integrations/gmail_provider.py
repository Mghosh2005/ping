import base64
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode

import httpx

from app.core.config import settings
from app.core.security import decrypt_token, encrypt_token, generate_signed_state

# Minimal scopes: send-only + userinfo email; NEVER request gmail.readonly by default.
GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/userinfo.email",
]


class GmailProvider:
    AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
    TOKEN_URL = "https://oauth2.googleapis.com/token"
    USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"
    SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"

    @property
    def is_configured(self) -> bool:
        return settings.google_configured

    def get_authorization_url(self, user_id: str, extra_scopes: Optional[List[str]] = None) -> Dict[str, str]:
        if not self.is_configured:
            raise RuntimeError("Google OAuth is not configured on the server (missing GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET)")
        state = generate_signed_state(user_id=user_id, provider="google")
        scopes = list(GMAIL_SCOPES)
        if extra_scopes:
            for s in extra_scopes:
                if s not in scopes:
                    scopes.append(s)
        params = {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope": " ".join(scopes),
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
        return {"authorization_url": f"{self.AUTH_URL}?{urlencode(params)}", "state": state}

    def exchange_code(self, code: str) -> Dict[str, Any]:
        if not self.is_configured:
            raise RuntimeError("Google OAuth is not configured")
        with httpx.Client(timeout=20.0) as client:
            token_resp = client.post(
                self.TOKEN_URL,
                data={
                    "code": code,
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                    "grant_type": "authorization_code",
                },
            )
            token_resp.raise_for_status()
            tokens = token_resp.json()

            info_resp = client.get(
                self.USERINFO_URL,
                headers={"Authorization": f"Bearer {tokens['access_token']}"},
            )
            info_resp.raise_for_status()
            user_info = info_resp.json()

        expires_in = int(tokens.get("expires_in", 3600))
        return {
            "email_address": user_info.get("email", ""),
            "encrypted_access_token": encrypt_token(tokens["access_token"]),
            "encrypted_refresh_token": encrypt_token(tokens.get("refresh_token", "")),
            "scopes": tokens.get("scope", "").split(),
            "token_expires_at": datetime.now(timezone.utc) + timedelta(seconds=expires_in),
        }

    def refresh_access_token(self, encrypted_refresh_token: str) -> Dict[str, Any]:
        if not self.is_configured:
            raise RuntimeError("Google OAuth is not configured")
        refresh_token = decrypt_token(encrypted_refresh_token)
        if not refresh_token:
            raise RuntimeError("No refresh token available for this Gmail account")
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                self.TOKEN_URL,
                data={
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "refresh_token": refresh_token,
                    "grant_type": "refresh_token",
                },
            )
            resp.raise_for_status()
            data = resp.json()
        expires_in = int(data.get("expires_in", 3600))
        return {
            "access_token": data["access_token"],
            "encrypted_access_token": encrypt_token(data["access_token"]),
            "token_expires_at": datetime.now(timezone.utc) + timedelta(seconds=expires_in),
        }

    def send_email(
        self,
        access_token: str,
        sender_email: str,
        to_email: str,
        subject: str,
        body: str,
    ) -> str:
        message = MIMEText(body, "plain", "utf-8")
        message["to"] = to_email
        message["from"] = sender_email
        message["subject"] = subject
        raw = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")

        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                self.SEND_URL,
                headers={"Authorization": f"Bearer {access_token}"},
                json={"raw": raw},
            )
            resp.raise_for_status()
            payload = resp.json()
            return str(payload.get("id", ""))


gmail_provider = GmailProvider()
