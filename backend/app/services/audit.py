from __future__ import annotations

import hashlib
import json
from typing import Any, Optional

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from ..models import AuditLog, User, utcnow


def log_audit(
    db: Session,
    action: str,
    entity_type: str = "",
    entity_id: str = "",
    case_id: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
    user: Optional[User] = None,
    actor_name: str = "system",
    actor_role: str = "system",
    ip_address: str = "internal",
) -> AuditLog:
    last = db.execute(select(AuditLog).order_by(desc(AuditLog.created_at), desc(AuditLog.id)).limit(1)).scalar_one_or_none()
    prev_hash = last.entry_hash if last else "0" * 64
    resolved_name = user.full_name if user else actor_name
    resolved_role = (user.role.name if user and user.role else actor_role)
    resolved_uid = user.id if user else None
    ts = utcnow()
    details_json = json.dumps(details or {}, sort_keys=True, default=str)

    payload = f"{prev_hash}|{ts.isoformat()}|{resolved_uid}|{resolved_name}|{action}|{entity_type}|{entity_id}|{case_id}|{details_json}"
    entry_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()

    entry = AuditLog(
        actor_user_id=resolved_uid,
        actor_name=resolved_name,
        actor_role=resolved_role,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        case_id=case_id,
        details_json=details_json,
        ip_address=ip_address,
        prev_hash=prev_hash,
        entry_hash=entry_hash,
        created_at=ts,
    )
    db.add(entry)
    db.flush()
    return entry
