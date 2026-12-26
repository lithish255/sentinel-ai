from __future__ import annotations

import json
from collections import defaultdict
from difflib import SequenceMatcher
from typing import Any

from sqlalchemy.orm import Session

from ..models import AccountRelationship, Conversation, ExtractedIdentifier

EXACT_MATCH_TYPES = {
    "phone", "email", "upi_id", "payment_id", "whatsapp_id", "telegram_id", "domain", "url", "profile_url",
}
STRONG_WEIGHTS = {
    "upi_id": 0.88,
    "payment_id": 0.86,
    "phone": 0.82,
    "whatsapp_id": 0.82,
    "email": 0.80,
    "telegram_id": 0.78,
    "domain": 0.74,
    "url": 0.72,
    "profile_url": 0.75,
}
CONFLICT_TYPES = {"name_alias", "geo_claim", "organisation"}


def _upsert_relationship(
    db: Session,
    case_id: str,
    src_conv_id: str,
    tgt_conv_id: str,
    match_type: str,
    shared_id_type: str,
    shared_value: str,
    strength: float,
    explanation: str,
    supporting_msg_ids: list[str],
    is_demo: bool,
) -> AccountRelationship:
    a, b = sorted([src_conv_id, tgt_conv_id])
    existing = (
        db.query(AccountRelationship)
        .filter(
            AccountRelationship.source_conversation_id == a,
            AccountRelationship.target_conversation_id == b,
            AccountRelationship.shared_value == shared_value,
            AccountRelationship.match_type == match_type,
        )
        .first()
    )
    if existing:
        existing.strength_score = round(strength, 2)
        existing.explanation = explanation
        existing.supporting_message_ids_json = json.dumps(sorted(set(supporting_msg_ids)))
        db.flush()
        return existing

    rel = AccountRelationship(
        case_id=case_id,
        source_conversation_id=a,
        target_conversation_id=b,
        match_type=match_type,
        shared_id_type=shared_id_type,
        shared_value=shared_value,
        strength_score=round(strength, 2),
        explanation=explanation,
        supporting_message_ids_json=json.dumps(sorted(set(supporting_msg_ids))),
        caveat_note=(
            "Shared or similar identifiers indicate a possible investigative lead only. "
            "Never conclude two accounts belong to the same individual based solely on one identifier."
        ),
        review_status="pending",
        is_demo=is_demo,
    )
    db.add(rel)
    db.flush()
    return rel


def run_correlation_engine(db: Session, case_id: str | None = None) -> list[AccountRelationship]:
    q = db.query(ExtractedIdentifier)
    if case_id:
        q = q.filter(ExtractedIdentifier.case_id == case_id)
    identifiers: list[ExtractedIdentifier] = q.all()

    by_conv: dict[str, list[ExtractedIdentifier]] = defaultdict(list)
    by_type_val: dict[tuple[str, str], list[ExtractedIdentifier]] = defaultdict(list)
    for ident in identifiers:
        if ident.verification_status == "rejected":
            continue
        by_conv[ident.conversation_id].append(ident)
        by_type_val[(ident.id_type, ident.normalized_value)].append(ident)

    # 1. Exact matches across distinct conversations (and cross-platform)
    results: list[AccountRelationship] = []
    conv_cache: dict[str, Conversation] = {
        c.id: c for c in db.query(Conversation).all()
    }

    for (id_type, norm_val), items in by_type_val.items():
        conv_ids = sorted({i.conversation_id for i in items})
        if len(conv_ids) < 2:
            continue
        if id_type in EXACT_MATCH_TYPES:
            base_strength = STRONG_WEIGHTS.get(id_type, 0.70)
            for idx in range(len(conv_ids)):
                for jdx in range(idx + 1, len(conv_ids)):
                    ca = conv_cache.get(conv_ids[idx])
                    cb = conv_cache.get(conv_ids[jdx])
                    if not ca or not cb:
                        continue
                    pa = ca.platform.display_name if ca.platform else "Unknown"
                    pb = cb.platform.display_name if cb.platform else "Unknown"
                    msg_ids = [i.message_id for i in items if i.conversation_id in (ca.id, cb.id) and i.message_id]
                    cross_bonus = 0.05 if ca.platform_id != cb.platform_id else 0.0
                    expl = (
                        f"Exact {id_type.replace('_', ' ')} match ('{norm_val}') observed in both "
                        f"{ca.counterparty_handle} ({pa}) and {cb.counterparty_handle} ({pb}). "
                        f"Requires investigator review; a single shared identifier does not prove common identity."
                    )
                    rel = _upsert_relationship(
                        db=db,
                        case_id=case_id or ca.case_id,
                        src_conv_id=ca.id,
                        tgt_conv_id=cb.id,
                        match_type="exact_match",
                        shared_id_type=id_type,
                        shared_value=norm_val,
                        strength=min(0.95, base_strength + cross_bonus),
                        explanation=expl,
                        supporting_msg_ids=msg_ids,
                        is_demo=ca.is_demo or cb.is_demo,
                    )
                    results.append(rel)

    # 2. Weak similarities (e.g. similar handles / aliases / domains) — kept strictly separate!
    conv_ids_all = sorted(by_conv.keys())
    for idx in range(len(conv_ids_all)):
        for jdx in range(idx + 1, len(conv_ids_all)):
            ca = conv_cache.get(conv_ids_all[idx])
            cb = conv_cache.get(conv_ids_all[jdx])
            if not ca or not cb:
                continue
            if case_id and ca.case_id != case_id and cb.case_id != case_id:
                continue

            # Compare handles/usernames
            ha = ca.counterparty_handle.lower().lstrip("@")
            hb = cb.counterparty_handle.lower().lstrip("@")
            sim = SequenceMatcher(None, ha, hb).ratio()
            if ha != hb and sim >= 0.65:
                rel = _upsert_relationship(
                    db=db,
                    case_id=case_id or ca.case_id,
                    src_conv_id=ca.id,
                    tgt_conv_id=cb.id,
                    match_type="weak_similarity",
                    shared_id_type="username",
                    shared_value=f"{ha} ~ {hb}",
                    strength=round(sim * 0.55, 2),
                    explanation=(
                        f"Account handle similarity ({int(sim * 100)}%) between '@{ha}' and '@{hb}'. "
                        "Classified separately as a WEAK similarity only."
                    ),
                    supporting_msg_ids=[],
                    is_demo=ca.is_demo or cb.is_demo,
                )
                results.append(rel)

            # Check conflicting claims (different claimed name or geo between exact-linked conversations!)
            has_exact = (
                db.query(AccountRelationship)
                .filter(
                    AccountRelationship.source_conversation_id.in_([ca.id, cb.id]),
                    AccountRelationship.target_conversation_id.in_([ca.id, cb.id]),
                    AccountRelationship.match_type == "exact_match",
                )
                .first()
            )
            if has_exact:
                for c_type in CONFLICT_TYPES:
                    va = {i.normalized_value for i in by_conv[ca.id] if i.id_type == c_type}
                    vb = {i.normalized_value for i in by_conv[cb.id] if i.id_type == c_type}
                    if va and vb and va.isdisjoint(vb):
                        msg_ids = [
                            i.message_id for i in by_conv[ca.id] + by_conv[cb.id]
                            if i.id_type == c_type and i.message_id
                        ]
                        conflict_desc = f"{', '.join(sorted(va))} vs {', '.join(sorted(vb))}"
                        rel = _upsert_relationship(
                            db=db,
                            case_id=case_id or ca.case_id,
                            src_conv_id=ca.id,
                            tgt_conv_id=cb.id,
                            match_type="conflict",
                            shared_id_type=c_type,
                            shared_value=conflict_desc[:280],
                            strength=0.40,
                            explanation=(
                                f"Conflicting {c_type.replace('_', ' ')} claims ({conflict_desc}) between "
                                f"conversations sharing exact identifier '{has_exact.shared_value}'. "
                                "Could indicate alias rotation, shared scam kit, or distinct operators."
                            ),
                            supporting_msg_ids=msg_ids,
                            is_demo=ca.is_demo or cb.is_demo,
                        )
                        results.append(rel)

    return results


def build_correlation_graph(db: Session, case_id: str | None = None) -> dict[str, Any]:
    """Build node-link graph payload for interactive investigator relationship graph."""
    cq = db.query(Conversation)
    rq = db.query(AccountRelationship)
    iq = db.query(ExtractedIdentifier)
    if case_id:
        cq = cq.filter(Conversation.case_id == case_id)
        rq = rq.filter(AccountRelationship.case_id == case_id)
        iq = iq.filter(ExtractedIdentifier.case_id == case_id)

    convs = cq.all()
    rels = rq.all()
    idents = [i for i in iq.all() if i.verification_status != "rejected"]

    nodes: dict[str, dict[str, Any]] = {}
    edges: list[dict[str, Any]] = []

    for c in convs:
        p_key = c.platform.platform_key if c.platform else "unknown"
        p_name = c.platform.display_name if c.platform else "Platform"
        p_node_id = f"plat:{p_key}"
        if p_node_id not in nodes:
            nodes[p_node_id] = {
                "id": p_node_id,
                "label": p_name,
                "node_type": "platform",
                "meta": {"platform_key": p_key},
            }
        c_node_id = f"acct:{c.id}"
        nodes[c_node_id] = {
            "id": c_node_id,
            "label": c.counterparty_handle,
            "node_type": "account",
            "meta": {
                "conversation_id": c.id,
                "platform": p_name,
                "display_name": c.counterparty_display_name,
                "case_id": c.case_id,
            },
        }
        edges.append({
            "id": f"ep:{p_node_id}:{c_node_id}",
            "source": p_node_id,
            "target": c_node_id,
            "edge_type": "platform_account",
            "label": "operates on",
            "review_status": "observed",
        })

    # Add shared identifier nodes (phones, emails, UPI, domains, WA/TG)
    id_to_convs: dict[tuple[str, str], list[ExtractedIdentifier]] = defaultdict(list)
    for ident in idents:
        if ident.id_type in EXACT_MATCH_TYPES:
            id_to_convs[(ident.id_type, ident.normalized_value)].append(ident)

    for (id_type, norm_val), items in id_to_convs.items():
        id_node_id = f"id:{id_type}:{norm_val}"
        n_type = "payment" if id_type in ("upi_id", "payment_id") else (
            "domain" if id_type in ("domain", "url") else (
                "phone" if id_type in ("phone", "whatsapp_id") else (
                    "email" if id_type == "email" else "identifier"
                )
            )
        )
        nodes[id_node_id] = {
            "id": id_node_id,
            "label": norm_val[:28],
            "node_type": n_type,
            "meta": {"id_type": id_type, "value": norm_val, "occurrences": len(items)},
        }
        seen_c = set()
        for it in items:
            if it.conversation_id in seen_c:
                continue
            seen_c.add(it.conversation_id)
            edges.append({
                "id": f"ei:{it.conversation_id}:{id_node_id}",
                "source": f"acct:{it.conversation_id}",
                "target": id_node_id,
                "edge_type": "mentions_identifier",
                "label": id_type.replace("_", " "),
                "review_status": it.verification_status,
            })

    # Direct correlation relationship edges between accounts
    for r in rels:
        if f"acct:{r.source_conversation_id}" in nodes and f"acct:{r.target_conversation_id}" in nodes:
            edges.append({
                "id": f"rel:{r.id}",
                "relationship_id": r.id,
                "source": f"acct:{r.source_conversation_id}",
                "target": f"acct:{r.target_conversation_id}",
                "edge_type": r.match_type,
                "label": f"{r.match_type.replace('_', ' ')}: {r.shared_id_type}",
                "strength": r.strength_score,
                "review_status": r.review_status,
                "explanation": r.explanation,
            })

    return {"nodes": list(nodes.values()), "edges": edges}
