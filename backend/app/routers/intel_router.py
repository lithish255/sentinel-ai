from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import desc
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..database import get_db
from ..models import (
    AIAction,
    AccountRelationship,
    Case,
    CaseEvent,
    Conversation,
    ExtractedIdentifier,
    FraudFinding,
    InvestigatorApproval,
    Message,
    SuspectProfile,
    User,
    utcnow,
)
from ..services.audit import log_audit
from ..services.connectors.registry import get_connector
from ..services.correlation import build_correlation_graph, run_correlation_engine
from ..services.messaging import record_message_with_evidence
from ..services.profiling import refresh_suspect_profile

router = APIRouter(prefix="/api", tags=["Conversations, Intelligence & Profiling"])


class ConversationControlRequest(BaseModel):
    mode: str  # ai_auto | ai_supervised | manual_takeover | paused | terminated
    reason: str = ""
    max_ai_turns: Optional[int] = None
    objective: Optional[str] = None


class ManualSendRequest(BaseModel):
    content: str


class ReviewDecisionRequest(BaseModel):
    status: str  # verified | rejected | approved | needs_review | dismissed
    notes: str = ""


# ---- Conversations & AI Monitor ----

@router.get("/conversations")
def list_conversations(
    case_id: str = "",
    platform_key: str = "",
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Conversation)
    if case_id:
        q = q.filter(Conversation.case_id == case_id)
    convs = q.order_by(desc(Conversation.updated_at)).all()
    out = []
    for c in convs:
        pk = c.platform.platform_key if c.platform else ""
        if platform_key and pk != platform_key:
            continue
        msg_count = db.query(Message).filter(Message.conversation_id == c.id).count()
        pending_draft = (
            db.query(AIAction)
            .filter(AIAction.conversation_id == c.id, AIAction.status == "pending_approval", AIAction.action_type.in_(["reply_generated", "escalation"]))
            .order_by(desc(AIAction.created_at))
            .first()
        )
        draft_text = ""
        if pending_draft:
            meta = json.loads(pending_draft.metadata_json or "{}")
            draft_text = meta.get("suggested_reply", "")
        out.append({
            "id": c.id,
            "case_id": c.case_id,
            "platform_key": pk,
            "platform_name": c.platform.display_name if c.platform else "Platform",
            "counterparty_handle": c.counterparty_handle,
            "counterparty_display_name": c.counterparty_display_name,
            "mode": c.mode,
            "approval_status": c.approval_status,
            "objective": c.objective,
            "ai_turns_used": c.ai_turns_used,
            "max_ai_turns": c.max_ai_turns,
            "escalation_required": c.escalation_required,
            "escalation_reason": c.escalation_reason,
            "ai_summary": c.ai_summary,
            "message_count": msg_count,
            "has_pending_draft": bool(pending_draft and draft_text),
            "pending_draft_id": pending_draft.id if pending_draft else None,
            "is_demo": c.is_demo,
            "updated_at": c.updated_at.isoformat(),
        })
    return out


@router.get("/conversations/{conv_id}")
def get_conversation_detail(conv_id: str, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.get(Conversation, conv_id)
    if not c:
        raise HTTPException(status_code=404, detail="Conversation not found")
    msgs = db.query(Message).filter(Message.conversation_id == c.id).order_by(Message.timestamp.asc()).all()
    actions = db.query(AIAction).filter(AIAction.conversation_id == c.id).order_by(desc(AIAction.created_at)).all()
    idents = db.query(ExtractedIdentifier).filter(ExtractedIdentifier.conversation_id == c.id).all()
    return {
        "id": c.id,
        "case_id": c.case_id,
        "platform_key": c.platform.platform_key if c.platform else "",
        "platform_name": c.platform.display_name if c.platform else "Platform",
        "counterparty_handle": c.counterparty_handle,
        "counterparty_display_name": c.counterparty_display_name,
        "mode": c.mode,
        "approval_status": c.approval_status,
        "objective": c.objective,
        "ai_turns_used": c.ai_turns_used,
        "max_ai_turns": c.max_ai_turns,
        "escalation_required": c.escalation_required,
        "escalation_reason": c.escalation_reason,
        "ai_summary": c.ai_summary,
        "is_demo": c.is_demo,
        "messages": [
            {
                "id": m.id,
                "external_message_id": m.external_message_id,
                "direction": m.direction,
                "sender_type": m.sender_type,
                "sender_handle": m.sender_handle,
                "content": m.content,
                "content_hash": m.content_hash,
                "is_immutable": m.is_immutable,
                "timestamp": m.timestamp.isoformat(),
            }
            for m in msgs
        ],
        "ai_actions": [
            {
                "id": a.id,
                "action_type": a.action_type,
                "model_used": a.model_used,
                "decision_summary": a.decision_summary,
                "reasoning": a.reasoning,
                "boundary_check": a.boundary_check,
                "status": a.status,
                "supporting_message_id": a.supporting_message_id,
                "metadata": json.loads(a.metadata_json or "{}"),
                "created_at": a.created_at.isoformat(),
            }
            for a in actions
        ],
        "identifiers": [
            {
                "id": i.id,
                "id_type": i.id_type,
                "value": i.value,
                "classification": i.classification,
                "confidence": i.confidence,
                "verification_status": i.verification_status,
                "explanation": i.explanation,
                "message_id": i.message_id,
            }
            for i in idents
        ],
    }


@router.post("/conversations/{conv_id}/control")
def control_conversation(
    conv_id: str,
    payload: ConversationControlRequest,
    user: User = Depends(require_roles("admin", "investigator")),
    db: Session = Depends(get_db),
):
    allowed = {"ai_auto", "ai_supervised", "manual_takeover", "paused", "terminated"}
    if payload.mode not in allowed:
        raise HTTPException(status_code=400, detail=f"Invalid mode. Allowed: {sorted(allowed)}")
    c = db.get(Conversation, conv_id)
    if not c:
        raise HTTPException(status_code=404, detail="Conversation not found")
    prev_mode = c.mode
    c.mode = payload.mode
    if payload.max_ai_turns is not None:
        c.max_ai_turns = max(1, min(100, payload.max_ai_turns))
    if payload.objective is not None:
        c.objective = payload.objective
    if payload.mode in ("ai_auto", "ai_supervised"):
        c.escalation_required = False
        c.approval_status = "approved"
    db.add(
        CaseEvent(
            case_id=c.case_id,
            event_type="conversation_control",
            summary=f"Mode changed on {c.counterparty_handle}: {prev_mode} -> {payload.mode}. {payload.reason}".strip(),
            actor=user.full_name,
        )
    )
    log_audit(
        db,
        action="conversation_mode_changed",
        entity_type="conversation",
        entity_id=c.id,
        case_id=c.case_id,
        details={"from": prev_mode, "to": payload.mode, "reason": payload.reason},
        user=user,
    )
    db.commit()
    return {"ok": True, "conversation_id": c.id, "mode": c.mode}


@router.post("/conversations/{conv_id}/send-manual")
async def send_manual_message(
    conv_id: str,
    payload: ManualSendRequest,
    user: User = Depends(require_roles("admin", "investigator")),
    db: Session = Depends(get_db),
):
    c = db.get(Conversation, conv_id)
    if not c:
        raise HTTPException(status_code=404, detail="Conversation not found")
    if c.mode == "terminated":
        raise HTTPException(status_code=409, detail="Conversation is terminated")
    if not payload.content.strip():
        raise HTTPException(status_code=400, detail="Message content required")
    pk = c.platform.platform_key if c.platform else ""
    conn = get_connector(pk)
    send_res = await conn.send_message(c.external_thread_id, payload.content.strip()) if conn else None
    msg = record_message_with_evidence(
        db=db,
        conv=c,
        direction="outbound",
        sender_type="investigator",
        sender_handle=user.full_name,
        content=payload.content.strip(),
        external_message_id=send_res.external_message_id if send_res else "",
        raw_payload={"delivery_mode": send_res.delivery_mode if send_res else "manual"},
        preserved_by=user.full_name,
    )
    log_audit(db, action="manual_message_sent", entity_type="message", entity_id=msg.id, case_id=c.case_id, user=user)
    db.commit()
    return {"ok": True, "message_id": msg.id, "delivery_mode": send_res.delivery_mode if send_res else "manual"}


@router.post("/conversations/{conv_id}/approve-draft/{action_id}")
async def approve_ai_draft(
    conv_id: str,
    action_id: str,
    user: User = Depends(require_roles("admin", "investigator")),
    db: Session = Depends(get_db),
):
    c = db.get(Conversation, conv_id)
    action = db.get(AIAction, action_id)
    if not c or not action or action.conversation_id != c.id:
        raise HTTPException(status_code=404, detail="Conversation or AI draft not found")
    meta = json.loads(action.metadata_json or "{}")
    reply_text = meta.get("suggested_reply", "")
    if not reply_text:
        raise HTTPException(status_code=400, detail="No draft reply attached to this AI action")
    pk = c.platform.platform_key if c.platform else ""
    conn = get_connector(pk)
    send_res = await conn.send_message(c.external_thread_id, reply_text) if conn else None
    msg = record_message_with_evidence(
        db=db,
        conv=c,
        direction="outbound",
        sender_type="ai_agent",
        sender_handle="Sentinel AI (Investigator Approved)",
        content=reply_text,
        external_message_id=send_res.external_message_id if send_res else "",
        preserved_by=user.full_name,
    )
    action.status = "executed"
    c.ai_turns_used = (c.ai_turns_used or 0) + 1
    c.escalation_required = False
    for appr in db.query(InvestigatorApproval).filter(InvestigatorApproval.target_id == action.id, InvestigatorApproval.status == "pending").all():
        appr.status = "approved"
        appr.decided_by = user.full_name
        appr.decided_at = utcnow()
    log_audit(db, action="ai_draft_approved_sent", entity_type="ai_action", entity_id=action.id, case_id=c.case_id, user=user)
    db.commit()
    return {"ok": True, "message_id": msg.id, "content": reply_text}


# ---- Extracted Identifiers ----

@router.get("/identifiers")
def list_identifiers(
    case_id: str = "",
    id_type: str = "",
    classification: str = "",
    verification_status: str = "",
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(ExtractedIdentifier)
    if case_id:
        q = q.filter(ExtractedIdentifier.case_id == case_id)
    if id_type:
        q = q.filter(ExtractedIdentifier.id_type == id_type)
    if classification:
        q = q.filter(ExtractedIdentifier.classification == classification)
    if verification_status:
        q = q.filter(ExtractedIdentifier.verification_status == verification_status)
    rows = q.order_by(desc(ExtractedIdentifier.created_at)).all()
    out = []
    for i in rows:
        src_msg = db.get(Message, i.message_id) if i.message_id else None
        out.append({
            "id": i.id,
            "case_id": i.case_id,
            "conversation_id": i.conversation_id,
            "message_id": i.message_id,
            "platform_key": i.platform_key,
            "id_type": i.id_type,
            "value": i.value,
            "normalized_value": i.normalized_value,
            "classification": i.classification,
            "confidence": i.confidence,
            "explanation": i.explanation,
            "source_excerpt": i.source_excerpt,
            "original_message": src_msg.content if src_msg else "",
            "original_sender": src_msg.sender_handle if src_msg else "",
            "original_timestamp": src_msg.timestamp.isoformat() if src_msg else None,
            "verification_status": i.verification_status,
            "reviewed_by": i.reviewed_by,
            "is_demo": i.is_demo,
            "created_at": i.created_at.isoformat(),
        })
    return out


@router.patch("/identifiers/{ident_id}")
def review_identifier(
    ident_id: str,
    payload: ReviewDecisionRequest,
    user: User = Depends(require_roles("admin", "investigator", "analyst")),
    db: Session = Depends(get_db),
):
    if payload.status not in ("observed", "ai_suggested", "verified", "rejected"):
        raise HTTPException(status_code=400, detail="Invalid verification status")
    ident = db.get(ExtractedIdentifier, ident_id)
    if not ident:
        raise HTTPException(status_code=404, detail="Identifier not found")
    ident.verification_status = payload.status
    ident.reviewed_by = user.full_name
    ident.reviewed_at = utcnow()
    log_audit(db, action="identifier_reviewed", entity_type="extracted_identifier", entity_id=ident.id, case_id=ident.case_id, details={"status": payload.status, "value": ident.value}, user=user)
    db.commit()
    return {"ok": True, "id": ident.id, "verification_status": ident.verification_status}


# ---- Cross-Platform Correlation & Interactive Graph ----

@router.get("/correlations")
def list_correlations(
    case_id: str = "",
    match_type: str = "",
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(AccountRelationship)
    if case_id:
        q = q.filter(AccountRelationship.case_id == case_id)
    if match_type:
        q = q.filter(AccountRelationship.match_type == match_type)
    rows = q.order_by(desc(AccountRelationship.strength_score)).all()
    out = []
    for r in rows:
        ca = db.get(Conversation, r.source_conversation_id)
        cb = db.get(Conversation, r.target_conversation_id)
        msg_ids = json.loads(r.supporting_message_ids_json or "[]")
        support_msgs = [
            {
                "id": m.id,
                "sender_handle": m.sender_handle,
                "content": m.content,
                "timestamp": m.timestamp.isoformat(),
            }
            for m in (db.query(Message).filter(Message.id.in_(msg_ids)).all() if msg_ids else [])
        ]
        out.append({
            "id": r.id,
            "case_id": r.case_id,
            "source_account": f"{ca.counterparty_handle} ({ca.platform.display_name if ca.platform else ''})" if ca else "",
            "target_account": f"{cb.counterparty_handle} ({cb.platform.display_name if cb.platform else ''})" if cb else "",
            "source_conversation_id": r.source_conversation_id,
            "target_conversation_id": r.target_conversation_id,
            "match_type": r.match_type,
            "shared_id_type": r.shared_id_type,
            "shared_value": r.shared_value,
            "strength_score": r.strength_score,
            "explanation": r.explanation,
            "caveat_note": r.caveat_note,
            "supporting_messages": support_msgs,
            "review_status": r.review_status,
            "reviewed_by": r.reviewed_by,
            "reviewed_notes": r.reviewed_notes,
            "is_demo": r.is_demo,
            "created_at": r.created_at.isoformat(),
        })
    return out


@router.post("/correlations/run")
def trigger_correlation(
    case_id: Optional[str] = Query(None),
    user: User = Depends(require_roles("admin", "investigator", "analyst")),
    db: Session = Depends(get_db),
):
    rels = run_correlation_engine(db, case_id=case_id or None)
    convs = db.query(Conversation).all()
    for cv in convs:
        if not case_id or cv.case_id == case_id:
            refresh_suspect_profile(db, cv)
    log_audit(db, action="correlation_engine_run", entity_type="correlation", case_id=case_id, details={"relationships_evaluated": len(rels)}, user=user)
    db.commit()
    return {"ok": True, "evaluated": len(rels)}


@router.get("/correlations/graph")
def correlation_graph(case_id: str = "", _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return build_correlation_graph(db, case_id=case_id or None)


@router.patch("/correlations/{rel_id}")
def review_relationship(
    rel_id: str,
    payload: ReviewDecisionRequest,
    user: User = Depends(require_roles("admin", "investigator")),
    db: Session = Depends(get_db),
):
    if payload.status not in ("approved", "rejected", "needs_review", "pending"):
        raise HTTPException(status_code=400, detail="Invalid review status")
    rel = db.get(AccountRelationship, rel_id)
    if not rel:
        raise HTTPException(status_code=404, detail="Relationship not found")
    rel.review_status = payload.status
    rel.reviewed_by = user.full_name
    rel.reviewed_notes = payload.notes
    rel.reviewed_at = utcnow()
    for cid in (rel.source_conversation_id, rel.target_conversation_id):
        cv = db.get(Conversation, cid)
        if cv:
            refresh_suspect_profile(db, cv)
    log_audit(
        db,
        action="relationship_reviewed",
        entity_type="account_relationship",
        entity_id=rel.id,
        case_id=rel.case_id,
        details={"decision": payload.status, "shared_value": rel.shared_value, "notes": payload.notes},
        user=user,
    )
    db.commit()
    return {"ok": True, "id": rel.id, "review_status": rel.review_status}


# ---- Fraud Pattern Analysis ----

@router.get("/fraud-findings")
def list_fraud_findings(case_id: str = "", _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(FraudFinding)
    if case_id:
        q = q.filter(FraudFinding.case_id == case_id)
    rows = q.order_by(desc(FraudFinding.confidence)).all()
    out = []
    for f in rows:
        cv = db.get(Conversation, f.conversation_id)
        msg_ids = json.loads(f.supporting_message_ids_json or "[]")
        support_msgs = [
            {"id": m.id, "sender_handle": m.sender_handle, "content": m.content, "timestamp": m.timestamp.isoformat()}
            for m in (db.query(Message).filter(Message.id.in_(msg_ids)).all() if msg_ids else [])
        ]
        out.append({
            "id": f.id,
            "case_id": f.case_id,
            "conversation_id": f.conversation_id,
            "account_handle": cv.counterparty_handle if cv else "",
            "platform_name": cv.platform.display_name if (cv and cv.platform) else "",
            "pattern_category": f.pattern_category,
            "title": f.title,
            "confidence": f.confidence,
            "indicators": json.loads(f.indicators_json or "[]"),
            "repeated_narratives": json.loads(f.repeated_narratives_json or "[]"),
            "payment_requests": json.loads(f.payment_requests_json or "[]"),
            "claim_changes": json.loads(f.claim_changes_json or "[]"),
            "supporting_messages": support_msgs,
            "explanation": f.explanation,
            "verification_status": f.verification_status,
            "reviewed_by": f.reviewed_by,
            "is_demo": f.is_demo,
            "created_at": f.created_at.isoformat(),
        })
    return out


@router.patch("/fraud-findings/{finding_id}")
def review_fraud_finding(
    finding_id: str,
    payload: ReviewDecisionRequest,
    user: User = Depends(require_roles("admin", "investigator")),
    db: Session = Depends(get_db),
):
    if payload.status not in ("verified", "rejected", "ai_suggested"):
        raise HTTPException(status_code=400, detail="Invalid status")
    fd = db.get(FraudFinding, finding_id)
    if not fd:
        raise HTTPException(status_code=404, detail="Fraud finding not found")
    fd.verification_status = payload.status
    fd.reviewed_by = user.full_name
    log_audit(db, action="fraud_finding_reviewed", entity_type="fraud_finding", entity_id=fd.id, case_id=fd.case_id, details={"status": payload.status}, user=user)
    db.commit()
    return {"ok": True, "id": fd.id, "verification_status": fd.verification_status}


# ---- Suspect Account Profiles ----

@router.get("/profiles")
def list_profiles(case_id: str = "", _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(SuspectProfile)
    if case_id:
        q = q.filter(SuspectProfile.case_id == case_id)
    return [
        {
            "id": p.id,
            "case_id": p.case_id,
            "conversation_id": p.conversation_id,
            "platform_key": p.platform_key,
            "account_identifier": p.account_identifier,
            "disclosed_names": json.loads(p.disclosed_names_json or "[]"),
            "contact_identifiers": json.loads(p.contact_identifiers_json or "[]"),
            "payment_identifiers": json.loads(p.payment_identifiers_json or "[]"),
            "associated_websites": json.loads(p.associated_websites_json or "[]"),
            "related_test_accounts": json.loads(p.related_test_accounts_json or "[]"),
            "possible_fraud_category": p.possible_fraud_category,
            "key_findings": json.loads(p.key_findings_json or "[]"),
            "cross_platform_matches": json.loads(p.cross_platform_matches_json or "[]"),
            "contradictions": json.loads(p.contradictions_json or "[]"),
            "evidence_refs": json.loads(p.evidence_refs_json or "[]"),
            "verification_status": p.verification_status,
            "risk_indicator": p.risk_indicator,
            "notes": p.notes,
            "is_demo": p.is_demo,
            "updated_at": p.updated_at.isoformat(),
        }
        for p in q.order_by(desc(SuspectProfile.updated_at)).all()
    ]


@router.patch("/profiles/{profile_id}")
def update_profile_status(
    profile_id: str,
    payload: ReviewDecisionRequest,
    user: User = Depends(require_roles("admin", "investigator")),
    db: Session = Depends(get_db),
):
    allowed = {"unverified_lead", "under_review", "investigator_verified", "dismissed"}
    mapping = {"verified": "investigator_verified", "rejected": "dismissed", "needs_review": "under_review"}
    target = mapping.get(payload.status, payload.status)
    if target not in allowed:
        raise HTTPException(status_code=400, detail=f"Invalid profile status. Allowed: {sorted(allowed)}")
    p = db.get(SuspectProfile, profile_id)
    if not p:
        raise HTTPException(status_code=404, detail="Profile not found")
    p.verification_status = target
    if payload.notes:
        p.notes = payload.notes
    log_audit(db, action="suspect_profile_reviewed", entity_type="suspect_profile", entity_id=p.id, case_id=p.case_id, details={"status": target}, user=user)
    db.commit()
    return {"ok": True, "id": p.id, "verification_status": p.verification_status}


# ---- Investigator Approvals Queue ----

@router.get("/approvals")
def list_approvals(status_filter: str = "pending", _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(InvestigatorApproval)
    if status_filter and status_filter != "all":
        q = q.filter(InvestigatorApproval.status == status_filter)
    return [
        {
            "id": a.id,
            "case_id": a.case_id,
            "approval_type": a.approval_type,
            "target_type": a.target_type,
            "target_id": a.target_id,
            "summary": a.summary,
            "status": a.status,
            "requested_by": a.requested_by,
            "decided_by": a.decided_by,
            "decision_notes": a.decision_notes,
            "created_at": a.created_at.isoformat(),
            "decided_at": a.decided_at.isoformat() if a.decided_at else None,
        }
        for a in q.order_by(desc(InvestigatorApproval.created_at)).all()
    ]


@router.post("/approvals/{approval_id}/decide")
def decide_approval(
    approval_id: str,
    payload: ReviewDecisionRequest,
    user: User = Depends(require_roles("admin", "investigator")),
    db: Session = Depends(get_db),
):
    if payload.status not in ("approved", "rejected"):
        raise HTTPException(status_code=400, detail="Decision must be 'approved' or 'rejected'")
    a = db.get(InvestigatorApproval, approval_id)
    if not a:
        raise HTTPException(status_code=404, detail="Approval record not found")
    a.status = payload.status
    a.decided_by = user.full_name
    a.decision_notes = payload.notes
    a.decided_at = utcnow()
    if a.approval_type == "case_engagement" and a.target_type == "case" and payload.status == "approved":
        c = db.get(Case, a.target_id)
        if c:
            c.status = "active"
            c.authorized_by = user.full_name
            c.authorized_at = utcnow()
    log_audit(db, action="approval_decided", entity_type="investigator_approval", entity_id=a.id, case_id=a.case_id, details={"decision": payload.status, "type": a.approval_type}, user=user)
    db.commit()
    return {"ok": True, "id": a.id, "status": a.status}
