from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy.orm import Session

from ..models import Conversation, ExtractedIdentifier, FraudFinding, Message

PATTERN_RULES: dict[str, dict[str, Any]] = {
    "investment_fraud": {
        "title": "Online Investment / Crypto Trading Scheme",
        "keywords": [
            r"\b(guaranteed|assured|daily|weekly)\s+(returns?|profit|roi|income)\b",
            r"\b(crypto|forex|stock tip|vip trading|sebi|demat|portfolio|double your money|300%|200%|150%|10x)\b",
            r"\b(trading platform|institutional account|signal group|profit withdrawal)\b",
        ],
    },
    "fake_employment": {
        "title": "Fake Employment / Recruitment Fee Scheme",
        "keywords": [
            r"\b(job offer|work from home|hr team|hiring|selected for|shortlisted|joining fee|registration fee)\b",
            r"\b(laptop deposit|security deposit|interview slot|offer letter|salary|part[- ]time job)\b",
            r"\b(data entry|amazon hr|tcs|infosys|google hr|flipkart hr)\b",
        ],
    },
    "task_fraud": {
        "title": "Task-Based Prepaid Fraud Pattern",
        "keywords": [
            r"\b(like and subscribe|rate\s+\d+\s*star|google review|youtube task|telegram task|prepaid task)\b",
            r"\b(complete task|merchant task|commission|per task|level\s+\d+|vip task|unlock withdrawal)\b",
            r"\b(rs\.?\s*\d+\s*per\s*(review|like|video|task))\b",
        ],
    },
    "fraudulent_ecommerce": {
        "title": "Fraudulent E-Commerce / Advance-Payment Listing",
        "keywords": [
            r"\b(clearance sale|huge discount|90%\s*off|80%\s*off|70%\s*off|prepaid only|no cod|no cash on delivery)\b",
            r"\b(dispatch|tracking number|courier fee|customs fee|wholesale lot|iphone|macbook|ps5)\b",
            r"\b(advance payment|token amount|booking amount|direct upi)\b",
        ],
    },
    "customer_care_impersonation": {
        "title": "Customer-Care / Support Impersonation",
        "keywords": [
            r"\b(customer care|helpline|support desk|refund department|kyc update|account blocked|suspended)\b",
            r"\b(anydesk|teamviewer|rustdesk|quicksupport|remote access|screen share)\b",
            r"\b(refund link|verification charge|claim refund|unblock account)\b",
        ],
    },
    "loan_financial_fraud": {
        "title": "Instant Loan / Financial-Service Fraud",
        "keywords": [
            r"\b(instant loan|pre[- ]approved loan|no cibil|zero collateral|processing fee|disbursement|noc fee)\b",
            r"\b(gst charge|insurance fee|mudra loan|personal loan|interest rate\s+\d+%)\b",
            r"\b(sanction letter|loan approved|emi holiday)\b",
        ],
    },
}

PAYMENT_REQUEST_RE = re.compile(
    r"(pay|transfer|send|deposit|upi|rs\.?|inr|₹|fee|charge|token|booking|advance|wallet|usdt)[^.\n]{0,80}",
    re.IGNORECASE,
)


def analyze_conversation_behavior(db: Session, conv: Conversation) -> list[FraudFinding]:
    inbound_msgs: list[Message] = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id, Message.direction == "inbound")
        .order_by(Message.timestamp.asc())
        .all()
    )
    if not inbound_msgs:
        return []

    full_text = "\n".join(m.content for m in inbound_msgs)
    findings_out: list[FraudFinding] = []

    # Detect payment requests across messages
    payment_requests = []
    for m in inbound_msgs:
        for pm in PAYMENT_REQUEST_RE.finditer(m.content):
            snippet = pm.group(0).strip()
            if re.search(r"(\d{2,}|upi|@|fee|deposit|advance|transfer|usdt|token|rs|inr|₹)", snippet, re.IGNORECASE):
                payment_requests.append({"message_id": m.id, "excerpt": snippet[:160]})

    # Detect claim changes (e.g. multiple distinct names/locations/orgs claimed inside the same conversation)
    claim_changes = []
    for c_type in ("name_alias", "geo_claim", "organisation"):
        items = (
            db.query(ExtractedIdentifier)
            .filter(ExtractedIdentifier.conversation_id == conv.id, ExtractedIdentifier.id_type == c_type)
            .all()
        )
        distinct_vals = list({i.normalized_value: i.value for i in items}.values())
        if len(distinct_vals) > 1:
            claim_changes.append(
                f"Multiple distinct {c_type.replace('_', ' ')} claims observed: {', '.join(distinct_vals)}"
            )

    # Detect repeated urgency / pressure narratives
    repeated_narratives = []
    urgency_hits = [m.id for m in inbound_msgs if re.search(r"\b(urgent|hurry|limited slot|last chance|expires|today only|immediately|fast)\b", m.content, re.IGNORECASE)]
    if len(urgency_hits) >= 2:
        repeated_narratives.append(f"Repeated urgency/scarcity framing observed across {len(urgency_hits)} messages.")
    off_platform_hits = [m.id for m in inbound_msgs if re.search(r"\b(telegram|whatsapp|t\.me|wa\.me|dm me|call me)\b", m.content, re.IGNORECASE)]
    if off_platform_hits:
        repeated_narratives.append(f"Off-platform contact steering observed in {len(off_platform_hits)} message(s).")
    if re.search(r"\b(guaranteed|assured|100%|zero risk|no risk)\b", full_text, re.IGNORECASE):
        repeated_narratives.append("Unusually high certainty/zero-risk promises detected.")

    for category, rule in PATTERN_RULES.items():
        matched_indicators: list[str] = []
        supporting_ids: set[str] = set()
        for pat in rule["keywords"]:
            rx = re.compile(pat, re.IGNORECASE)
            for m in inbound_msgs:
                found = rx.findall(m.content)
                if found:
                    supporting_ids.add(m.id)
                    matched_indicators.append(f"Pattern '{pat}' matched in message {m.id[:8]}")

        if not matched_indicators:
            continue

        # Confidence indicator (explicitly NOT proof)
        score = min(0.95, 0.35 + 0.14 * len(set(matched_indicators)) + (0.12 if payment_requests else 0.0))
        if score < 0.45:
            continue

        existing = (
            db.query(FraudFinding)
            .filter(
                FraudFinding.conversation_id == conv.id,
                FraudFinding.pattern_category == category,
            )
            .first()
        )
        explanation = (
            f"Automated behavioural analysis flagged {len(set(matched_indicators))} indicator(s) consistent with "
            f"'{rule['title']}' across {len(supporting_ids)} message(s). "
            "This classification is an investigative lead subject to human verification — not legal proof."
        )
        if existing:
            existing.confidence = round(score, 2)
            existing.indicators_json = json.dumps(sorted(set(matched_indicators))[:12])
            existing.repeated_narratives_json = json.dumps(repeated_narratives)
            existing.payment_requests_json = json.dumps(payment_requests[:8])
            existing.claim_changes_json = json.dumps(claim_changes)
            existing.supporting_message_ids_json = json.dumps(sorted(supporting_ids))
            existing.explanation = explanation
            db.flush()
            findings_out.append(existing)
        else:
            rec = FraudFinding(
                case_id=conv.case_id,
                conversation_id=conv.id,
                pattern_category=category,
                title=rule["title"],
                confidence=round(score, 2),
                indicators_json=json.dumps(sorted(set(matched_indicators))[:12]),
                repeated_narratives_json=json.dumps(repeated_narratives),
                payment_requests_json=json.dumps(payment_requests[:8]),
                claim_changes_json=json.dumps(claim_changes),
                supporting_message_ids_json=json.dumps(sorted(supporting_ids)),
                explanation=explanation,
                verification_status="ai_suggested",
                is_demo=conv.is_demo,
            )
            db.add(rec)
            db.flush()
            findings_out.append(rec)

    return findings_out
