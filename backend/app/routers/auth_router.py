from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth import bearer_scheme, create_access_token, get_current_user, hash_password, require_roles, revoke_token, verify_password
from ..database import get_db
from ..models import Role, User, utcnow
from ..services.audit import log_audit

router = APIRouter(prefix="/api/auth", tags=["Authentication & RBAC"])


class LoginRequest(BaseModel):
    username: str
    password: str


class CreateUserRequest(BaseModel):
    username: str
    email: str
    full_name: str
    badge_number: str = ""
    unit: str = "Cyber Crime Investigation Unit"
    role_name: str = "analyst"
    password: str


def _serialize_user(u: User) -> dict:
    return {
        "id": u.id,
        "username": u.username,
        "email": u.email,
        "full_name": u.full_name,
        "badge_number": u.badge_number,
        "unit": u.unit,
        "role": u.role.name if u.role else "analyst",
        "is_active": u.is_active,
        "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
        "created_at": u.created_at.isoformat() if u.created_at else None,
    }


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username.strip()).first()
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        log_audit(
            db,
            action="login_failed",
            entity_type="user",
            details={"username": payload.username},
            actor_name=payload.username,
            ip_address=request.client.host if request.client else "unknown",
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    user.last_login_at = utcnow()
    token = create_access_token(user)
    log_audit(
        db,
        action="login_success",
        entity_type="user",
        entity_id=user.id,
        user=user,
        ip_address=request.client.host if request.client else "unknown",
    )
    db.commit()
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.post("/logout")
def logout(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    revoked = revoke_token(credentials.credentials) if credentials and credentials.credentials else False
    log_audit(db, action="logout", entity_type="user", entity_id=user.id, details={"token_revoked": revoked}, user=user)
    db.commit()
    return {"ok": True, "token_revoked": revoked}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return _serialize_user(user)


@router.get("/users")
def list_users(user: User = Depends(require_roles("admin", "investigator")), db: Session = Depends(get_db)):
    return [_serialize_user(u) for u in db.query(User).order_by(User.created_at.asc()).all()]


@router.post("/users", status_code=201)
def create_user(
    payload: CreateUserRequest,
    admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    if db.query(User).filter((User.username == payload.username) | (User.email == payload.email)).first():
        raise HTTPException(status_code=409, detail="Username or email already exists")
    role = db.query(Role).filter(Role.name == payload.role_name).first()
    if not role:
        raise HTTPException(status_code=400, detail="Invalid role name")
    if len(payload.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")
    u = User(
        username=payload.username.strip(),
        email=payload.email.strip(),
        full_name=payload.full_name.strip(),
        badge_number=payload.badge_number.strip(),
        unit=payload.unit.strip(),
        password_hash=hash_password(payload.password),
        role_id=role.id,
        is_active=True,
    )
    db.add(u)
    db.flush()
    log_audit(db, action="user_created", entity_type="user", entity_id=u.id, details={"username": u.username, "role": role.name}, user=admin)
    db.commit()
    return _serialize_user(u)


@router.get("/roles")
def list_roles(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [{"id": r.id, "name": r.name, "description": r.description} for r in db.query(Role).all()]
