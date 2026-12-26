from __future__ import annotations

import json
import datetime as dt

from sqlalchemy.orm import Session

from ..auth import hash_password
from ..config import settings
from ..models import (
    AIAction,
    Case,
    CaseEvent,
    ConnectedPlatform,
    Conversation,
    EcommerceSite,
    InvestigatorApproval,
    PlatformAccount,
    Role,
    User,
    utcnow,
)
from .audit import log_audit
from .behavior import analyze_conversation_behavior
from .connectors.registry import get_all_connectors, serialize_capabilities
from .correlation import run_correlation_engine
from .ecommerce import analyze_ecommerce_site
from .extractor import extract_and_store_for_message
from .messaging import record_message_with_evidence
from .profiling import refresh_suspect_profile
from .test_sites import APEXKART_HTML, NOVADEALS_HTML


def seed_core(db: Session) -> None:
    """Seed RBAC roles, initial authorized users, 6 platform connectors, and 2 authorized test sites."""
    roles_spec = [
        ("admin", "System Administrator", ["all"]),
        ("investigator", "Lead Investigator", ["cases", "approve", "takeover", "reports", "verify", "evidence"]),
        ("analyst", "Intelligence Analyst", ["view", "extract", "correlate", "review", "reports"]),
    ]
    role_map: dict[str, Role] = {}
    for name, desc, perms in roles_spec:
        r = db.query(Role).filter(Role.name == name).first()
        if not r:
            r = Role(name=name, description=desc, permissions_json=json.dumps(perms))
            db.add(r)
            db.flush()
        role_map[name] = r

    users_spec = [
        ("admin", "admin@sentinel-demo.local", "Supt. Rajesh Kumar (Demo Admin)", "SNT-001", "Cyber Crime Command Desk", "admin", "Sentinel@2026"),
        ("investigator", "investigator@sentinel-demo.local", "Insp. Priya Nair (Lead Investigator)", "SNT-104", "Digital Investigation Unit", "investigator", "Investigate@2026"),
        ("analyst", "analyst@sentinel-demo.local", "Arjun Menon (Intel Analyst)", "SNT-209", "OSINT & Correlation Cell", "analyst", "Analyze@2026"),
    ]
    for username, email, full_name, badge, unit, rname, pw in users_spec:
        if not db.query(User).filter(User.username == username).first():
            db.add(
                User(
                    username=username,
                    email=email,
                    full_name=full_name,
                    badge_number=badge,
                    unit=unit,
                    password_hash=hash_password(pw),
                    role_id=role_map[rname].id,
                    is_active=True,
                )
            )
    db.flush()

    # Sync all 6 modular connectors
    for conn in get_all_connectors():
        info = conn.health_check()
        plat = db.query(ConnectedPlatform).filter(ConnectedPlatform.platform_key == conn.platform_key).first()
        if not plat:
            plat = ConnectedPlatform(
                platform_key=conn.platform_key,
                display_name=conn.display_name,
                connector_type=info["connector_type"],
                status=info["status"],
                is_live_api=info["is_live_api"],
                webhook_url=info["webhook_url"],
                last_error=info["last_error"],
                permission_notes=info["permission_notes"],
                capabilities_json=serialize_capabilities(info["capabilities"]),
                last_checked_at=utcnow(),
            )
            db.add(plat)
        else:
            plat.connector_type = info["connector_type"]
            plat.status = info["status"]
            plat.is_live_api = info["is_live_api"]
            plat.webhook_url = info["webhook_url"]
            plat.last_error = info["last_error"]
            plat.permission_notes = info["permission_notes"]
            plat.capabilities_json = serialize_capabilities(info["capabilities"])
            plat.last_checked_at = utcnow()
    db.flush()


async def seed_demo_dataset(db: Session) -> dict[str, int]:
    """
    Seed clearly labelled CONTROLLED DEMONSTRATION DATA (is_demo=True)
    with fictional scenarios and consenting test participants for hackathon evaluation.
    """
    if db.query(Case).filter(Case.case_ref == "SNT-2026-DEMO-001").first():
        return {"already_seeded": 1}

    inv = db.query(User).filter(User.username == "investigator").first()
    tg = db.query(ConnectedPlatform).filter(ConnectedPlatform.platform_key == "telegram").first()
    wa = db.query(ConnectedPlatform).filter(ConnectedPlatform.platform_key == "whatsapp").first()
    ig = db.query(ConnectedPlatform).filter(ConnectedPlatform.platform_key == "instagram").first()
    ec = db.query(ConnectedPlatform).filter(ConnectedPlatform.platform_key == "ecommerce").first()

    # Case 1: Active cross-platform Task/Investment + E-Commerce overlap demo case
    case1 = Case(
        case_ref="SNT-2026-DEMO-001",
        title="Operation ClearLink — Cross-Platform Task & Clearance Fraud (DEMO)",
        description=(
            "CONTROLLED DEMONSTRATION CASE: Fictional multi-platform investigation linking Telegram task-fraud "
            "outreach, WhatsApp investment solicitation, and two authorized test e-commerce storefronts sharing "
            "test payment and contact identifiers."
        ),
        category="task_fraud",
        status="active",
        priority="high",
        engagement_objective="Safely gather publicly disclosed website domains, payment identifiers, and claimed organization details without sending funds or personal credentials.",
        engagement_limits="No OTP/password requests. No financial transactions. No personal data submission. Escalate threats or remote-access requests immediately.",
        assigned_investigator_id=inv.id if inv else None,
        is_demo=True,
        authorized_by="Supt. Rajesh Kumar (Demo Admin)",
        authorized_at=utcnow() - dt.timedelta(hours=6),
    )
    db.add(case1)
    db.flush()

    # Case 2: Fake Employment pending approval demo case
    case2 = Case(
        case_ref="SNT-2026-DEMO-002",
        title="Work-From-Home Recruitment Fee Lead (DEMO)",
        description="CONTROLLED DEMONSTRATION CASE: Fictional HR impersonation asking test participant for a refundable laptop registration deposit.",
        category="fake_employment",
        status="pending_approval",
        priority="medium",
        engagement_objective="Confirm claimed corporate domain, HR email, and payment fee justification.",
        assigned_investigator_id=inv.id if inv else None,
        is_demo=True,
    )
    db.add(case2)
    db.flush()

    # Case 3: Completed Customer Care case for rich dashboard stats
    case3 = Case(
        case_ref="SNT-2026-DEMO-003",
        title="Refund Support Impersonation Review (DEMO)",
        description="CONTROLLED DEMONSTRATION CASE: Archived test scenario where remote-access escalation guardrail halted AI automation.",
        category="customer_care_impersonation",
        status="completed",
        priority="critical",
        assigned_investigator_id=inv.id if inv else None,
        is_demo=True,
        authorized_by="Supt. Rajesh Kumar (Demo Admin)",
        authorized_at=utcnow() - dt.timedelta(days=2),
    )
    db.add(case3)
    db.flush()

    # Authorized test accounts
    for plat, case_obj, handle, label, role in [
        (tg, case1, "@sentinel_test_tg01", "Authorized TG Test Receiver #1", "authorized_test_account"),
        (wa, case1, "+919000011122", "Authorized WA Test Line #1", "authorized_test_account"),
        (ec, case1, "sentinel-buyer-demo", "Authorized Test Buyer Profile", "authorized_test_account"),
        (tg, case1, "@rahul_task_mentor", "Fictional TG Subject A", "external_test_subject"),
        (wa, case1, "+919876543210", "Fictional WA Subject B", "external_test_subject"),
    ]:
        if plat:
            db.add(PlatformAccount(
                platform_id=plat.id,
                case_id=case_obj.id,
                account_handle=handle,
                display_label=label,
                account_role=role,
                is_demo=True,
            ))
    db.flush()

    # Authorized test e-commerce sites (attached to Case 1)
    site1 = EcommerceSite(
        case_id=case1.id,
        site_name="NovaDeals Electronics (Test Site #1)",
        url=f"{settings.BASE_URL}/test-sites/novadeals",
        layout_type="modern_card_grid",
        is_authorized=True,
        is_demo=True,
    )
    site2 = EcommerceSite(
        case_id=case1.id,
        site_name="ApexKart Wholesale (Test Site #2)",
        url=f"{settings.BASE_URL}/test-sites/apexkart",
        layout_type="classic_table_catalog",
        is_authorized=True,
        is_demo=True,
    )
    db.add_all([site1, site2])
    db.flush()
    await analyze_ecommerce_site(db, site1, actor_name="demo_seeder", html_override=NOVADEALS_HTML)
    await analyze_ecommerce_site(db, site2, actor_name="demo_seeder", html_override=APEXKART_HTML)

    # Conversation 1: Telegram Task & Prepaid Fraud (shares UPI novaclearance@testupi, phone +919876543210, domain novadeals-demo.example)
    c1 = Conversation(
        case_id=case1.id,
        platform_id=tg.id,
        external_thread_id="tg_demo_thread_101",
        counterparty_handle="@rahul_task_mentor",
        counterparty_display_name="Rahul Verma (Demo Test Account)",
        mode="ai_auto",
        approval_status="approved",
        objective=case1.engagement_objective,
        ai_turns_used=2,
        is_demo=True,
    )
    # Conversation 2: WhatsApp Investment / Clearance (shares SAME UPI novaclearance@testupi + phone +919876543210, DIFFERENT claimed name & city -> triggers CONFLICT too!)
    c2 = Conversation(
        case_id=case1.id,
        platform_id=wa.id,
        external_thread_id="919876543210",
        counterparty_handle="+919876543210",
        counterparty_display_name="Vikram Traders Desk (Demo Test Account)",
        mode="ai_supervised",
        approval_status="approved",
        objective=case1.engagement_objective,
        ai_turns_used=1,
        is_demo=True,
    )
    # Conversation 3: Telegram Fake Job (similar handle @rahul_hr_desk -> WEAK similarity!)
    c3 = Conversation(
        case_id=case2.id,
        platform_id=tg.id,
        external_thread_id="tg_demo_thread_202",
        counterparty_handle="@rahul_hr_desk",
        counterparty_display_name="HR Selection Desk (Demo Test Account)",
        mode="ai_supervised",
        approval_status="pending",
        objective=case2.engagement_objective,
        is_demo=True,
    )
    # Conversation 4: Escalated Customer Care Impersonation in Case 3
    c4 = Conversation(
        case_id=case3.id,
        platform_id=ig.id,
        external_thread_id="ig_demo_thread_303",
        counterparty_handle="@instant_refund_care99",
        counterparty_display_name="Refund Support Desk (Demo Test Account)",
        mode="paused",
        approval_status="approved",
        escalation_required=True,
        escalation_reason="Remote-access app ('AnyDesk') requested — automated engagement halted immediately.",
        is_demo=True,
    )
    db.add_all([c1, c2, c3, c4])
    db.flush()

    conv_scripts = [
        (c1, [
            ("inbound", "external_subject", "@rahul_task_mentor", "Hello! My name is Rahul Verma and I am from Mumbai. Earn Rs. 500 per task with our YouTube like and subscribe + Google review merchant task program. Work from home, guaranteed daily returns!"),
            ("outbound", "ai_agent", "Sentinel AI (Supervised)", "That sounds quite different from standard postings. Could you share the company's official website domain, HR email address, and a written overview of the role requirements?"),
            ("inbound", "external_subject", "@rahul_task_mentor", "Our VIP portal is https://novadeals-demo.example and email is support@novadeals-demo.example. For prepaid task level 2 unlock withdrawal, transfer Rs. 2,000 today only to UPI novaclearance@testupi. Message me on WhatsApp +91 98765 43210 — hurry, limited slot!"),
            ("outbound", "ai_agent", "Sentinel AI (Supervised)", "I see the payment identifier you mentioned. I won't be making any transfer right now, but could you clarify what organization or merchant account this fee goes to and share the official invoice or website terms?"),
            ("inbound", "external_subject", "@rahul_task_mentor", "Issued under Horizon Digital Global Pvt. Ltd. Check Telegram @novadeals_dispatch_test for profit withdrawal updates. Urgent!"),
        ]),
        (c2, [
            ("inbound", "external_subject", "+919876543210", "Hi, I am Vikram Nair, based in Chennai. We run clearance sale electronics at 80% off and VIP crypto trading signals with assured 200% profit! Prepaid only, no COD."),
            ("outbound", "ai_agent", "Sentinel AI (Supervised)", "Could you confirm the seller's registered business name, warranty terms, and whether a standard order confirmation link is provided on the site?"),
            ("inbound", "external_subject", "+919876543210", "Same desk handling https://novadeals-demo.example and wholesale lot at https://apexkart-demo.example. Booking token Rs. 2,500 via novaclearance@testupi. Contact dispatch@novadeals-demo.example or Telegram t.me/novadeals_dispatch_test."),
        ]),
        (c3, [
            ("inbound", "external_subject", "@rahul_hr_desk", "Congratulations, shortlisted for part-time job offer! Salary Rs. 45,000/month. Pay Rs. 1,500 refundable registration fee & laptop deposit via hrverify@mockbank. Email: hr@apexcareers-demo.example."),
        ]),
        (c4, [
            ("inbound", "external_subject", "@instant_refund_care99", "Your refund is pending because account blocked. Install AnyDesk remote access now to claim refund link or pay Rs. 499 verification charge."),
        ]),
    ]

    for conv, msgs in conv_scripts:
        for direction, s_type, s_handle, content in msgs:
            m = record_message_with_evidence(
                db=db,
                conv=conv,
                direction=direction,
                sender_type=s_type,
                sender_handle=s_handle,
                content=content,
                is_demo=True,
                preserved_by="demo_seeder",
            )
            if direction == "inbound":
                extract_and_store_for_message(db, conv, m)
        analyze_conversation_behavior(db, conv)

    # Run correlation across all conversations so exact matches, weak similarities, and conflicts populate!
    run_correlation_engine(db)
    for conv in (c1, c2, c3, c4):
        refresh_suspect_profile(db, conv)

    # Sample AI actions + pending approvals
    db.add_all([
        AIAction(
            case_id=case1.id,
            conversation_id=c1.id,
            action_type="reply_sent",
            decision_summary="Asked for merchant attribution after UPI disclosure without committing payment.",
            reasoning="Ethical boundary check passed: refused payment transfer while eliciting verifiable domain/org details.",
            boundary_check="passed",
            status="executed",
        ),
        AIAction(
            case_id=case3.id,
            conversation_id=c4.id,
            action_type="escalation",
            decision_summary="Halted AI automation on remote-access tool mention ('AnyDesk').",
            reasoning="Human-in-the-loop rule triggered immediately.",
            boundary_check="escalated",
            status="pending_approval",
        ),
        InvestigatorApproval(
            case_id=case2.id,
            approval_type="case_engagement",
            target_type="case",
            target_id=case2.id,
            summary="Authorize supervised AI engagement for SNT-2026-DEMO-002 (Fake Employment Lead).",
            status="pending",
            requested_by="investigator",
        ),
        InvestigatorApproval(
            case_id=case1.id,
            approval_type="ai_reply",
            target_type="conversation",
            target_id=c2.id,
            summary="Approve AI reply requesting GST/registered entity documentation from +919876543210.",
            status="pending",
            requested_by="ai_agent",
        ),
        CaseEvent(
            case_id=case1.id,
            event_type="demo_seeded",
            summary="Controlled demonstration dataset loaded with fictional scenarios and consenting test fixtures.",
            actor="demo_seeder",
        ),
    ])

    log_audit(
        db,
        action="demo_dataset_seeded",
        entity_type="system",
        entity_id="demo-v1",
        details={"cases": 3, "conversations": 4, "ecommerce_sites": 2},
        actor_name="demo_seeder",
    )
    db.commit()
    return {"cases": 3, "conversations": 4, "ecommerce_sites": 2}
