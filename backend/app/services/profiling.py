from __future__ import annotations

import json

from sqlalchemy.orm import Session

from ..models import (
    AccountRelationship,
    Conversation,
    EvidenceRecord,
    ExtractedIdentifier,
    FraudFinding,
    Message,
    SuspectProfile,
)


def refresh_suspect_profile(db: Session, conv: Conversation) -> SuspectProfile:
    idents = (
        db.query(ExtractedIdentifier)
        .filter(
            ExtractedIdentifier.conversation_id == conv.id,
            ExtractedIdentifier.verification_status != "rejected",
        )
        .all()
    )
    findings = (
        db.query(FraudFinding)
        .filter(
            FraudFinding.conversation_id == conv.id,
            FraudFinding.verification_status != "rejected",
        )
        .order_by(FraudFinding.confidence.desc())
        .all()
    )
    rels = (
        db.query(AccountRelationship)
        .filter(
            (AccountRelationship.source_conversation_id == conv.id)
            | (AccountRelationship.target_conversation_id == conv.id)
        )
        .all()
    )
    msg_ids = [m.id for m in db.query(Message.id).filter(Message.conversation_id == conv.id).all()]
    ev_refs = [
        e.evidence_ref
        for e in db.query(EvidenceRecord)
        .filter(EvidenceRecord.case_id == conv.case_id, EvidenceRecord.source_id.in_(msg_ids))
        .all()
    ] if msg_ids else []

    names = sorted({i.value for i in idents if i.id_type == "name_alias"})
    contacts = sorted({
        f"{i.id_type}: {i.value}"
        for i in idents
        if i.id_type in ("phone", "email", "whatsapp_id", "telegram_id", "username")
    })
    payments = sorted({i.value for i in idents if i.id_type in ("upi_id", "payment_id")})
    websites = sorted({i.value for i in idents if i.id_type in ("url", "domain", "profile_url")})

    related_accounts = []
    cross_matches = []
    contradictions = []
    for r in rels:
        other_id = r.target_conversation_id if r.source_conversation_id == conv.id else r.source_conversation_id
        other_conv = db.get(Conversation, other_id)
        other_label = (
            f"{other_conv.counterparty_handle} ({other_conv.platform.display_name if other_conv.platform else 'unknown'})"
            if other_conv
            else other_id[:8]
        )
        related_accounts.append(other_label)
        if r.match_type == "conflict":
            contradictions.append(f"{other_label}: {r.shared_value}")
        else:
            cross_matches.append(
                f"[{r.match_type.replace('_', ' ')} | {r.review_status}] {other_label} via {r.shared_id_type}: {r.shared_value}"
            )

    for f in findings:
        for ch in json.loads(f.claim_changes_json or "[]"):
            contradictions.append(ch)

    key_findings = []
    if findings:
        key_findings.append(f"Primary pattern lead: {findings[0].title} ({int(findings[0].confidence * 100)}% indicator)")
    if payments:
        key_findings.append(f"{len(payments)} payment identifier(s) disclosed in conversation.")
    if websites:
        key_findings.append(f"{len(websites)} external website/domain reference(s) recorded.")
    if any(r.match_type == "exact_match" for r in rels):
        key_findings.append("Exact identifier overlap detected with another conversation (lead only).")

    risk = "low"
    if findings and findings[0].confidence >= 0.72 and payments:
        risk = "high"
    elif findings or payments or any(r.match_type == "exact_match" for r in rels):
        risk = "medium"

    profile = db.query(SuspectProfile).filter(SuspectProfile.conversation_id == conv.id).first()
    platform_key = conv.platform.platform_key if conv.platform else ""
    primary_cat = findings[0].pattern_category if findings else "unclassified"

    if not profile:
        profile = SuspectProfile(
            case_id=conv.case_id,
            conversation_id=conv.id,
            platform_key=platform_key,
            account_identifier=conv.counterparty_handle,
            is_demo=conv.is_demo,
        )
        db.add(profile)

    profile.platform_key = platform_key
    profile.account_identifier = conv.counterparty_handle
    profile.disclosed_names_json = json.dumps(names)
    profile.contact_identifiers_json = json.dumps(contacts)
    profile.payment_identifiers_json = json.dumps(payments)
    profile.associated_websites_json = json.dumps(websites)
    profile.related_test_accounts_json = json.dumps(sorted(set(related_accounts)))
    profile.possible_fraud_category = primary_cat
    profile.key_findings_json = json.dumps(key_findings)
    profile.cross_platform_matches_json = json.dumps(cross_matches)
    profile.contradictions_json = json.dumps(sorted(set(contradictions)))
    profile.evidence_refs_json = json.dumps(sorted(set(ev_refs)))
    profile.risk_indicator = risk
    db.flush()
    return profile
