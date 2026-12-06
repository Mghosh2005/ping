import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from cryptography.fernet import Fernet, InvalidToken
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not hashed_password:
        return False
    return pwd_context.verify(plain_password, hashed_password)


def _derive_fernet_key() -> bytes:
    if settings.TOKEN_ENCRYPTION_KEY:
        raw = settings.TOKEN_ENCRYPTION_KEY.encode("utf-8")
        try:
            Fernet(raw)
            return raw
        except Exception:
            digest = hashlib.sha256(raw).digest()
            return base64.urlsafe_b64encode(digest)
    digest = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def get_fernet() -> Fernet:
    return Fernet(_derive_fernet_key())


def encrypt_token(plaintext: str) -> str:
    if not plaintext:
        return ""
    return get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_token(ciphertext: str) -> str:
    if not ciphertext:
        return ""
    try:
        return get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt stored credential") from exc


def create_access_token(
    subject: str,
    extra_claims: Optional[Dict[str, Any]] = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    payload: Dict[str, Any] = {
        "sub": subject,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(subject: str) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {
        "sub": subject,
        "type": "refresh",
        "jti": secrets.token_urlsafe(16),
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> Dict[str, Any]:
    # Support both local HS256 JWTs and Supabase JWTs when configured
    secrets_to_try = [settings.SECRET_KEY]
    if settings.SUPABASE_JWT_SECRET:
        secrets_to_try.append(settings.SUPABASE_JWT_SECRET)

    last_error: Optional[Exception] = None
    for key in secrets_to_try:
        try:
            options = {"verify_aud": False}
            return jwt.decode(token, key, algorithms=[settings.JWT_ALGORITHM], options=options)
        except JWTError as exc:
            last_error = exc
    raise ValueError("Invalid or expired token") from last_error


def generate_signed_state(user_id: str, provider: str) -> str:
    nonce = secrets.token_urlsafe(16)
    ts = str(int(datetime.now(timezone.utc).timestamp()))
    msg = f"{user_id}:{provider}:{nonce}:{ts}".encode("utf-8")
    sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    raw = f"{user_id}:{provider}:{nonce}:{ts}:{sig}".encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("utf-8")


def verify_signed_state(state: str, expected_provider: Optional[str] = None, max_age_seconds: int = 900) -> Dict[str, str]:
    try:
        raw_bytes = base64.urlsafe_b64decode(state.encode("utf-8"))
        if base64.urlsafe_b64encode(raw_bytes).decode("utf-8") != state:
            raise ValueError("Non-canonical OAuth state encoding")
        decoded = raw_bytes.decode("utf-8")
        user_id, provider, nonce, ts_str, sig = decoded.split(":")
        msg = f"{user_id}:{provider}:{nonce}:{ts_str}".encode("utf-8")
        expected_sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            raise ValueError("Invalid OAuth state signature")
        if expected_provider and provider != expected_provider:
            raise ValueError("OAuth state provider mismatch")
        age = int(datetime.now(timezone.utc).timestamp()) - int(ts_str)
        if age < 0 or age > max_age_seconds:
            raise ValueError("OAuth state expired")
        return {"user_id": user_id, "provider": provider, "nonce": nonce}
    except Exception as exc:
        raise ValueError("Invalid OAuth state") from exc


def generate_signed_file_token(resume_id: str, user_id: str, ttl_seconds: int = 300) -> str:
    exp = int(datetime.now(timezone.utc).timestamp()) + ttl_seconds
    msg = f"{resume_id}:{user_id}:{exp}".encode("utf-8")
    sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{resume_id}:{user_id}:{exp}:{sig}".encode("utf-8")).decode("utf-8")


def verify_signed_file_token(token: str) -> Dict[str, str]:
    try:
        raw_bytes = base64.urlsafe_b64decode(token.encode("utf-8"))
        if base64.urlsafe_b64encode(raw_bytes).decode("utf-8") != token:
            raise ValueError("Non-canonical file token encoding")
        raw = raw_bytes.decode("utf-8")
        resume_id, user_id, exp_str, sig = raw.split(":")
        msg = f"{resume_id}:{user_id}:{exp_str}".encode("utf-8")
        expected_sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            raise ValueError("Invalid signature")
        if int(datetime.now(timezone.utc).timestamp()) > int(exp_str):
            raise ValueError("Signed URL expired")
        return {"resume_id": resume_id, "user_id": user_id}
    except Exception as exc:
        raise ValueError("Invalid file access token") from exc


def generate_random_token() -> str:
    return secrets.token_urlsafe(32)
