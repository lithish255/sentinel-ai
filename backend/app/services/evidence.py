from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path
from typing import Any, Optional

from sqlalchemy.orm import Session

from ..config import EVIDENCE_DIR
from ..models import EvidenceRecord, Message, utcnow
from .audit import log_audit


def canonical_sha256(payload: dict[str, Any] | str) -> str:
    if isinstance(payload, str):
        raw = payload.encode("utf-8")
    else:
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def preserve_evidence(
    db: Session,
    case_id: str,
    source_type: str,
    source_id: str,
    platform_key: str,
    title: str,
    original_payload: dict[str, Any],
    ai_summary: str = "",
    preserved_by: str = "system",
    is_demo: bool = False,
) -> EvidenceRecord:
    existing = (
        db.query(EvidenceRecord)
        .filter(
            EvidenceRecord.case_id == case_id,
            EvidenceRecord.source_type == source_type,
            EvidenceRecord.source_id == source_id,
        )
        .first()
    )
    if existing:
        if ai_summary and existing.ai_summary != ai_summary:
            # Keep original_payload_json strictly immutable; only AI summary annotation updates separately
            existing.ai_summary = ai_summary
            db.flush()
        return existing

    canonical_json = json.dumps(original_payload, sort_keys=True, separators=(",", ":"), default=str)
    digest = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()
    ev_ref = f"EVD-{uuid.uuid4().hex[:8].upper()}"

    storage_file = EVIDENCE_DIR / f"{ev_ref}.json"
    storage_file.write_text(canonical_json, encoding="utf-8")

    record = EvidenceRecord(
        evidence_ref=ev_ref,
        case_id=case_id,
        source_type=source_type,
        source_id=source_id,
        platform_key=platform_key,
        title=title[:220],
        original_payload_json=canonical_json,
        ai_summary=ai_summary,
        sha256_hash=digest,
        storage_path=str(storage_file),
        verification_status="verified_intact",
        last_verified_at=utcnow(),
        preserved_by=preserved_by,
        is_locked=True,
        is_demo=is_demo,
    )
    db.add(record)
    db.flush()
    log_audit(
        db,
        action="evidence_preserved",
        entity_type="evidence_record",
        entity_id=record.id,
        case_id=case_id,
        details={"evidence_ref": ev_ref, "source_type": source_type, "sha256": digest},
        actor_name=preserved_by,
    )
    return record


def preserve_message_evidence(
    db: Session,
    case_id: str,
    platform_key: str,
    msg: Message,
    ai_summary: str = "",
    preserved_by: str = "system",
) -> EvidenceRecord:
    payload = {
        "message_id": msg.id,
        "conversation_id": msg.conversation_id,
        "external_message_id": msg.external_message_id,
        "platform": platform_key,
        "direction": msg.direction,
        "sender_type": msg.sender_type,
        "sender_handle": msg.sender_handle,
        "content": msg.content,
        "attachments": json.loads(msg.attachments_json or "[]"),
        "timestamp": msg.timestamp.isoformat() if msg.timestamp else "",
        "content_hash": msg.content_hash,
    }
    return preserve_evidence(
        db=db,
        case_id=case_id,
        source_type="message",
        source_id=msg.id,
        platform_key=platform_key,
        title=f"{platform_key.upper()} {msg.direction} message from {msg.sender_handle or msg.sender_type}",
        original_payload=payload,
        ai_summary=ai_summary,
        preserved_by=preserved_by,
        is_demo=msg.is_demo,
    )


def verify_evidence_integrity(db: Session, record: EvidenceRecord, actor_name: str = "system") -> dict[str, Any]:
    db_hash = hashlib.sha256(record.original_payload_json.encode("utf-8")).hexdigest()
    file_ok = True
    file_digest = ""
    if record.storage_path:
        p = Path(record.storage_path)
        if p.exists():
            file_digest = hashlib.sha256(p.read_text(encoding="utf-8").encode("utf-8")).hexdigest()
            file_ok = file_digest == record.sha256_hash
        else:
            file_ok = False
    db_ok = db_hash == record.sha256_hash
    intact = db_ok and file_ok

    record.verification_status = "verified_intact" if intact else "tampered"
    record.last_verified_at = utcnow()
    db.flush()

    log_audit(
        db,
        action="evidence_verified",
        entity_type="evidence_record",
        entity_id=record.id,
        case_id=record.case_id,
        details={
            "evidence_ref": record.evidence_ref,
            "stored_hash": record.sha256_hash,
            "db_recomputed_hash": db_hash,
            "file_recomputed_hash": file_digest,
            "intact": intact,
        },
        actor_name=actor_name,
    )
    return {
        "evidence_ref": record.evidence_ref,
        "stored_sha256": record.sha256_hash,
        "db_recomputed_sha256": db_hash,
        "file_recomputed_sha256": file_digest,
        "db_intact": db_ok,
        "file_intact": file_ok,
        "status": record.verification_status,
        "verified_at": record.last_verified_at.isoformat(),
    }


def export_evidence_bundle(db: Session, record: EvidenceRecord, actor_name: str = "investigator") -> dict[str, Any]:
    exported_at = utcnow()
    record.exported_at = exported_at
    db.flush()
    bundle = {
        "evidence_ref": record.evidence_ref,
        "case_id": record.case_id,
        "source_type": record.source_type,
        "platform": record.platform_key,
        "original_record_locked": True,
        "original_payload": json.loads(record.original_payload_json),
        "original_sha256": record.sha256_hash,
        "ai_annotation_separate": record.ai_summary,
        "exported_at_utc": exported_at.isoformat(),
        "exported_by": actor_name,
    }
    bundle_sha256 = canonical_sha256(bundle)
    bundle["bundle_sha256"] = bundle_sha256
    log_audit(
        db,
        action="evidence_exported",
        entity_type="evidence_record",
        entity_id=record.id,
        case_id=record.case_id,
        details={"evidence_ref": record.evidence_ref, "bundle_sha256": bundle_sha256},
        actor_name=actor_name,
    )
    return bundle
