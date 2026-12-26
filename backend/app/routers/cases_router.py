from __future__ import annotations

import datetime as dt
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..database import get_db
from ..models import (
    AIAction,
    AccountRelationship,
    Case,
    CaseEvent,
    ConnectedPlatform,
    Conversation,
    EcommerceSite,
    EvidenceRecord,
    ExtractedIdentifier,
    FraudFinding,
    InvestigatorApproval,
    Message,
    PlatformAccount,
    User,
    utcnow,
)
from ..services.audit import log_audit

router = APIRouter(prefix="/api", tags=["Dashboard & Cases"])


class CaseCreateRequest(BaseModel):
    title: str
    description: str = ""
    category: str = "general_cyber_fraud"
    priority: str = "medium"
    engagement_objective: str = ""
    engagement_limits: str = "No OTP/password requests. No financial transactions. No personal data submission. Escalate threats immediately."
    is_demo: bool = False


class CaseUpdateRequest(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    engagement_objective: Optional[str] = None
    engagement_limits: Optional[str] = None


class AccountAssignRequest(BaseModel):
    platform_key: str
    account_handle: str
    display_label: str = ""
    account_role: str = "authorized_test_account"


def _serialize_case(c: Case, db: Session) -> dict:
    conv_count = db.query(func.count(Conversation.id)).filter(Conversation.case_id == c.id).scalar() or 0
    ev_count = db.query(func.count(EvidenceRecord.id)).filter(EvidenceRecord.case_id == c.id).scalar() or 0
    id_count = db.query(func.count(ExtractedIdentifier.id)).filter(ExtractedIdentifier.case_id == c.id).scalar() or 0
    site_count = db.query(func.count(EcommerceSite.id)).filter(EcommerceSite.case_id == c.id).scalar() or 0
    return {
        "id": c.id,
        "case_ref": c.case_ref,
        "title": c.title,
        "description": c.description,
        "category": c.category,
        "status": c.status,
        "priority": c.priority,
        "engagement_objective": c.engagement_objective,
        "engagement_limits": c.engagement_limits,
        "authorized_by": c.authorized_by,
        "authorized_at": c.authorized_at.isoformat() if c.authorized_at else None,
        "is_demo": c.is_demo,
        "conversation_count": conv_count,
        "evidence_count": ev_count,
        "identifier_count": id_count,
        "site_count": site_count,
        "created_at": c.created_at.isoformat() if c.created_at else None,
        "updated_at": c.updated_at.isoformat() if c.updated_at else None,
    }


@router.get("/dashboard")
def dashboard_summary(
    mode: str = Query("all", description="all | live | demo"),
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cq = db.query(Case)
    iq = db.query(ExtractedIdentifier)
    fq = db.query(FraudFinding)
    rq = db.query(AccountRelationship)
    evq = db.query(EvidenceRecord)
    if mode == "live":
        cq = cq.filter(Case.is_demo.is_(False))
        iq = iq.filter(ExtractedIdentifier.is_demo.is_(False))
        fq = fq.filter(FraudFinding.is_demo.is_(False))
        rq = rq.filter(AccountRelationship.is_demo.is_(False))
        evq = evq.filter(EvidenceRecord.is_demo.is_(False))
    elif mode == "demo":
        cq = cq.filter(Case.is_demo.is_(True))
        iq = iq.filter(ExtractedIdentifier.is_demo.is_(True))
        fq = fq.filter(FraudFinding.is_demo.is_(True))
        rq = rq.filter(AccountRelationship.is_demo.is_(True))
        evq = evq.filter(EvidenceRecord.is_demo.is_(True))

    cases = cq.all()
    platforms = db.query(ConnectedPlatform).all()
    pending_approvals = db.query(func.count(InvestigatorApproval.id)).filter(InvestigatorApproval.status == "pending").scalar() or 0

    intel_by_type: dict[str, int] = {}
    for ident in iq.all():
        intel_by_type[ident.id_type] = intel_by_type.get(ident.id_type, 0) + 1

    fraud_by_cat: dict[str, int] = {}
    for fd in fq.all():
        fraud_by_cat[fd.pattern_category] = fraud_by_cat.get(fd.pattern_category, 0) + 1

    recent_events = (
        db.query(CaseEvent)
        .order_by(desc(CaseEvent.created_at))
        .limit(12)
        .all()
    )
    recent_ai = (
        db.query(AIAction)
        .order_by(desc(AIAction.created_at))
        .limit(8)
        .all()
    )

    demo_cases = sum(1 for c in cases if c.is_demo)
    live_cases = sum(1 for c in cases if not c.is_demo)

    return {
        "mode": mode,
        "has_demo_data": demo_cases > 0,
        "counts": {
            "total_cases": len(cases),
            "live_cases": live_cases,
            "demo_cases": demo_cases,
            "active_investigations": sum(1 for c in cases if c.status == "active"),
            "completed_investigations": sum(1 for c in cases if c.status in ("completed", "closed")),
            "pending_approval_cases": sum(1 for c in cases if c.status == "pending_approval"),
            "connected_platforms": sum(1 for p in platforms if p.status == "connected"),
            "integration_issues": sum(1 for p in platforms if p.status in ("failed", "restricted", "unsupported", "pending_authorization")),
            "pending_approvals": pending_approvals,
            "extracted_identifiers": iq.count(),
            "cross_platform_matches": rq.filter(AccountRelationship.match_type == "exact_match").count(),
            "evidence_records": evq.count(),
            "total_messages": db.query(func.count(Message.id)).scalar() or 0,
        },
        "intelligence_breakdown": [{"type": k, "count": v} for k, v in sorted(intel_by_type.items(), key=lambda x: -x[1])],
        "fraud_patterns": [{"category": k, "count": v} for k, v in sorted(fraud_by_cat.items(), key=lambda x: -x[1])],
        "platform_health": [
            {
                "platform_key": p.platform_key,
                "display_name": p.display_name,
                "status": p.status,
                "connector_type": p.connector_type,
                "is_live_api": p.is_live_api,
                "messages_received": p.messages_received,
                "messages_sent": p.messages_sent,
            }
            for p in platforms
        ],
        "recent_activity": [
            {
                "id": e.id,
                "case_id": e.case_id,
                "type": e.event_type,
                "summary": e.summary,
                "actor": e.actor,
                "created_at": e.created_at.isoformat(),
            }
            for e in recent_events
        ],
        "recent_ai_actions": [
            {
                "id": a.id,
                "case_id": a.case_id,
                "action_type": a.action_type,
                "summary": a.decision_summary,
                "boundary_check": a.boundary_check,
                "status": a.status,
                "created_at": a.created_at.isoformat(),
            }
            for a in recent_ai
        ],
    }


@router.get("/cases")
def list_cases(
    search: str = "",
    status_filter: str = "",
    category: str = "",
    mode: str = "all",
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Case)
    if search:
        like = f"%{search}%"
        q = q.filter((Case.title.ilike(like)) | (Case.case_ref.ilike(like)) | (Case.description.ilike(like)))
    if status_filter:
        q = q.filter(Case.status == status_filter)
    if category:
        q = q.filter(Case.category == category)
    if mode == "live":
        q = q.filter(Case.is_demo.is_(False))
    elif mode == "demo":
        q = q.filter(Case.is_demo.is_(True))
    return [_serialize_case(c, db) for c in q.order_by(desc(Case.updated_at)).all()]


@router.post("/cases", status_code=201)
def create_case(
    payload: CaseCreateRequest,
    user: User = Depends(require_roles("admin", "investigator")),
    db: Session = Depends(get_db),
):
    year = dt.datetime.now(dt.timezone.utc).year
    ref = f"SNT-{year}-{uuid.uuid4().hex[:6].upper()}"
    c = Case(
        case_ref=ref,
        title=payload.title.strip(),
        description=payload.description.strip(),
        category=payload.category,
        status="pending_approval",
        priority=payload.priority,
        engagement_objective=payload.engagement_objective.strip() or "Collect publicly disclosed contact, website, and payment references safely.",
        engagement_limits=payload.engagement_limits.strip(),
        assigned_investigator_id=user.id,
        is_demo=payload.is_demo,
    )
    db.add(c)
    db.flush()
    db.add(
        CaseEvent(
            case_id=c.id,
            event_type="case_created",
            summary=f"Case {c.case_ref} created by {user.full_name}.",
            actor=user.full_name,
        )
    )
    db.add(
        InvestigatorApproval(
            case_id=c.id,
            approval_type="case_engagement",
            target_type="case",
            target_id=c.id,
            summary=f"Authorize engagement boundaries for new case {c.case_ref}: {c.title}",
            status="pending",
            requested_by=user.full_name,
        )
    )
    log_audit(db, action="case_created", entity_type="case", entity_id=c.id, case_id=c.id, details={"case_ref": ref}, user=user)
    db.commit()
    return _serialize_case(c, db)


@router.get("/cases/{case_id}")
def get_case_detail(case_id: str, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.get(Case, case_id)
    if not c:
        raise HTTPException(status_code=404, detail="Case not found")
    data = _serialize_case(c, db)
    events = db.query(CaseEvent).filter(CaseEvent.case_id == c.id).order_by(desc(CaseEvent.created_at)).all()
    accounts = db.query(PlatformAccount).filter(PlatformAccount.case_id == c.id).all()
    convs = db.query(Conversation).filter(Conversation.case_id == c.id).all()
    sites = db.query(EcommerceSite).filter(EcommerceSite.case_id == c.id).all()
    data["events"] = [
        {"id": e.id, "event_type": e.event_type, "summary": e.summary, "actor": e.actor, "created_at": e.created_at.isoformat()}
        for e in events
    ]
    data["accounts"] = [
        {
            "id": a.id,
            "platform_key": a.platform.platform_key if a.platform else "",
            "platform_name": a.platform.display_name if a.platform else "",
            "account_handle": a.account_handle,
            "display_label": a.display_label,
            "account_role": a.account_role,
        }
        for a in accounts
    ]
    data["conversations"] = [
        {
            "id": cv.id,
            "platform_name": cv.platform.display_name if cv.platform else "",
            "counterparty_handle": cv.counterparty_handle,
            "mode": cv.mode,
            "escalation_required": cv.escalation_required,
            "updated_at": cv.updated_at.isoformat(),
        }
        for cv in convs
    ]
    data["sites"] = [
        {"id": s.id, "site_name": s.site_name, "url": s.url, "status": s.status, "layout_type": s.layout_type}
        for s in sites
    ]
    return data


@router.patch("/cases/{case_id}")
def update_case(
    case_id: str,
    payload: CaseUpdateRequest,
    user: User = Depends(require_roles("admin", "investigator")),
    db: Session = Depends(get_db),
):
    c = db.get(Case, case_id)
    if not c:
        raise HTTPException(status_code=404, detail="Case not found")
    changes = {}
    for field in ("title", "description", "category", "status", "priority", "engagement_objective", "engagement_limits"):
        val = getattr(payload, field)
        if val is not None and val != getattr(c, field):
            changes[field] = {"from": getattr(c, field), "to": val}
            setattr(c, field, val)
    if payload.status == "active" and not c.authorized_at:
        c.authorized_by = user.full_name
        c.authorized_at = utcnow()
    if changes:
        db.add(CaseEvent(case_id=c.id, event_type="case_updated", summary=f"Updated fields: {', '.join(changes.keys())}", actor=user.full_name))
        log_audit(db, action="case_updated", entity_type="case", entity_id=c.id, case_id=c.id, details=changes, user=user)
    db.commit()
    return _serialize_case(c, db)


@router.post("/cases/{case_id}/authorize")
def authorize_case(
    case_id: str,
    user: User = Depends(require_roles("admin", "investigator")),
    db: Session = Depends(get_db),
):
    c = db.get(Case, case_id)
    if not c:
        raise HTTPException(status_code=404, detail="Case not found")
    c.status = "active"
    c.authorized_by = user.full_name
    c.authorized_at = utcnow()
    for appr in db.query(InvestigatorApproval).filter(InvestigatorApproval.case_id == c.id, InvestigatorApproval.approval_type == "case_engagement", InvestigatorApproval.status == "pending").all():
        appr.status = "approved"
        appr.decided_by = user.full_name
        appr.decided_at = utcnow()
    db.add(CaseEvent(case_id=c.id, event_type="case_authorized", summary=f"Engagement authorized by {user.full_name}.", actor=user.full_name))
    log_audit(db, action="case_authorized", entity_type="case", entity_id=c.id, case_id=c.id, user=user)
    db.commit()
    return _serialize_case(c, db)


@router.post("/cases/{case_id}/accounts")
def assign_account(
    case_id: str,
    payload: AccountAssignRequest,
    user: User = Depends(require_roles("admin", "investigator")),
    db: Session = Depends(get_db),
):
    c = db.get(Case, case_id)
    if not c:
        raise HTTPException(status_code=404, detail="Case not found")
    plat = db.query(ConnectedPlatform).filter(ConnectedPlatform.platform_key == payload.platform_key).first()
    if not plat:
        raise HTTPException(status_code=404, detail="Platform not found")
    acc = PlatformAccount(
        platform_id=plat.id,
        case_id=c.id,
        account_handle=payload.account_handle.strip(),
        display_label=payload.display_label.strip(),
        account_role=payload.account_role,
        is_demo=c.is_demo,
    )
    db.add(acc)
    db.add(CaseEvent(case_id=c.id, event_type="account_assigned", summary=f"Assigned {plat.display_name} account {acc.account_handle}.", actor=user.full_name))
    log_audit(db, action="account_assigned", entity_type="platform_account", entity_id=acc.id, case_id=c.id, details={"platform": payload.platform_key, "handle": acc.account_handle}, user=user)
    db.commit()
    return {"id": acc.id, "account_handle": acc.account_handle, "platform_key": payload.platform_key}


@router.get("/cases/{case_id}/timeline")
def case_timeline(case_id: str, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.get(Case, case_id)
    if not c:
        raise HTTPException(status_code=404, detail="Case not found")
    items = []
    for e in db.query(CaseEvent).filter(CaseEvent.case_id == case_id).all():
        items.append({"timestamp": e.created_at.isoformat(), "kind": "case_event", "label": e.event_type, "summary": e.summary, "actor": e.actor})
    convs = db.query(Conversation).filter(Conversation.case_id == case_id).all()
    for cv in convs:
        pname = cv.platform.display_name if cv.platform else "Platform"
        for m in db.query(Message).filter(Message.conversation_id == cv.id).all():
            items.append({
                "timestamp": m.timestamp.isoformat(),
                "kind": f"message_{m.direction}",
                "label": f"{pname} ({m.direction})",
                "summary": f"{m.sender_handle}: {m.content[:180]}",
                "actor": m.sender_type,
                "message_id": m.id,
            })
    for a in db.query(AIAction).filter(AIAction.case_id == case_id).all():
        items.append({
            "timestamp": a.created_at.isoformat(),
            "kind": "ai_action",
            "label": f"AI: {a.action_type} ({a.boundary_check})",
            "summary": a.decision_summary,
            "actor": a.model_used,
        })
    for i in db.query(ExtractedIdentifier).filter(ExtractedIdentifier.case_id == case_id).all():
        items.append({
            "timestamp": i.created_at.isoformat(),
            "kind": "identifier",
            "label": f"Extracted {i.id_type} ({i.classification})",
            "summary": f"{i.value} — status: {i.verification_status}",
            "actor": "extractor",
        })
    items.sort(key=lambda x: x["timestamp"], reverse=True)
    return items
