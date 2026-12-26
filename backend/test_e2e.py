from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi.testclient import TestClient

from app.main import app
from app.services.connectors.registry import sign_sandbox_payload


def run_tests():
    results = []

    def check(name: str, cond: bool, detail: str = ""):
        status = "PASS" if cond else "FAIL"
        results.append((name, status, detail))
        print(f"[{status}] {name}" + (f" — {detail}" if detail else ""))
        if not cond:
            raise AssertionError(f"Test failed: {name} ({detail})")

    with TestClient(app) as client:
        # 1. Health check
        r = client.get("/api/health")
        check("Health endpoint", r.status_code == 200 and r.json()["status"] == "ok", r.json()["llm_mode"])

        # 2. Authentication (wrong password rejected, valid investigator & admin accepted)
        bad = client.post("/api/auth/login", json={"username": "investigator", "password": "wrong"})
        check("Invalid login rejected (401)", bad.status_code == 401)

        inv_login = client.post("/api/auth/login", json={"username": "investigator", "password": "Investigate@2026"})
        check("Investigator login (200 + JWT)", inv_login.status_code == 200 and "access_token" in inv_login.json())
        headers = {"Authorization": f"Bearer {inv_login.json()['access_token']}"}

        # 3. Dashboard live stats
        dash = client.get("/api/dashboard?mode=all", headers=headers)
        check("Dashboard live DB stats", dash.status_code == 200 and dash.json()["counts"]["total_cases"] >= 3, str(dash.json()["counts"]))

        # 4. Create new case + authorize
        c_res = client.post("/api/cases", headers=headers, json={
            "title": "E2E Automated Test Case",
            "description": "End-to-end verification of Sentinel AI workflow",
            "category": "fraudulent_ecommerce",
            "priority": "high",
            "is_demo": True,
        })
        check("Case creation persists", c_res.status_code == 201 and c_res.json()["case_ref"].startswith("SNT-"))
        case_id = c_res.json()["id"]

        auth_res = client.post(f"/api/cases/{case_id}/authorize", headers=headers)
        check("Case authorization activates case", auth_res.status_code == 200 and auth_res.json()["status"] == "active")

        # 5. Genuine Webhook Integration #1: Telegram (reject bad signature, accept valid HMAC)
        tg_payload = {
            "update_id": 999111,
            "case_id": case_id,
            "is_demo": True,
            "message": {
                "message_id": "tg-e2e-1",
                "from": {"id": 555123, "username": "e2e_tg_seller", "first_name": "TestSeller"},
                "chat": {"id": "tg_e2e_chat_1", "type": "private"},
                "text": "Actually my new number changed! Send booking token Rs. 1,999 to UPI e2eoverlap@testupi or check https://e2e-fraud-demo.example. I am based in Madurai.",
            },
        }
        tg_bytes = json.dumps(tg_payload).encode("utf-8")
        bad_sig = client.post("/api/webhooks/telegram", content=tg_bytes, headers={"Content-Type": "application/json", "X-Sentinel-Signature": "deadbeef"})
        check("Telegram webhook rejects invalid HMAC (403)", bad_sig.status_code == 403)

        good_tg = client.post("/api/webhooks/telegram", content=tg_bytes, headers={"Content-Type": "application/json", "X-Sentinel-Signature": sign_sandbox_payload(tg_bytes)})
        check("Telegram webhook accepts valid HMAC & extracts IDs", good_tg.status_code == 200 and good_tg.json()["results"][0]["extracted_count"] >= 3, str(good_tg.json()["results"][0]["ai_outcome"]["status"]))
        conv1_id = good_tg.json()["results"][0]["conversation_id"]

        # 6. Genuine Webhook Integration #2: WhatsApp (Meta schema, shared UPI overlap!)
        wa_payload = {
            "object": "whatsapp_business_account",
            "case_id": case_id,
            "is_demo": True,
            "entry": [{
                "changes": [{
                    "value": {
                        "contacts": [{"wa_id": "919112233445", "profile": {"name": "WA E2E Desk"}}],
                        "messages": [{"from": "919112233445", "id": "wamid.e2e.1", "type": "text", "text": {"body": "Urgent clearance sale 85% off! Pay Rs. 1,999 to e2eoverlap@testupi now. Office in Coimbatore."}}],
                    }
                }]
            }],
        }
        wa_bytes = json.dumps(wa_payload).encode("utf-8")
        good_wa = client.post("/api/webhooks/whatsapp", content=wa_bytes, headers={"Content-Type": "application/json", "X-Sentinel-Signature": sign_sandbox_payload(wa_bytes)})
        check("WhatsApp webhook accepts valid HMAC & processes", good_wa.status_code == 200 and good_wa.json()["processed"] == 1)
        conv2_id = good_wa.json()["results"][0]["conversation_id"]

        # 7. Cross-platform correlation detects shared UPI exact match + city conflict!
        rels = client.get(f"/api/correlations?case_id={case_id}", headers=headers).json()
        exact = [r for r in rels if r["match_type"] == "exact_match" and r["shared_value"] == "e2eoverlap@testupi"]
        conflicts = [r for r in rels if r["match_type"] == "conflict"]
        check("Cross-platform exact UPI match detected", len(exact) >= 1, f"{len(exact)} exact, {len(conflicts)} conflict(s)")
        check("Cross-platform conflicting geo claims detected", len(conflicts) >= 1)

        # 8. Investigator approves relationship
        dec = client.patch(f"/api/correlations/{exact[0]['id']}", headers=headers, json={"status": "approved", "notes": "E2E approved"})
        check("Investigator approves relationship", dec.status_code == 200 and dec.json()["review_status"] == "approved")

        # 9. Escalation guardrail on remote-access keyword
        esc_res = client.post("/api/sandbox/send", headers=headers, json={
            "platform_key": "telegram",
            "case_id": case_id,
            "sender_handle": "@e2e_tg_seller",
            "message_text": "Install AnyDesk right now to get your refund!",
            "auto_reply": True,
            "is_demo": True,
        })
        check("Escalation guardrail triggers on AnyDesk", esc_res.status_code == 200 and esc_res.json()["results"][0]["ai_outcome"]["escalated"] is True)

        # 10. Pause & Terminate control
        p_res = client.post(f"/api/conversations/{conv1_id}/control", headers=headers, json={"mode": "paused", "reason": "E2E pause test"})
        check("Pause control works", p_res.status_code == 200 and p_res.json()["mode"] == "paused")
        t_res = client.post(f"/api/conversations/{conv2_id}/control", headers=headers, json={"mode": "terminated", "reason": "E2E terminate test"})
        check("Terminate control works", t_res.status_code == 200 and t_res.json()["mode"] == "terminated")
        blocked_send = client.post(f"/api/conversations/{conv2_id}/send-manual", headers=headers, json={"content": "should fail"})
        check("Terminated thread blocks sending (409)", blocked_send.status_code == 409)

        # 11. Two differently structured E-Commerce test sites served & interacted with
        nd_html = client.get("/test-sites/novadeals")
        ak_html = client.get("/test-sites/apexkart")
        check("NovaDeals test site serves modern card layout", nd_html.status_code == 200 and "modern_card_grid" in nd_html.text)
        check("ApexKart test site serves classic table catalog", ak_html.status_code == 200 and "classic_table_catalog" in ak_html.text)

        sites = client.get("/api/ecommerce", headers=headers).json()
        check("Both e-commerce sites analyzed in DB", len(sites) >= 2, ", ".join(s["layout_type"] for s in sites[:2]))
        nd_site = next(s for s in sites if "novadeals" in s["url"])
        int_res = client.post(f"/api/ecommerce/{nd_site['id']}/interact", headers=headers, json={
            "interface_index": 0,
            "message_text": "What is your UPI booking fee?",
        })
        check("E-commerce permitted chat widget interaction logged", int_res.status_code == 200 and int_res.json()["ok"] is True)

        # 12. Digital Evidence SHA-256 verification + export
        evs = client.get(f"/api/evidence?case_id={case_id}", headers=headers).json()
        check("Evidence preserved automatically", len(evs) >= 3, f"{len(evs)} records")
        ver = client.post(f"/api/evidence/{evs[0]['id']}/verify", headers=headers)
        check("Evidence SHA-256 re-verification intact", ver.status_code == 200 and ver.json()["status"] == "verified_intact")

        # 13. Reports: PDF, CSV, XLSX generation & download
        for fmt in ("pdf", "csv", "xlsx"):
            rp = client.post("/api/reports/generate", headers=headers, json={
                "case_id": case_id,
                "format": fmt,
                "investigator_remarks": f"Automated E2E {fmt.upper()} export check",
            })
            check(f"Report generated ({fmt.upper()})", rp.status_code == 201 and rp.json()["file_size_bytes"] > 100, f"{rp.json()['file_size_bytes']} bytes")
            dl = client.get(f"/api/reports/{rp.json()['id']}/download", headers=headers)
            actual_hash = hashlib.sha256(dl.content).hexdigest()
            check(f"Report download hash matches ({fmt.upper()})", dl.status_code == 200 and actual_hash == rp.json()["sha256_hash"])

        # 14. Audit Log hash chain integrity
        chain = client.get("/api/audit-logs/verify-chain", headers=headers)
        check("Audit log SHA-256 hash chain intact", chain.status_code == 200 and chain.json()["intact"] is True, f"{chain.json()['checked']} entries")

        # 15. RBAC enforcement (analyst cannot create cases)
        an_login = client.post("/api/auth/login", json={"username": "analyst", "password": "Analyze@2026"})
        an_h = {"Authorization": f"Bearer {an_login.json()['access_token']}"}
        rbac_block = client.post("/api/cases", headers=an_h, json={"title": "Should be forbidden"})
        check("RBAC blocks analyst from creating case (403)", rbac_block.status_code == 403)

    passed = sum(1 for _, s, _ in results if s == "PASS")
    print(f"\n=== ALL {passed}/{len(results)} E2E TESTS PASSED ===")


if __name__ == "__main__":
    run_tests()
