from __future__ import annotations

import re
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from ..models import Conversation, ExtractedIdentifier, Message

# Common UPI PSP handles (India + test sandbox handles)
UPI_HANDLES = {
    "ybl", "ibl", "axl", "okaxis", "okhdfcbank", "okicici", "oksbi", "paytm",
    "upi", "apl", "abfspay", "fbl", "federal", "indus", "kotak", "pnb", "sbi",
    "barodampay", "cbin", "dbs", "hdfc", "hsbc", "icici", "jupiteraxis", "pingpay",
    "postbank", "rbl", "sliceaxis", "tapicici", "waaxis", "wahdfcbank", "wasbi",
    "testupi", "mockbank", "sandboxupi", "demopay",
}

PHONE_RE = re.compile(r"(?<!\w)(?:\+?91[\s\-]?)?([6-9]\d{4}[\s\-]?\d{5})(?!\w)")
INTL_PHONE_RE = re.compile(r"(?<!\w)(\+\d{1,3}[\s\-]?\d{3,4}[\s\-]?\d{3,4}[\s\-]?\d{2,4})(?!\w)")
EMAIL_RE = re.compile(r"\b([A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,12})\b")
UPI_RE = re.compile(r"\b([A-Za-z0-9.\-_]{2,48}@[A-Za-z]{2,20})\b")
URL_RE = re.compile(r"(https?://[^\s<>\"')]+)")
BARE_DOMAIN_RE = re.compile(
    r"\b([a-zA-Z0-9](?:[a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?\.(?:com|in|net|org|co|io|biz|info|xyz|shop|store|site|online|vip|top|app|me|uk|us|cc|link|ly|live|pro|click))\b",
    re.IGNORECASE,
)
TG_HANDLE_RE = re.compile(r"(?:telegram|tg|t\.me/)[\s:@\-]*([A-Za-z][A-Za-z0-9_]{3,31})", re.IGNORECASE)
WA_REF_RE = re.compile(r"(?:whatsapp|wa\.me/|wa)[\s:@\-]*(\+?\d{10,13})", re.IGNORECASE)
AT_HANDLE_RE = re.compile(r"(?<![A-Za-z0-9._%+\-])@([A-Za-z][A-Za-z0-9._]{2,29})\b")
NAME_CLAIM_RE = re.compile(
    r"\b(?:my name is|i am|this is|call me|speaking to|i'm|name:|contact)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})\b"
)
GEO_CLAIM_RE = re.compile(
    r"\b(?:i am from|i'm from|based in|located in|office in|branch in|operating from|city is|headquarters in)\s+([A-Z][A-Za-z\s]{2,32}?)(?:[.,!?\n]|(?:\s+(?:and|but|so|we|our|you|please))|$)",
    re.IGNORECASE,
)
ORG_CLAIM_RE = re.compile(
    r"\b([A-Z][A-Za-z0-9&\-]{2,}(?:\s+[A-Z][A-Za-z0-9&\-]{2,}){0,3}\s+(?:Pvt\.?\s*Ltd\.?|LLP|Limited|Technologies|Trading|Finance|Investments|Capital|Enterprises|Solutions|Mart|Electronics|Wholesale|Logistics|Consultancy|Services|Global|Group|Bank))\b"
)
BANK_IFSC_RE = re.compile(r"\b([A-Z]{4}0[A-Z0-9]{6})\b")
SOCIAL_URL_PATTERNS = {
    "t.me": "telegram_id",
    "telegram.me": "telegram_id",
    "wa.me": "whatsapp_id",
    "instagram.com": "profile_url",
    "facebook.com": "profile_url",
    "fb.com": "profile_url",
    "x.com": "profile_url",
    "twitter.com": "profile_url",
}
COMMON_FALSE_NAMES = {
    "Sir", "Madam", "Here", "Available", "Online", "Ready", "Calling", "Sending",
    "Waiting", "Looking", "Please", "Thanks", "Thank", "Hello", "Team", "Admin",
    "Support", "Manager", "Executive", "Department", "Official", "Interested",
}


def _normalize_phone(raw: str) -> str:
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 10:
        return f"+91{digits}"
    if len(digits) == 12 and digits.startswith("91"):
        return f"+{digits}"
    return f"+{digits}" if digits else raw.strip()


def _normalize_value(id_type: str, raw: str) -> str:
    v = raw.strip().rstrip(".,;:!?)")
    if id_type in ("phone", "whatsapp_id"):
        return _normalize_phone(v)
    if id_type in ("email", "upi_id", "domain", "username", "telegram_id"):
        return v.lower().lstrip("@")
    if id_type in ("url", "profile_url"):
        return v.lower().rstrip("/")
    return re.sub(r"\s+", " ", v).lower()


def extract_entities_from_text(text: str) -> list[dict]:
    """Pure deterministic + NLP-heuristic entity extraction returning structured findings."""
    findings: list[dict] = []
    seen_keys: set[tuple[str, str]] = set()

    def add(
        id_type: str,
        value: str,
        classification: str,
        confidence: float,
        explanation: str,
        excerpt: str,
    ):
        cleaned = value.strip().rstrip(".,;:!?)")
        if not cleaned or len(cleaned) < 2:
            return
        norm = _normalize_value(id_type, cleaned)
        key = (id_type, norm)
        if key in seen_keys:
            return
        seen_keys.add(key)
        findings.append({
            "id_type": id_type,
            "value": cleaned,
            "normalized_value": norm,
            "classification": classification,
            "confidence": round(confidence, 2),
            "explanation": explanation,
            "source_excerpt": excerpt[:220],
        })

    excerpt = text.strip()[:220]

    # 1. URLs & Social Profile URLs & Domains
    for m in URL_RE.finditer(text):
        url = m.group(1).rstrip(".,;:!?)")
        parsed = urlparse(url)
        host = parsed.netloc.lower().replace("www.", "")
        matched_social = next((k for k in SOCIAL_URL_PATTERNS if host == k or host.endswith("." + k)), None)
        if matched_social:
            s_type = SOCIAL_URL_PATTERNS[matched_social]
            add(
                s_type,
                url,
                "directly_observed",
                0.96,
                f"Direct {s_type.replace('_', ' ')} hyperlink observed in message text.",
                excerpt,
            )
            if s_type == "telegram_id" and parsed.path.strip("/"):
                add(
                    "telegram_id",
                    parsed.path.strip("/").split("/")[0],
                    "directly_observed",
                    0.94,
                    "Telegram handle derived directly from t.me URL path.",
                    excerpt,
                )
        else:
            add("url", url, "directly_observed", 0.98, "Full HTTP/HTTPS URL directly observed in message.", excerpt)
        if host and "." in host:
            add("domain", host, "directly_observed", 0.97, "Hostname/domain parsed directly from URL in message.", excerpt)

    # 2. Bare domains
    for m in BARE_DOMAIN_RE.finditer(text):
        dom = m.group(1).lower()
        # Avoid matching email domain parts if already inside email
        start, end = m.span(1)
        if start > 0 and text[start - 1] == "@":
            continue
        add("domain", dom, "directly_observed", 0.87, "Domain name pattern detected directly in message text.", excerpt)

    # 3. Emails (before UPI so email isn't confused)
    email_spans = []
    for m in EMAIL_RE.finditer(text):
        em = m.group(1)
        email_spans.append(m.span(1))
        add("email", em, "directly_observed", 0.97, "Email address matching RFC pattern directly observed in message.", excerpt)

    # 4. UPI IDs
    for m in UPI_RE.finditer(text):
        candidate = m.group(1)
        handle = candidate.split("@", 1)[1].lower()
        if any(m.start(1) >= s and m.end(1) <= e for s, e in email_spans):
            continue
        if handle in UPI_HANDLES or ("pay" in handle or "upi" in handle or "bank" in handle):
            add(
                "upi_id",
                candidate,
                "directly_observed",
                0.93,
                f"Payment VPA/UPI identifier ending in '@{handle}' directly observed in message.",
                excerpt,
            )

    # 5. IFSC / Bank payment refs
    for m in BANK_IFSC_RE.finditer(text):
        add(
            "payment_id",
            m.group(1),
            "directly_observed",
            0.91,
            "Indian bank IFSC code pattern directly observed in message.",
            excerpt,
        )

    # 6. WhatsApp references
    for m in WA_REF_RE.finditer(text):
        add(
            "whatsapp_id",
            m.group(1),
            "directly_observed",
            0.92,
            "Phone/ID explicitly referenced alongside WhatsApp in message text.",
            excerpt,
        )

    # 7. Phone numbers (India 10-digit + international)
    for m in PHONE_RE.finditer(text):
        add("phone", m.group(0), "directly_observed", 0.92, "10-digit mobile number pattern directly observed.", excerpt)
    for m in INTL_PHONE_RE.finditer(text):
        add("phone", m.group(1), "directly_observed", 0.89, "International phone number format directly observed.", excerpt)

    # 8. Telegram explicit handles
    for m in TG_HANDLE_RE.finditer(text):
        h = m.group(1)
        if h.lower() not in {"channel", "group", "account", "link", "number", "support", "app", "bot", "chat", "message"}:
            add(
                "telegram_id",
                f"@{h}",
                "directly_observed",
                0.90,
                "Handle explicitly referenced as a Telegram identifier.",
                excerpt,
            )

    # 9. Generic @handles
    for m in AT_HANDLE_RE.finditer(text):
        h = m.group(1)
        add(
            "username",
            f"@{h}",
            "directly_observed",
            0.84,
            "Social media / messaging @handle directly observed in message.",
            excerpt,
        )

    # 10. Voluntarily disclosed names / aliases (UNVERIFIED CLAIM!)
    for m in NAME_CLAIM_RE.finditer(text):
        name = m.group(1).strip()
        first_word = name.split()[0]
        if first_word not in COMMON_FALSE_NAMES and len(name) >= 3:
            add(
                "name_alias",
                name,
                "unverified_claim",
                0.68,
                "Self-disclosed name/alias extracted from conversational claim — MUST be treated as unverified.",
                excerpt,
            )

    # 11. Voluntarily disclosed geographical claims (UNVERIFIED CLAIM!)
    for m in GEO_CLAIM_RE.finditer(text):
        geo = m.group(1).strip().title()
        if 3 <= len(geo) <= 35:
            add(
                "geo_claim",
                geo,
                "unverified_claim",
                0.62,
                "Voluntarily disclosed location claim. Location claims are easily spoofed and unverified.",
                excerpt,
            )

    # 12. Organisation claims (AI inference / unverified claim)
    for m in ORG_CLAIM_RE.finditer(text):
        org = m.group(1).strip()
        add(
            "organisation",
            org,
            "unverified_claim",
            0.66,
            "Organisation or company name referenced in conversation; corporate affiliation is unverified.",
            excerpt,
        )

    # 13. AI inference: possible obfuscated contact / off-platform migration cue
    if re.search(r"\b(switch to|move to|dm me on|message me on|call me on)\b", text, re.IGNORECASE) and not (
        re.search(r"telegram|whatsapp", text, re.IGNORECASE)
    ):
        add(
            "other",
            "Off-platform migration cue",
            "ai_inference",
            0.71,
            "Conversational pattern suggests attempt to shift communication to another channel.",
            excerpt,
        )

    return findings


def extract_and_store_for_message(db: Session, conv: Conversation, msg: Message) -> list[ExtractedIdentifier]:
    if msg.sender_type not in ("external_subject",):
        return []
    raw_items = extract_entities_from_text(msg.content)
    created: list[ExtractedIdentifier] = []
    platform_key = conv.platform.platform_key if conv.platform else ""

    for item in raw_items:
        existing = (
            db.query(ExtractedIdentifier)
            .filter(
                ExtractedIdentifier.conversation_id == conv.id,
                ExtractedIdentifier.id_type == item["id_type"],
                ExtractedIdentifier.normalized_value == item["normalized_value"],
            )
            .first()
        )
        if existing:
            continue
        ver_status = "observed" if item["classification"] == "directly_observed" else "ai_suggested"
        rec = ExtractedIdentifier(
            case_id=conv.case_id,
            conversation_id=conv.id,
            message_id=msg.id,
            platform_key=platform_key,
            id_type=item["id_type"],
            value=item["value"],
            normalized_value=item["normalized_value"],
            classification=item["classification"],
            confidence=item["confidence"],
            explanation=item["explanation"],
            source_excerpt=item["source_excerpt"],
            verification_status=ver_status,
            is_demo=msg.is_demo,
        )
        db.add(rec)
        db.flush()
        created.append(rec)
    return created
