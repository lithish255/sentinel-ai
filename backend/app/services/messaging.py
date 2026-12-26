from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..models import (
    AIAction,
    Case,
    CaseEvent,
    ConnectedPlatform,
    Conversation,
    InvestigatorApproval,
    Message,
    utcnow,
)
from .ai_engine import generate_adaptive_response, summarize_conversation
from .audit import log_audit
from .behavior import analyze_conversation_behavior
from .connectors.base import InboundMessageEvent
from .connectors.registry import get_connector
from .correlation import run_correlation_engine
from .evidence import preserve_message_evidence
from .extractor import extract_and_store_for_message
from .profiling import refresh_suspect_profile


def compute_message_hash(
    conv_id: str,
    external_message_id: str,
    direction: str,
    sender_type: str,
    sender_handle: str,
    content: str,
    ts_iso: str,
) -> str:
    canonical = json.dumps(
        {
            "conversation_id": conv_id,
            "external_message_id": external_message_id,
            "direction": direction,
            "sender_type": sender_type,
            "sender_handle": sender_handle,
            "content": content,
            "timestamp": ts_iso,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _resolve_default_case(db: Session, is_demo: bool = False) -> Case:
    active = (
        db.query(Case)
        .filter(Case.status.in_(["active", "pending_approval"]))
        .order_by(Case.updated_at.desc())
        .first()
    )
    if active:
        return active
    fallback = db.query(Case).order_by(Case.created_at.desc()).first()
    if fallback:
        return fallback
    c = Case(
        case_ref=f"SNT-INBOX-{uuid.uuid4().hex[:5].upper()}",
        title="Unassigned Inbound Intake Queue",
        description="Auto-created intake case for incoming authorized platform messages awaiting investigator assignment.",
        status="pending_approval",
        priority="medium",
        is_demo=is_demo,
    )
    db.add(c)
    db.flush()
    return c


def get_or_create_conversation(
    db: Session,
    platform: ConnectedPlatform,
    event: InboundMessageEvent,
    case_id: Optional[str] = None,
) -> Conversation:
    conv = (
        db.query(Conversation)
        .filter(
            Conversation.platform_id == platform.id,
            Conversation.external_thread_id == event.external_thread_id,
        )
        .first()
    )
    if conv:
        return conv

    target_case = db.get(Case, case_id) if case_id else None
    if not target_case:
        target_case = _resolve_default_case(db, is_demo=event.is_demo)

    conv = Conversation(
        case_id=target_case.id,
        platform_id=platform.id,
        external_thread_id=event.external_thread_id,
        counterparty_handle=event.sender_handle,
        counterparty_display_name=event.sender_display_name or event.sender_handle,
        mode="ai_supervised",
        approval_status="approved" if target_case.status == "active" else "pending",
        objective=target_case.engagement_objective or "Gather publicly disclosed contact and website details safely.",
        is_demo=event.is_demo or target_case.is_demo,
    )
    db.add(conv)
    db.flush()
    db.add(
        CaseEvent(
            case_id=target_case.id,
            event_type="conversation_started",
            summary=f"New {platform.display_name} conversation opened with {conv.counterparty_handle}.",
            actor="connector:" + platform.platform_key,
        )
    )
    db.flush()
    return conv


def record_message_with_evidence(
    db: Session,
    conv: Conversation,
    direction: str,
    sender_type: str,
    sender_handle: str,
    content: str,
    external_message_id: str = "",
    attachments: Optional[list[dict[str, Any]]] = None,
    raw_payload: Optional[dict[str, Any]] = None,
    is_demo: Optional[bool] = None,
    preserved_by: str = "system",
) -> Message:
    ts = utcnow()
    ext_id = external_message_id or f"msg-{uuid.uuid4().hex[:12]}"
    digest = compute_message_hash(
        conv.id, ext_id, direction, sender_type, sender_handle, content, ts.isoformat()
    )
    msg = Message(
        conversation_id=conv.id,
        external_message_id=ext_id,
        direction=direction,
        sender_type=sender_type,
        sender_handle=sender_handle,
        content=content,
        attachments_json=json.dumps(attachments or []),
        raw_payload_json=json.dumps(raw_payload or {}),
        content_hash=digest,
        is_immutable=True,
        is_demo=conv.is_demo if is_demo is None else is_demo,
        timestamp=ts,
    )
    db.add(msg)
    db.flush()

    platform = conv.platform
    if platform:
        if direction == "inbound":
            platform.messages_received = (platform.messages_received or 0) + 1
        else:
            platform.messages_sent = (platform.messages_sent or 0) + 1
        platform.last_message_at = ts

    all_msgs = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id)
        .order_by(Message.timestamp.asc())
        .all()
    )
    conv.ai_summary = summarize_conversation(conv, all_msgs)
    conv.updated_at = ts

    preserve_message_evidence(
        db=db,
        case_id=conv.case_id,
        platform_key=platform.platform_key if platform else "unknown",
        msg=msg,
        ai_summary=conv.ai_summary,
        preserved_by=preserved_by,
    )
    return msg


async def process_inbound_event(
    db: Session,
    event: InboundMessageEvent,
    case_id: Optional[str] = None,
    auto_reply: bool = True,
    actor_name: str = "webhook_bridge",
) -> dict[str, Any]:
    platform = (
        db.query(ConnectedPlatform)
        .filter(ConnectedPlatform.platform_key == event.platform_key)
        .first()
    )
    if not platform:
        raise ValueError(f"Unknown platform '{event.platform_key}'")

    conv = get_or_create_conversation(db, platform, event, case_id=case_id)
    case = db.get(Case, conv.case_id)

    inbound_msg = record_message_with_evidence(
        db=db,
        conv=conv,
        direction="inbound",
        sender_type="external_subject",
        sender_handle=event.sender_handle,
        content=event.content,
        external_message_id=event.external_message_id,
        attachments=event.attachments,
        raw_payload=event.raw_payload,
        is_demo=event.is_demo,
        preserved_by=actor_name,
    )

    # 1. Automated Entity Extraction (linked to original message)
    extracted = extract_and_store_for_message(db, conv, inbound_msg)
    if extracted:
        db.add(
            AIAction(
                case_id=case.id,
                conversation_id=conv.id,
                action_type="extraction",
                decision_summary=f"Extracted {len(extracted)} digital identifier(s) from inbound message.",
                reasoning=", ".join(f"{e.id_type}={e.value}" for e in extracted[:6]),
                boundary_check="passed",
                supporting_message_id=inbound_msg.id,
                status="executed",
            )
        )

    # 2. Fraud Behaviour Analysis
    findings = analyze_conversation_behavior(db, conv)

    # 3. Cross-Platform Correlation Engine
    rels = run_correlation_engine(db, case_id=case.id)

    # 4. Refresh Suspect Account Profile (lead only)
    profile = refresh_suspect_profile(db, conv)

    # 5. Adaptive AI Response (strictly honoring pause/terminate/takeover/approval boundaries)
    ai_outcome: dict[str, Any] = {"reply": None, "status": "skipped"}
    outbound_msg: Optional[Message] = None

    if auto_reply and conv.mode in ("ai_auto", "ai_supervised") and case.status in ("active", "pending_approval"):
        ai_res = await generate_adaptive_response(db, case, conv, inbound_msg)
        ai_outcome = ai_res
        if ai_res.get("reply") and not ai_res.get("blocked"):
            should_send_now = (
                conv.mode == "ai_auto"
                and conv.approval_status == "approved"
                and case.status == "active"
                and not ai_res.get("escalated")
            )
            if should_send_now:
                connector = get_connector(platform.platform_key)
                send_res = await connector.send_message(conv.external_thread_id, ai_res["reply"]) if connector else None
                outbound_msg = record_message_with_evidence(
                    db=db,
                    conv=conv,
                    direction="outbound",
                    sender_type="ai_agent",
                    sender_handle="Sentinel AI (Supervised)",
                    content=ai_res["reply"],
                    external_message_id=send_res.external_message_id if send_res else "",
                    raw_payload={"delivery_mode": send_res.delivery_mode if send_res else "local", "ok": send_res.ok if send_res else True},
                    is_demo=conv.is_demo,
                    preserved_by="ai_agent",
                )
                conv.ai_turns_used = (conv.ai_turns_used or 0) + 1
                ai_outcome["status"] = "sent"
                db.add(
                    AIAction(
                        case_id=case.id,
                        conversation_id=conv.id,
                        action_type="reply_sent",
                        model_used=ai_res.get("model_used", "local:sentinel-adaptive-nlp-v1"),
                        decision_summary=f"Delivered adaptive reply via {platform.display_name} ({send_res.delivery_mode if send_res else 'local'}).",
                        reasoning=ai_res.get("reasoning", ""),
                        boundary_check="passed",
                        supporting_message_id=outbound_msg.id,
                        status="executed",
                    )
                )
            else:
                ai_outcome["status"] = "pending_approval"
                db.add(
                    InvestigatorApproval(
                        case_id=case.id,
                        approval_type="ai_reply",
                        target_type="ai_action",
                        target_id=ai_res["action_id"],
                        summary=f"Approve AI reply on {platform.display_name} to {conv.counterparty_handle}: \"{ai_res['reply'][:110]}\"",
                        status="pending",
                        requested_by="ai_agent",
                    )
                )
        elif ai_res.get("escalated"):
            ai_outcome["status"] = "escalated"
            db.add(
                InvestigatorApproval(
                    case_id=case.id,
                    approval_type="manual_takeover",
                    target_type="conversation",
                    target_id=conv.id,
                    summary=f"Escalation on {conv.counterparty_handle}: {ai_res.get('reason', 'Human review required')}",
                    status="pending",
                    requested_by="ai_agent",
                )
            )
    elif conv.mode in ("paused", "terminated", "manual_takeover"):
        ai_outcome["status"] = f"held_{conv.mode}"

    log_audit(
        db,
        action="inbound_message_processed",
        entity_type="message",
        entity_id=inbound_msg.id,
        case_id=case.id,
        details={
            "platform": platform.platform_key,
            "sender": event.sender_handle,
            "extracted_count": len(extracted),
            "ai_status": ai_outcome.get("status"),
        },
        actor_name=actor_name,
    )
    db.flush()

    return {
        "case_id": case.id,
        "conversation_id": conv.id,
        "inbound_message_id": inbound_msg.id,
        "outbound_message_id": outbound_msg.id if outbound_msg else None,
        "extracted_count": len(extracted),
        "fraud_findings_count": len(findings),
        "relationships_count": len(rels),
        "suspect_profile_id": profile.id,
        "ai_outcome": ai_outcome,
    }
