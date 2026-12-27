from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import json
import secrets
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models import User

bearer_scheme = HTTPBearer(auto_error=False)

# In-memory JWT revocation list (maps jti -> expiry epoch); checked on every protected call
_REVOKED_JTIS: dict[str, int] = {}


def _prune_revoked() -> None:
    now_ts = int(dt.datetime.now(dt.timezone.utc).timestamp())
    expired = [k for k, exp in _REVOKED_JTIS.items() if exp < now_ts]
    for k in expired:
        _REVOKED_JTIS.pop(k, None)


def revoke_token(token: str) -> bool:
    """Revoke a JWT token server-side by recording its unique jti until natural expiry."""
    try:
        payload = decode_access_token(token)
    except Exception:
        return False
    jti = payload.get("jti")
    exp = int(payload.get("exp", 0))
    if not jti:
        return False
    _prune_revoked()
    _REVOKED_JTIS[jti] = exp
    return True


def is_token_revoked(jti: Optional[str]) -> bool:
    if not jti:
        return False
    _prune_revoked()
    return jti in _REVOKED_JTIS


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000)
    return f"pbkdf2_sha256$200000${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, iterations_s, salt, digest_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        dk = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), int(iterations_s)
        )
        return hmac.compare_digest(dk.hex(), digest_hex)
    except Exception:
        return False


def create_access_token(user: User) -> str:
    now = dt.datetime.now(dt.timezone.utc)
    exp = now + dt.timedelta(minutes=settings.ACCESS_TOKEN_MINUTES)
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": user.id,
        "jti": secrets.token_hex(16),
        "username": user.username,
        "role": user.role.name if user.role else "investigator",
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    signing_input = (
        f"{_b64url_encode(json.dumps(header, separators=(',', ':')).encode())}."
        f"{_b64url_encode(json.dumps(payload, separators=(',', ':')).encode())}"
    )
    sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256).digest()
    return f"{signing_input}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> dict:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Invalid token format")
    signing_input = f"{parts[0]}.{parts[1]}"
    expected_sig = hmac.new(
        settings.SECRET_KEY.encode("utf-8"), signing_input.encode("ascii"), hashlib.sha256
    ).digest()
    actual_sig = _b64url_decode(parts[2])
    if not hmac.compare_digest(expected_sig, actual_sig):
        raise ValueError("Invalid signature")
    payload = json.loads(_b64url_decode(parts[1]).decode("utf-8"))
    if int(dt.datetime.now(dt.timezone.utc).timestamp()) > int(payload.get("exp", 0)):
        raise ValueError("Token expired")
    if is_token_revoked(payload.get("jti")):
        raise ValueError("Token has been revoked (signed out)")
    return payload


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    try:
        payload = decode_access_token(credentials.credentials)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired token: {exc}",
        )
    user = db.get(User, payload["sub"])
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User inactive or not found")
    return user


def require_roles(*allowed_roles: str):
    def _checker(user: User = Depends(get_current_user)) -> User:
        role_name = user.role.name if user.role else ""
        if role_name not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{role_name}' lacks permission for this action. Required: {', '.join(allowed_roles)}",
            )
        return user
    return _checker
