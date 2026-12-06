from datetime import datetime, timedelta, timezone
from typing import Any, Dict
from urllib.parse import urlencode

import httpx

from app.core.config import settings
from app.core.security import decrypt_token, encrypt_token, generate_signed_state

MICROSOFT_SCOPES = ["offline_access", "User.Read", "Mail.Send"]


class OutlookProvider:
    AUTH_URL = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
    TOKEN_URL = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
    ME_URL = "https://graph.microsoft.com/v1.0/me"
    SEND_URL = "https://graph.microsoft.com/v1.0/me/sendMail"

    @property
    def is_configured(self) -> bool:
        return settings.microsoft_configured

    def get_authorization_url(self, user_id: str) -> Dict[str, str]:
        if not self.is_configured:
            raise RuntimeError("Microsoft Graph OAuth is not configured (missing MICROSOFT_CLIENT_ID / MICROSOFT_CLIENT_SECRET)")
        state = generate_signed_state(user_id=user_id, provider="microsoft")
        params = {
            "client_id": settings.MICROSOFT_CLIENT_ID,
            "redirect_uri": settings.MICROSOFT_REDIRECT_URI,
            "response_type": "code",
            "response_mode": "query",
            "scope": " ".join(MICROSOFT_SCOPES),
            "state": state,
        }
        return {"authorization_url": f"{self.AUTH_URL}?{urlencode(params)}", "state": state}

    def exchange_code(self, code: str) -> Dict[str, Any]:
        if not self.is_configured:
            raise RuntimeError("Microsoft Graph OAuth is not configured")
        with httpx.Client(timeout=20.0) as client:
            token_resp = client.post(
                self.TOKEN_URL,
                data={
                    "client_id": settings.MICROSOFT_CLIENT_ID,
                    "client_secret": settings.MICROSOFT_CLIENT_SECRET,
                    "code": code,
                    "redirect_uri": settings.MICROSOFT_REDIRECT_URI,
                    "grant_type": "authorization_code",
                },
            )
            token_resp.raise_for_status()
            tokens = token_resp.json()

            me_resp = client.get(
                self.ME_URL,
                headers={"Authorization": f"Bearer {tokens['access_token']}"},
            )
            me_resp.raise_for_status()
            me = me_resp.json()

        expires_in = int(tokens.get("expires_in", 3600))
        email = me.get("mail") or me.get("userPrincipalName") or ""
        return {
            "email_address": email,
            "encrypted_access_token": encrypt_token(tokens["access_token"]),
            "encrypted_refresh_token": encrypt_token(tokens.get("refresh_token", "")),
            "scopes": tokens.get("scope", "").split(),
            "token_expires_at": datetime.now(timezone.utc) + timedelta(seconds=expires_in),
        }

    def refresh_access_token(self, encrypted_refresh_token: str) -> Dict[str, Any]:
        refresh_token = decrypt_token(encrypted_refresh_token)
        if not refresh_token:
            raise RuntimeError("No Microsoft refresh token available")
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                self.TOKEN_URL,
                data={
                    "client_id": settings.MICROSOFT_CLIENT_ID,
                    "client_secret": settings.MICROSOFT_CLIENT_SECRET,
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

    def send_email(self, access_token: str, to_email: str, subject: str, body: str) -> str:
        with httpx.Client(timeout=20.0) as client:
            resp = client.post(
                self.SEND_URL,
                headers={"Authorization": f"Bearer {access_token}"},
                json={
                    "message": {
                        "subject": subject,
                        "body": {"contentType": "Text", "content": body},
                        "toRecipients": [{"emailAddress": {"address": to_email}}],
                    },
                    "saveToSentItems": True,
                },
            )
            resp.raise_for_status()
            return resp.headers.get("request-id", "graph-sent")


outlook_provider = OutlookProvider()
