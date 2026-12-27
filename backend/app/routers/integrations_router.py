from __future__ import annotations

import hmac
import json
import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..config import settings
from ..database import get_db
from ..models import ConnectedPlatform, User, utcnow
from ..services.audit import log_audit
from ..services.connectors.registry import (
    get_all_connectors,
    get_connector,
    serialize_capabilities,
    sign_sandbox_payload,
    verify_sandbox_signature,
)
from ..services.messaging import process_inbound_event
from ..services.test_sites import (
    APEXKART_HTML,
    NOVADEALS_HTML,
    apexkart_enquiry_reply,
    novadeals_chat_reply,
)

router = APIRouter(tags=["Platforms, Webhooks & Test Sites"])


class SandboxDispatchRequest(BaseModel):
    platform_key: str  # telegram | whatsapp
    case_id: Optional[str] = None
    sender_handle: str
    sender_display_name: str = ""
    message_text: str
    auto_reply: bool = True
    is_demo: bool = True


def _serialize_platform(p: ConnectedPlatform) -> dict:
    return {
        "id": p.id,
        "platform_key": p.platform_key,
        "display_name": p.display_name,
        "connector_type": p.connector_type,
        "status": p.status,
        "is_live_api": p.is_live_api,
        "webhook_url": p.webhook_url,
        "last_error": p.last_error,
        "permission_notes": p.permission_notes,
        "capabilities": json.loads(p.capabilities_json or "[]"),
        "messages_received": p.messages_received,
        "messages_sent": p.messages_sent,
        "last_checked_at": p.last_checked_at.isoformat() if p.last_checked_at else None,
        "last_message_at": p.last_message_at.isoformat() if p.last_message_at else None,
    }


@router.get("/api/platforms")
def list_platforms(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [_serialize_platform(p) for p in db.query(ConnectedPlatform).order_by(ConnectedPlatform.platform_key).all()]


@router.post("/api/platforms/refresh")
def refresh_platform_health(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for conn in get_all_connectors():
        info = conn.health_check()
        plat = db.query(ConnectedPlatform).filter(ConnectedPlatform.platform_key == conn.platform_key).first()
        if plat:
            plat.connector_type = info["connector_type"]
            plat.status = info["status"]
            plat.is_live_api = info["is_live_api"]
            plat.webhook_url = info["webhook_url"]
            plat.last_error = info["last_error"]
            plat.permission_notes = info["permission_notes"]
            plat.capabilities_json = serialize_capabilities(info["capabilities"])
            plat.last_checked_at = utcnow()
    log_audit(db, action="platforms_health_checked", entity_type="platform", user=user)
    db.commit()
    return [_serialize_platform(p) for p in db.query(ConnectedPlatform).order_by(ConnectedPlatform.platform_key).all()]


# ---- Genuine Webhook Receivers (Telegram, WhatsApp, Messenger, Instagram) ----

MAX_WEBHOOK_BYTES = 256 * 1024  # 256 KB safety cap


def _parse_webhook_json(raw: bytes) -> dict:
    if len(raw) > MAX_WEBHOOK_BYTES:
        raise HTTPException(status_code=413, detail="Webhook payload exceeds 256 KB limit")
    try:
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Root JSON must be an object")
        return data
    except Exception:
        raise HTTPException(status_code=400, detail="Malformed webhook JSON payload")


@router.post("/api/webhooks/telegram")
async def telegram_webhook(request: Request, db: Session = Depends(get_db)):
    raw = await request.body()
    if len(raw) > MAX_WEBHOOK_BYTES:
        raise HTTPException(status_code=413, detail="Webhook payload exceeds 256 KB limit")
    sig = request.headers.get("X-Sentinel-Signature", "")
    tg_secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if settings.TELEGRAM_BOT_TOKEN:
        if not hmac.compare_digest(tg_secret, settings.TELEGRAM_WEBHOOK_SECRET):
            raise HTTPException(status_code=403, detail="Invalid or missing Telegram webhook secret token")
    else:
        if not verify_sandbox_signature(raw, sig):
            raise HTTPException(status_code=403, detail="Invalid HMAC X-Sentinel-Signature for Telegram sandbox webhook")
    payload = _parse_webhook_json(raw)
    conn = get_connector("telegram")
    events = conn.parse_webhook(payload)
    results = []
    for ev in events:
        res = await process_inbound_event(db, ev, case_id=payload.get("case_id"), actor_name="webhook:telegram")
        results.append(res)
    db.commit()
    return {"ok": True, "processed": len(results), "results": results}


@router.get("/api/webhooks/whatsapp")
def whatsapp_verify(
    hub_mode: str = Query("", alias="hub.mode"),
    hub_verify_token: str = Query("", alias="hub.verify_token"),
    hub_challenge: str = Query("", alias="hub.challenge"),
):
    if hub_mode == "subscribe" and hub_verify_token == settings.WHATSAPP_VERIFY_TOKEN:
        return PlainTextResponse(hub_challenge)
    raise HTTPException(status_code=403, detail="WhatsApp verification token mismatch")


@router.post("/api/webhooks/whatsapp")
async def whatsapp_webhook(request: Request, db: Session = Depends(get_db)):
    raw = await request.body()
    if len(raw) > MAX_WEBHOOK_BYTES:
        raise HTTPException(status_code=413, detail="Webhook payload exceeds 256 KB limit")
    sig = request.headers.get("X-Sentinel-Signature", "")
    if not (settings.WHATSAPP_ACCESS_TOKEN and settings.WHATSAPP_PHONE_NUMBER_ID):
        if not verify_sandbox_signature(raw, sig):
            raise HTTPException(status_code=403, detail="Invalid HMAC X-Sentinel-Signature for WhatsApp sandbox webhook")
    payload = _parse_webhook_json(raw)
    conn = get_connector("whatsapp")
    events = conn.parse_webhook(payload)
    results = []
    for ev in events:
        res = await process_inbound_event(db, ev, case_id=payload.get("case_id"), actor_name="webhook:whatsapp")
        results.append(res)
    db.commit()
    return {"ok": True, "processed": len(results), "results": results}


@router.get("/api/webhooks/messenger")
@router.get("/api/webhooks/instagram")
def meta_verify(
    hub_mode: str = Query("", alias="hub.mode"),
    hub_verify_token: str = Query("", alias="hub.verify_token"),
    hub_challenge: str = Query("", alias="hub.challenge"),
):
    if hub_mode == "subscribe" and hub_verify_token == settings.META_VERIFY_TOKEN:
        return PlainTextResponse(hub_challenge)
    raise HTTPException(status_code=403, detail="Meta verify token mismatch")


@router.post("/api/webhooks/messenger")
async def messenger_webhook(request: Request, db: Session = Depends(get_db)):
    payload = await request.json()
    if not settings.META_PAGE_ACCESS_TOKEN:
        raise HTTPException(status_code=503, detail="Messenger connector pending Meta Page Access Token authorization")
    events = get_connector("messenger").parse_webhook(payload)
    results = [await process_inbound_event(db, ev, actor_name="webhook:messenger") for ev in events]
    db.commit()
    return {"ok": True, "processed": len(results), "results": results}


@router.post("/api/webhooks/instagram")
async def instagram_webhook(request: Request, db: Session = Depends(get_db)):
    payload = await request.json()
    if not (settings.META_PAGE_ACCESS_TOKEN and settings.META_INSTAGRAM_ACCOUNT_ID):
        raise HTTPException(status_code=503, detail="Instagram connector restricted pending Business API authorization")
    events = get_connector("instagram").parse_webhook(payload)
    results = [await process_inbound_event(db, ev, actor_name="webhook:instagram") for ev in events]
    db.commit()
    return {"ok": True, "processed": len(results), "results": results}


@router.post("/api/sandbox/send")
async def sandbox_dispatch(
    payload: SandboxDispatchRequest,
    user: User = Depends(require_roles("admin", "investigator", "analyst")),
    db: Session = Depends(get_db),
):
    """
    Authorized End-to-End Test Dispatcher: builds native Telegram Bot API or Meta WhatsApp Cloud API
    webhook JSON payloads, signs them with HMAC-SHA256, verifies signature, and runs the exact same
    connector parser + AI + extraction + correlation + evidence pipeline used in production.
    """
    if payload.platform_key == "telegram":
        clean_user = payload.sender_handle.lstrip("@")
        webhook_payload = {
            "update_id": uuid.uuid4().int % 1_000_000,
            "case_id": payload.case_id,
            "is_demo": payload.is_demo,
            "message": {
                "message_id": uuid.uuid4().hex[:10],
                "from": {"id": abs(hash(clean_user)) % 9_999_999, "username": clean_user, "first_name": payload.sender_display_name or clean_user},
                "chat": {"id": f"tg_{clean_user}", "type": "private"},
                "text": payload.message_text,
            },
        }
    elif payload.platform_key == "whatsapp":
        wa_id = payload.sender_handle.lstrip("+").replace(" ", "").replace("-", "")
        webhook_payload = {
            "object": "whatsapp_business_account",
            "case_id": payload.case_id,
            "is_demo": payload.is_demo,
            "entry": [{
                "changes": [{
                    "value": {
                        "contacts": [{"wa_id": wa_id, "profile": {"name": payload.sender_display_name or payload.sender_handle}}],
                        "messages": [{"from": wa_id, "id": f"wamid.{uuid.uuid4().hex[:12]}", "type": "text", "text": {"body": payload.message_text}}],
                    }
                }]
            }],
        }
    else:
        raise HTTPException(status_code=400, detail="Sandbox bridge supports 'telegram' and 'whatsapp' official schemas.")

    raw_bytes = json.dumps(webhook_payload).encode("utf-8")
    sig = sign_sandbox_payload(raw_bytes)
    assert verify_sandbox_signature(raw_bytes, sig)

    conn = get_connector(payload.platform_key)
    events = conn.parse_webhook(webhook_payload)
    results = []
    for ev in events:
        res = await process_inbound_event(
            db,
            ev,
            case_id=payload.case_id,
            auto_reply=payload.auto_reply,
            actor_name=f"sandbox_bridge:{payload.platform_key}:{user.username}",
        )
        res["hmac_signature_verified"] = True
        res["hmac_sha256_prefix"] = sig[:16]
        results.append(res)
    db.commit()
    return {"ok": True, "platform_key": payload.platform_key, "schema": f"{payload.platform_key}_official_webhook", "results": results}


# ---- Authorized E-Commerce Test Storefronts (2 genuinely distinct layouts) ----

@router.get("/test-sites/novadeals", response_class=HTMLResponse)
def serve_novadeals():
    return HTMLResponse(NOVADEALS_HTML)


@router.post("/test-sites/novadeals/api/chat")
async def novadeals_chat(request: Request):
    body = await request.json()
    return JSONResponse(novadeals_chat_reply(body.get("sender", "Test Buyer"), body.get("message", "")))


@router.get("/test-sites/apexkart", response_class=HTMLResponse)
def serve_apexkart():
    return HTMLResponse(APEXKART_HTML)


@router.post("/test-sites/apexkart/enquiry")
def apexkart_enquiry(
    sender_name: str = Form("Test Buyer"),
    email: str = Form("buyer@example.com"),
    message: str = Form(""),
):
    return JSONResponse(apexkart_enquiry_reply(sender_name, email, message))
