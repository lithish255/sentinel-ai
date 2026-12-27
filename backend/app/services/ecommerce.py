from __future__ import annotations

import hashlib
import ipaddress
import json
import socket
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from ..config import settings
from ..models import AIAction, EcommerceSite, utcnow
from .evidence import preserve_evidence
from .extractor import extract_entities_from_text

# SSRF Guard: permit only http(s) public hosts (never metadata/RFC1918/loopback/file://)
def _validate_outbound_url(url: str) -> str | None:
    try:
        parsed = urlparse(url)
    except Exception:
        return "Malformed URL rejected."
    if parsed.scheme not in ("http", "https"):
        return f"URL scheme '{parsed.scheme}' blocked. Only http/https allowed."
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return "URL missing hostname."
    if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0") or host.endswith(".local"):
        return "Direct outbound fetch to loopback/local host blocked (SSRF protection)."
    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
                return f"Outbound fetch to non-public address ({ip}) blocked (SSRF protection)."
    except socket.gaierror:
        return f"Hostname '{host}' could not be resolved."
    return None


# Authorized local test site host allowlist (plus user-explicitly approved URLs)
def _is_blocked_auth_or_captcha(soup: BeautifulSoup, html_text: str) -> str | None:
    lower = html_text.lower()
    if any(k in lower for k in ("g-recaptcha", "h-captcha", "cf-turnstile", "verify you are human")):
        return "CAPTCHA/anti-bot gate detected. Sentinel AI strictly refuses to bypass bot protections."
    pw_inputs = soup.find_all("input", {"type": "password"})
    if pw_inputs and not soup.find_all("form", {"data-sentinel-public": "true"}):
        return "Authentication/login wall detected. Sentinel AI does not bypass authentication barriers."
    return None


def _detect_layout_type(soup: BeautifulSoup) -> str:
    if soup.find(attrs={"data-layout": True}):
        return soup.find(attrs={"data-layout": True})["data-layout"]
    if soup.find("table", class_=lambda c: c and "catalog" in c.lower()):
        return "classic_table_catalog"
    if soup.find(class_=lambda c: c and ("product-grid" in str(c).lower() or "card-grid" in str(c).lower())):
        return "modern_card_grid"
    if soup.find("script", {"type": "application/ld+json"}):
        return "structured_ld_json_store"
    return "generic_html_storefront"


def _extract_products(soup: BeautifulSoup) -> list[dict[str, Any]]:
    products: list[dict[str, Any]] = []
    # Pattern 1: Modern card layout (data-product-card / .product-card)
    for card in soup.select("[data-product-card], .product-card"):
        title = card.select_one("[data-product-title], .product-title, h2, h3")
        price = card.select_one("[data-product-price], .price")
        desc = card.select_one("[data-product-desc], .product-desc, p")
        sku = card.get("data-sku", "")
        if title:
            products.append({
                "sku": sku or f"ITEM-{len(products)+1}",
                "name": title.get_text(" ", strip=True),
                "price": price.get_text(" ", strip=True) if price else "N/A",
                "description": desc.get_text(" ", strip=True) if desc else "",
            })
    # Pattern 2: Classic table catalog rows
    if not products:
        for row in soup.select("table.catalog-table tbody tr, table[data-catalog] tbody tr"):
            cols = [td.get_text(" ", strip=True) for td in row.find_all("td")]
            if len(cols) >= 3:
                products.append({
                    "sku": cols[0],
                    "name": cols[1],
                    "price": cols[2],
                    "description": cols[3] if len(cols) > 3 else "",
                })
    # Pattern 3: Schema.org JSON-LD
    if not products:
        for script in soup.find_all("script", {"type": "application/ld+json"}):
            try:
                data = json.loads(script.string or "{}")
                if isinstance(data, dict) and data.get("@type") == "Product":
                    products.append({
                        "sku": data.get("sku", f"LD-{len(products)+1}"),
                        "name": data.get("name", "Product"),
                        "price": str(data.get("offers", {}).get("price", "N/A")),
                        "description": data.get("description", ""),
                    })
            except Exception:
                pass
    return products[:20]


def _extract_seller_info(soup: BeautifulSoup) -> dict[str, Any]:
    seller: dict[str, Any] = {}
    box = soup.select_one("[data-seller-info], .seller-card, .merchant-footer, #vendor-details")
    if box:
        seller["raw_text"] = box.get_text(" | ", strip=True)[:500]
        for attr_key, label in [
            ("data-seller-name", "name"),
            ("data-seller-email", "email"),
            ("data-seller-phone", "phone"),
            ("data-seller-upi", "upi_id"),
            ("data-seller-city", "location_claim"),
        ]:
            if box.get(attr_key):
                seller[label] = box.get(attr_key)
    meta_author = soup.find("meta", {"name": "author"})
    if meta_author and meta_author.get("content") and "name" not in seller:
        seller["name"] = meta_author["content"]
    title = soup.title.get_text(strip=True) if soup.title else ""
    seller["page_title"] = title
    return seller


def _detect_comm_interfaces(soup: BeautifulSoup, base_url: str) -> list[dict[str, Any]]:
    interfaces: list[dict[str, Any]] = []
    # Embedded live chat widget
    for widget in soup.select("[data-chat-widget], .chat-widget, #live-chat-widget"):
        ep = widget.get("data-chat-endpoint", "")
        interfaces.append({
            "type": "chat_widget",
            "label": widget.get("data-widget-name", "Embedded Support Chat"),
            "method": "POST",
            "endpoint": urljoin(base_url, ep) if ep else "",
            "fields": ["sender", "message"],
        })
    # Enquiry HTML forms
    for form in soup.find_all("form"):
        action = form.get("action", "")
        method = (form.get("method") or "GET").upper()
        fields = [
            inp.get("name")
            for inp in form.find_all(["input", "textarea", "select"])
            if inp.get("name")
        ]
        if any(f in {"message", "enquiry", "inquiry", "comment", "query", "email"} for f in (x.lower() for x in fields if x)):
            interfaces.append({
                "type": "enquiry_form",
                "label": form.get("data-form-name") or form.get("id") or "Enquiry Form",
                "method": method,
                "endpoint": urljoin(base_url, action) if action else base_url,
                "fields": fields,
            })
    # Direct links (mailto, tel, wa.me, t.me)
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.startswith(("mailto:", "tel:")) or "wa.me" in href or "t.me" in href:
            interfaces.append({
                "type": "direct_contact_link",
                "label": a.get_text(" ", strip=True) or href,
                "method": "LINK",
                "endpoint": href,
                "fields": [],
            })
    return interfaces


async def analyze_ecommerce_site(
    db: Session,
    site: EcommerceSite,
    actor_name: str = "investigator",
    html_override: str | None = None,
) -> EcommerceSite:
    html_text = html_override or ""
    status_code = 200
    if not html_text:
        ssrf_err = _validate_outbound_url(site.url)
        if ssrf_err:
            site.status = "restricted"
            site.analysis_notes = ssrf_err
            site.last_scanned_at = utcnow()
            db.flush()
            return site
        try:
            async with httpx.AsyncClient(timeout=12.0, follow_redirects=False) as client:
                resp = await client.get(
                    site.url,
                    headers={"User-Agent": "SentinelAI-Authorized-Inspector/1.0 (+ethical-research)"},
                )
                status_code = resp.status_code
                html_text = resp.text
        except Exception as exc:
            site.status = "unreachable"
            site.analysis_notes = f"Failed to fetch approved URL: {exc}"
            site.last_scanned_at = utcnow()
            db.flush()
            return site

    soup = BeautifulSoup(html_text, "html.parser")
    blocked_reason = _is_blocked_auth_or_captcha(soup, html_text)
    if blocked_reason:
        site.status = "restricted"
        site.analysis_notes = blocked_reason
        site.last_scanned_at = utcnow()
        db.flush()
        return site

    layout_type = _detect_layout_type(soup)
    products = _extract_products(soup)
    seller_info = _extract_seller_info(soup)
    interfaces = _detect_comm_interfaces(soup, site.url)
    visible_text = soup.get_text(" ", strip=True)
    extracted = extract_entities_from_text(visible_text)

    snapshot_hash = hashlib.sha256(html_text.encode("utf-8")).hexdigest()
    site.layout_type = layout_type
    site.status = "analyzed"
    site.products_json = json.dumps(products)
    site.seller_info_json = json.dumps(seller_info)
    site.communication_interfaces_json = json.dumps(interfaces)
    site.extracted_contacts_json = json.dumps(extracted[:30])
    site.snapshot_hash = snapshot_hash
    site.analysis_notes = (
        f"HTTP {status_code} analyzed cleanly. Detected layout '{layout_type}', "
        f"{len(products)} product listing(s), {len(interfaces)} communication interface(s), "
        f"and {len(extracted)} digital identifier(s)."
    )
    site.last_scanned_at = utcnow()
    db.flush()

    if site.case_id:
        preserve_evidence(
            db=db,
            case_id=site.case_id,
            source_type="website_snapshot",
            source_id=f"{site.id}:{snapshot_hash[:12]}",
            platform_key="ecommerce",
            title=f"Snapshot: {site.site_name} ({urlparse(site.url).netloc})",
            original_payload={
                "site_id": site.id,
                "site_name": site.site_name,
                "url": site.url,
                "layout_type": layout_type,
                "http_status": status_code,
                "products": products,
                "seller_info": seller_info,
                "communication_interfaces": interfaces,
                "html_sha256": snapshot_hash,
                "captured_at": site.last_scanned_at.isoformat(),
            },
            ai_summary=site.analysis_notes,
            preserved_by=actor_name,
            is_demo=site.is_demo,
        )
        db.add(
            AIAction(
                case_id=site.case_id,
                action_type="website_analysis",
                model_used="local:sentinel-dom-adapter-v1",
                decision_summary=f"Adapted to layout '{layout_type}' on {site.site_name}",
                reasoning=site.analysis_notes,
                boundary_check="passed",
                status="executed",
                metadata_json=json.dumps({"site_id": site.id, "interfaces": len(interfaces)}),
            )
        )
    db.flush()
    return site


async def submit_site_interaction(
    db: Session,
    site: EcommerceSite,
    interface_index: int,
    message_text: str,
    sender_label: str = "Authorized Test Buyer",
    actor_name: str = "investigator",
) -> dict[str, Any]:
    interfaces = json.loads(site.communication_interfaces_json or "[]")
    if not interfaces or interface_index >= len(interfaces):
        return {"ok": False, "error": "Selected communication interface not found. Re-scan site first."}
    iface = interfaces[interface_index]
    endpoint = iface.get("endpoint", "")
    if not endpoint or iface.get("method") == "LINK":
        return {"ok": False, "error": "Selected interface is a passive link, not a submittable endpoint."}

    ssrf_err = _validate_outbound_url(endpoint)
    if ssrf_err:
        return {"ok": False, "error": ssrf_err}

    reply_payload: dict[str, Any] = {}
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=False) as client:
            if iface["type"] == "chat_widget":
                resp = await client.post(
                    endpoint,
                    json={"sender": sender_label, "message": message_text, "site_id": site.id},
                )
            else:
                resp = await client.post(
                    endpoint,
                    data={"sender_name": sender_label, "email": "authorized-test@sentinel.local", "message": message_text},
                )
            status_code = resp.status_code
            try:
                reply_payload = resp.json()
            except Exception:
                reply_payload = {"raw_text": BeautifulSoup(resp.text, "html.parser").get_text(" ", strip=True)[:500]}
    except Exception as exc:
        return {"ok": False, "error": f"Interaction failed: {exc}"}

    interactions = json.loads(site.interactions_json or "[]")
    entry = {
        "timestamp": utcnow().isoformat(),
        "interface_type": iface["type"],
        "interface_label": iface["label"],
        "endpoint": endpoint,
        "sent_message": message_text,
        "sender_label": sender_label,
        "http_status": status_code,
        "response": reply_payload,
        "actor": actor_name,
    }
    interactions.append(entry)
    site.interactions_json = json.dumps(interactions)
    db.flush()

    if site.case_id:
        preserve_evidence(
            db=db,
            case_id=site.case_id,
            source_type="website_interaction",
            source_id=f"{site.id}:int:{len(interactions)}",
            platform_key="ecommerce",
            title=f"Interaction ({iface['type']}): {site.site_name}",
            original_payload=entry,
            ai_summary=f"Permitted {iface['type']} inquiry sent to {site.site_name} with HTTP {status_code}.",
            preserved_by=actor_name,
            is_demo=site.is_demo,
        )
    db.flush()
    return {"ok": True, "interaction": entry}
