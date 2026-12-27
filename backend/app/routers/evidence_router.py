from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from sqlalchemy import desc
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..config import REPORTS_DIR, settings
from ..database import get_db
from ..models import (
    AuditLog,
    Case,
    EcommerceSite,
    EvidenceRecord,
    InvestigationReport,
    User,
)
from ..services.audit import log_audit
from ..services.ecommerce import analyze_ecommerce_site, submit_site_interaction
from ..services.evidence import export_evidence_bundle, verify_evidence_integrity
from ..services.reports import generate_csv_report, generate_pdf_report, generate_xlsx_report
from ..services.seed import seed_demo_dataset
from ..services.test_sites import APEXKART_HTML, NOVADEALS_HTML

router = APIRouter(prefix="/api", tags=["E-Commerce, Evidence, Reports & Audit"])


class EcommerceCreateRequest(BaseModel):
    case_id: Optional[str] = None
    site_name: str
    url: str
    is_authorized: bool = True
    is_demo: bool = False


class EcommerceInteractRequest(BaseModel):
    interface_index: int = 0
    message_text: str
    sender_label: str = "Authorized Test Buyer"


class ReportGenerateRequest(BaseModel):
    case_id: str
    format: str = "pdf"  # pdf | csv | xlsx
    investigator_remarks: str = ""
    recommended_followup: str = ""


class HashVerifyRequest(BaseModel):
    evidence_id: str
    provided_sha256: str


# ---- E-Commerce Analysis ----

def _serialize_site(s: EcommerceSite) -> dict:
    return {
        "id": s.id,
        "case_id": s.case_id,
        "site_name": s.site_name,
        "url": s.url,
        "layout_type": s.layout_type,
        "is_authorized": s.is_authorized,
        "status": s.status,
        "products": json.loads(s.products_json or "[]"),
        "seller_info": json.loads(s.seller_info_json or "{}"),
        "communication_interfaces": json.loads(s.communication_interfaces_json or "[]"),
        "extracted_contacts": json.loads(s.extracted_contacts_json or "[]"),
        "interactions": json.loads(s.interactions_json or "[]"),
        "snapshot_hash": s.snapshot_hash,
        "analysis_notes": s.analysis_notes,
        "last_scanned_at": s.last_scanned_at.isoformat() if s.last_scanned_at else None,
        "is_demo": s.is_demo,
    }


@router.get("/ecommerce")
def list_ecommerce_sites(case_id: str = "", _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(EcommerceSite)
    if case_id:
        q = q.filter(EcommerceSite.case_id == case_id)
    return [_serialize_site(s) for s in q.order_by(desc(EcommerceSite.created_at)).all()]


@router.post("/ecommerce", status_code=201)
async def add_and_scan_site(
    payload: EcommerceCreateRequest,
    user: User = Depends(require_roles("admin", "investigator")),
    db: Session = Depends(get_db),
):
    if not payload.is_authorized:
        raise HTTPException(status_code=400, detail="Only expressly authorized test URLs may be registered.")
    s = EcommerceSite(
        case_id=payload.case_id or None,
        site_name=payload.site_name.strip(),
        url=payload.url.strip(),
        is_authorized=True,
        is_demo=payload.is_demo,
    )
    db.add(s)
    db.flush()
    override = None
    if "/test-sites/novadeals" in s.url:
        override = NOVADEALS_HTML
    elif "/test-sites/apexkart" in s.url:
        override = APEXKART_HTML
    await analyze_ecommerce_site(db, s, actor_name=user.full_name, html_override=override)
    log_audit(db, action="ecommerce_site_analyzed", entity_type="ecommerce_site", entity_id=s.id, case_id=s.case_id, details={"url": s.url, "layout": s.layout_type}, user=user)
    db.commit()
    return _serialize_site(s)


@router.post("/ecommerce/{site_id}/scan")
async def rescan_site(
    site_id: str,
    user: User = Depends(require_roles("admin", "investigator", "analyst")),
    db: Session = Depends(get_db),
):
    s = db.get(EcommerceSite, site_id)
    if not s:
        raise HTTPException(status_code=404, detail="Site not found")
    override = None
    if "/test-sites/novadeals" in s.url:
        override = NOVADEALS_HTML
    elif "/test-sites/apexkart" in s.url:
        override = APEXKART_HTML
    await analyze_ecommerce_site(db, s, actor_name=user.full_name, html_override=override)
    db.commit()
    return _serialize_site(s)


@router.post("/ecommerce/{site_id}/interact")
async def interact_with_site(
    site_id: str,
    payload: EcommerceInteractRequest,
    user: User = Depends(require_roles("admin", "investigator")),
    db: Session = Depends(get_db),
):
    s = db.get(EcommerceSite, site_id)
    if not s:
        raise HTTPException(status_code=404, detail="Site not found")
    if not s.is_authorized:
        raise HTTPException(status_code=403, detail="Unauthorized website interaction blocked.")
    # Handle internal test-site endpoints directly when running in-process (prevents single-worker self-deadlock)
    interfaces = json.loads(s.communication_interfaces_json or "[]")
    if payload.interface_index < len(interfaces):
        iface = interfaces[payload.interface_index]
        ep = iface.get("endpoint", "")
        if "/test-sites/novadeals/api/chat" in ep or "/test-sites/apexkart/enquiry" in ep:
            from ..services.test_sites import apexkart_enquiry_reply, novadeals_chat_reply
            from ..models import utcnow
            from ..services.evidence import preserve_evidence
            if "novadeals" in ep:
                reply_payload = novadeals_chat_reply(payload.sender_label, payload.message_text)
            else:
                reply_payload = apexkart_enquiry_reply(payload.sender_label, "authorized-test@sentinel.local", payload.message_text)
            interactions = json.loads(s.interactions_json or "[]")
            entry = {
                "timestamp": utcnow().isoformat(),
                "interface_type": iface["type"],
                "interface_label": iface["label"],
                "endpoint": ep,
                "sent_message": payload.message_text,
                "sender_label": payload.sender_label,
                "http_status": 200,
                "response": reply_payload,
                "actor": user.full_name,
            }
            interactions.append(entry)
            s.interactions_json = json.dumps(interactions)
            if s.case_id:
                preserve_evidence(
                    db=db,
                    case_id=s.case_id,
                    source_type="website_interaction",
                    source_id=f"{s.id}:int:{len(interactions)}",
                    platform_key="ecommerce",
                    title=f"Interaction ({iface['type']}): {s.site_name}",
                    original_payload=entry,
                    ai_summary=f"Permitted {iface['type']} interaction on {s.site_name} (HTTP 200).",
                    preserved_by=user.full_name,
                    is_demo=s.is_demo,
                )
            log_audit(db, action="ecommerce_interaction", entity_type="ecommerce_site", entity_id=s.id, case_id=s.case_id, details={"interface": iface["type"]}, user=user)
            db.commit()
            return {"ok": True, "interaction": entry, "site": _serialize_site(s)}

    res = await submit_site_interaction(
        db=db,
        site=s,
        interface_index=payload.interface_index,
        message_text=payload.message_text,
        sender_label=payload.sender_label,
        actor_name=user.full_name,
    )
    db.commit()
    return {**res, "site": _serialize_site(s)}


# ---- Digital Evidence Centre ----

@router.get("/evidence")
def list_evidence(
    case_id: str = "",
    source_type: str = "",
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(EvidenceRecord)
    if case_id:
        q = q.filter(EvidenceRecord.case_id == case_id)
    if source_type:
        q = q.filter(EvidenceRecord.source_type == source_type)
    return [
        {
            "id": e.id,
            "evidence_ref": e.evidence_ref,
            "case_id": e.case_id,
            "source_type": e.source_type,
            "source_id": e.source_id,
            "platform_key": e.platform_key,
            "title": e.title,
            "original_payload": json.loads(e.original_payload_json or "{}"),
            "ai_summary": e.ai_summary,
            "sha256_hash": e.sha256_hash,
            "verification_status": e.verification_status,
            "is_locked": e.is_locked,
            "preserved_by": e.preserved_by,
            "last_verified_at": e.last_verified_at.isoformat() if e.last_verified_at else None,
            "exported_at": e.exported_at.isoformat() if e.exported_at else None,
            "is_demo": e.is_demo,
            "created_at": e.created_at.isoformat(),
        }
        for e in q.order_by(desc(EvidenceRecord.created_at)).all()
    ]


@router.post("/evidence/{evidence_id}/verify")
def verify_evidence(
    evidence_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = db.get(EvidenceRecord, evidence_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Evidence record not found")
    result = verify_evidence_integrity(db, rec, actor_name=user.full_name)
    db.commit()
    return result


@router.get("/evidence/{evidence_id}/export")
def export_evidence(
    evidence_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = db.get(EvidenceRecord, evidence_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Evidence record not found")
    bundle = export_evidence_bundle(db, rec, actor_name=user.full_name)
    db.commit()
    return JSONResponse(
        content=bundle,
        headers={"Content-Disposition": f'attachment; filename="{rec.evidence_ref}_evidence.json"'},
    )


MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB safety limit


@router.post("/evidence/verify-upload")
async def verify_uploaded_file_hash(
    file: UploadFile = File(...),
    expected_sha256: str = "",
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds 10 MB limit.")
    computed = hashlib.sha256(content).hexdigest()
    matched_record = db.query(EvidenceRecord).filter(EvidenceRecord.sha256_hash == computed).first()
    matched_report = db.query(InvestigationReport).filter(InvestigationReport.sha256_hash == computed).first()
    return {
        "filename": file.filename,
        "size_bytes": len(content),
        "computed_sha256": computed,
        "matches_expected": (computed.lower() == expected_sha256.strip().lower()) if expected_sha256.strip() else None,
        "matched_evidence_ref": matched_record.evidence_ref if matched_record else None,
        "matched_report_ref": matched_report.report_ref if matched_report else None,
    }


# ---- Investigation Reports (PDF / CSV / XLSX) ----

@router.get("/reports")
def list_reports(case_id: str = "", _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    q = db.query(InvestigationReport)
    if case_id:
        q = q.filter(InvestigationReport.case_id == case_id)
    return [
        {
            "id": r.id,
            "report_ref": r.report_ref,
            "case_id": r.case_id,
            "title": r.title,
            "format": r.format,
            "file_size_bytes": r.file_size_bytes,
            "sha256_hash": r.sha256_hash,
            "investigator_remarks": r.investigator_remarks,
            "recommended_followup": r.recommended_followup,
            "generated_by": r.generated_by,
            "generated_at": r.generated_at.isoformat(),
        }
        for r in q.order_by(desc(InvestigationReport.generated_at)).all()
    ]


@router.post("/reports/generate", status_code=201)
def generate_report(
    payload: ReportGenerateRequest,
    user: User = Depends(require_roles("admin", "investigator", "analyst")),
    db: Session = Depends(get_db),
):
    case = db.get(Case, payload.case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    fmt = payload.format.lower()
    if fmt == "pdf":
        r = generate_pdf_report(db, case, user.full_name, payload.investigator_remarks, payload.recommended_followup)
    elif fmt == "csv":
        r = generate_csv_report(db, case, user.full_name, payload.investigator_remarks, payload.recommended_followup)
    elif fmt == "xlsx":
        r = generate_xlsx_report(db, case, user.full_name, payload.investigator_remarks, payload.recommended_followup)
    else:
        raise HTTPException(status_code=400, detail="Unsupported format. Use pdf, csv, or xlsx.")
    db.commit()
    return {
        "id": r.id,
        "report_ref": r.report_ref,
        "case_id": r.case_id,
        "title": r.title,
        "format": r.format,
        "file_size_bytes": r.file_size_bytes,
        "sha256_hash": r.sha256_hash,
        "generated_by": r.generated_by,
        "generated_at": r.generated_at.isoformat(),
    }


@router.get("/reports/{report_id}/download")
def download_report(report_id: str, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = db.get(InvestigationReport, report_id)
    if not r:
        raise HTTPException(status_code=404, detail="Report not found")
    p = Path(r.file_path).resolve()
    if not p.is_relative_to(REPORTS_DIR.resolve()) or not p.exists():
        raise HTTPException(status_code=404, detail="Report file missing or outside approved storage")
    media_types = {
        "pdf": "application/pdf",
        "csv": "text/csv",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }
    return FileResponse(path=str(p), filename=p.name, media_type=media_types.get(r.format, "application/octet-stream"))


# ---- Audit Logs (Hash-Chained) ----

@router.get("/audit-logs")
def list_audit_logs(
    limit: int = 120,
    action: str = "",
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action.ilike(f"%{action}%"))
    rows = q.order_by(desc(AuditLog.created_at), desc(AuditLog.id)).limit(min(limit, 500)).all()
    return [
        {
            "id": a.id,
            "actor_name": a.actor_name,
            "actor_role": a.actor_role,
            "action": a.action,
            "entity_type": a.entity_type,
            "entity_id": a.entity_id,
            "case_id": a.case_id,
            "details": json.loads(a.details_json or "{}"),
            "ip_address": a.ip_address,
            "prev_hash": a.prev_hash,
            "entry_hash": a.entry_hash,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


@router.get("/audit-logs/verify-chain")
def verify_audit_chain(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.query(AuditLog).order_by(AuditLog.created_at.asc(), AuditLog.id.asc()).all()
    expected_prev = "0" * 64
    for r in rows:
        payload = f"{r.prev_hash}|{r.created_at.isoformat()}|{r.actor_user_id}|{r.actor_name}|{r.action}|{r.entity_type}|{r.entity_id}|{r.case_id}|{r.details_json}"
        recomputed = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        if r.prev_hash != expected_prev or r.entry_hash != recomputed:
            return {"intact": False, "broken_at_id": r.id, "checked": len(rows)}
        expected_prev = r.entry_hash
    return {"intact": True, "checked": len(rows), "head_hash": expected_prev}


# ---- Settings & System Status ----

@router.get("/settings/status")
def system_settings(_: User = Depends(get_current_user)):
    return {
        "environment": settings.ENV,
        "database_engine": "PostgreSQL" if settings.DATABASE_URL.startswith("postgresql") else "SQLite (WAL mode — PostgreSQL-ready via DATABASE_URL)",
        "active_llm_mode": settings.active_llm_mode,
        "base_url": settings.BASE_URL,
        "credentials_configured": {
            "telegram_bot_token": bool(settings.TELEGRAM_BOT_TOKEN),
            "whatsapp_cloud_api": bool(settings.WHATSAPP_ACCESS_TOKEN and settings.WHATSAPP_PHONE_NUMBER_ID),
            "meta_messenger": bool(settings.META_PAGE_ACCESS_TOKEN),
            "meta_instagram": bool(settings.META_PAGE_ACCESS_TOKEN and settings.META_INSTAGRAM_ACCOUNT_ID),
            "x_twitter": bool(settings.X_ACCESS_TOKEN and settings.X_BEARER_TOKEN),
            "openai": bool(settings.OPENAI_API_KEY),
            "gemini": bool(settings.GEMINI_API_KEY),
            "anthropic": bool(settings.ANTHROPIC_API_KEY),
        },
        "ethical_guardrails": [
            "Authorized test accounts & consenting participants only",
            "Never request passwords, OTPs, CVVs, or execute payments",
            "Never bypass authentication, CAPTCHAs, or rate limits",
            "Immutable SHA-256 original evidence separated from AI summaries",
            "Human investigator retains override, pause, and termination control",
            "AI outputs labelled as investigative leads — never legal proof",
        ],
    }


@router.post("/settings/seed-demo")
async def trigger_demo_seed(
    user: User = Depends(require_roles("admin", "investigator")),
    db: Session = Depends(get_db),
):
    res = await seed_demo_dataset(db)
    log_audit(db, action="demo_seed_requested", entity_type="system", details=res, user=user)
    db.commit()
    return {"ok": True, **res}
