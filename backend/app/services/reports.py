from __future__ import annotations

import csv
import hashlib
import json
import uuid
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy.orm import Session

from ..config import REPORTS_DIR
from ..models import (
    AIAction,
    AccountRelationship,
    Case,
    Conversation,
    EvidenceRecord,
    ExtractedIdentifier,
    FraudFinding,
    InvestigationReport,
    Message,
    SuspectProfile,
    utcnow,
)
from .audit import log_audit


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _collect_case_bundle(db: Session, case: Case) -> dict:
    convs = db.query(Conversation).filter(Conversation.case_id == case.id).all()
    conv_ids = [c.id for c in convs]
    messages = (
        db.query(Message)
        .filter(Message.conversation_id.in_(conv_ids))
        .order_by(Message.timestamp.asc())
        .all()
    ) if conv_ids else []
    idents = db.query(ExtractedIdentifier).filter(ExtractedIdentifier.case_id == case.id).all()
    rels = db.query(AccountRelationship).filter(AccountRelationship.case_id == case.id).all()
    findings = db.query(FraudFinding).filter(FraudFinding.case_id == case.id).all()
    profiles = db.query(SuspectProfile).filter(SuspectProfile.case_id == case.id).all()
    evidences = db.query(EvidenceRecord).filter(EvidenceRecord.case_id == case.id).all()
    actions = db.query(AIAction).filter(AIAction.case_id == case.id).order_by(AIAction.created_at.asc()).all()
    return {
        "convs": convs,
        "messages": messages,
        "idents": idents,
        "rels": rels,
        "findings": findings,
        "profiles": profiles,
        "evidences": evidences,
        "actions": actions,
    }


def _safe(text: str, max_len: int = 240) -> str:
    if not text:
        return "—"
    s = str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return s[:max_len] + ("..." if len(s) > max_len else "")


def generate_pdf_report(
    db: Session,
    case: Case,
    investigator_name: str,
    remarks: str = "",
    followup: str = "",
) -> InvestigationReport:
    bundle = _collect_case_bundle(db, case)
    report_ref = f"RPT-{uuid.uuid4().hex[:8].upper()}"
    out_path = REPORTS_DIR / f"{report_ref}_{case.case_ref}.pdf"

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0B1F3A")
    police_blue = colors.HexColor("#1D4E89")
    slate = colors.HexColor("#475569")
    bg_light = colors.HexColor("#F1F5F9")

    title_style = ParagraphStyle("TitleNavy", parent=styles["Heading1"], textColor=navy, fontSize=18, spaceAfter=4)
    sub_style = ParagraphStyle("SubSlate", parent=styles["Normal"], textColor=slate, fontSize=9, spaceAfter=10)
    sec_style = ParagraphStyle("SecHead", parent=styles["Heading2"], textColor=police_blue, fontSize=12, spaceBefore=12, spaceAfter=5)
    body_style = ParagraphStyle("BodyDark", parent=styles["Normal"], fontSize=8.5, leading=11.5, textColor=colors.HexColor("#1E293B"))
    warn_style = ParagraphStyle("WarnBox", parent=styles["Normal"], fontSize=8, leading=10.5, textColor=colors.HexColor("#7C2D12"))

    story = []
    story.append(Paragraph("SENTINEL AI — CYBERCRIME INVESTIGATION REPORT", title_style))
    mode_label = "CONTROLLED DEMONSTRATION DATA" if case.is_demo else "LIVE AUTHORIZED RECORD"
    story.append(Paragraph(
        f"Report Ref: {report_ref}  |  Case Ref: {case.case_ref}  |  Generated: {utcnow().strftime('%Y-%m-%d %H:%M UTC')}  |  {mode_label}",
        sub_style,
    ))
    story.append(HRFlowable(width="100%", thickness=1.5, color=navy))
    story.append(Spacer(1, 6))

    # Ethical/Evidentiary Notice
    notice_tbl = Table(
        [[Paragraph(
            "<b>EVIDENTIARY NOTICE:</b> All AI-extracted inferences, fraud-pattern indicators, and cross-platform "
            "correlations represent investigative leads only and NOT proven real-world identities. Original records are "
            "preserved separately with SHA-256 integrity verification.",
            warn_style,
        )]],
        colWidths=[176 * mm],
    )
    notice_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FFF7ED")),
        ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#F59E0B")),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(notice_tbl)

    # 1. Case Information
    story.append(Paragraph("1. Case Information", sec_style))
    case_rows = [
        ["Case Reference", _safe(case.case_ref), "Status", _safe(case.status.upper())],
        ["Title", _safe(case.title), "Priority", _safe(case.priority.upper())],
        ["Category", _safe(case.category), "Authorized By", _safe(case.authorized_by or "Pending")],
        ["Objective", _safe(case.engagement_objective, 320), "Data Mode", mode_label],
    ]
    t = Table(case_rows, colWidths=[30 * mm, 66 * mm, 28 * mm, 52 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), bg_light),
        ("BACKGROUND", (2, 0), (2, -1), bg_light),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(t)
    story.append(Paragraph(f"<b>Description:</b> {_safe(case.description, 500)}", body_style))

    # 2 & 3. Platform Details & Account Identifiers
    story.append(Paragraph("2. Platform Details &amp; 3. Account Identifiers", sec_style))
    conv_rows = [["Platform", "Counterparty Account", "Mode", "Turns", "Escalation"]]
    for c in bundle["convs"]:
        conv_rows.append([
            _safe(c.platform.display_name if c.platform else "N/A"),
            _safe(c.counterparty_handle),
            _safe(c.mode),
            f"{c.ai_turns_used}/{c.max_ai_turns}",
            "YES" if c.escalation_required else "No",
        ])
    if len(conv_rows) == 1:
        conv_rows.append(["—", "No linked conversations", "—", "—", "—"])
    ct = Table(conv_rows, colWidths=[45 * mm, 50 * mm, 35 * mm, 22 * mm, 24 * mm])
    ct.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.8),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, bg_light]),
        ("PADDING", (0, 0), (-1, -1), 4),
    ]))
    story.append(ct)

    # 4. Conversation Summaries
    story.append(Paragraph("4. Conversation Summaries (AI-Generated — Separate from Original Evidence)", sec_style))
    for c in bundle["convs"]:
        story.append(Paragraph(
            f"<b>{_safe(c.counterparty_handle)}:</b> {_safe(c.ai_summary or 'No summary generated yet.', 360)}",
            body_style,
        ))
    if not bundle["convs"]:
        story.append(Paragraph("No conversations recorded for this case.", body_style))

    # 5. Investigation Timeline
    story.append(Paragraph("5. Investigation Timeline (Recent Chronological Events)", sec_style))
    tl_rows = [["Timestamp (UTC)", "Source", "Entry Summary"]]
    for m in bundle["messages"][:25]:
        tl_rows.append([
            m.timestamp.strftime("%Y-%m-%d %H:%M"),
            f"MSG ({m.direction})",
            _safe(f"{m.sender_handle}: {m.content}", 110),
        ])
    for a in bundle["actions"][:10]:
        tl_rows.append([
            a.created_at.strftime("%Y-%m-%d %H:%M"),
            f"AI ({a.action_type})",
            _safe(a.decision_summary, 110),
        ])
    if len(tl_rows) == 1:
        tl_rows.append(["—", "—", "No timeline entries."])
    tlt = Table(tl_rows, colWidths=[31 * mm, 32 * mm, 113 * mm])
    tlt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), police_blue),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.2),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, bg_light]),
        ("PADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(tlt)

    # 6. Extracted Identifiers
    story.append(Paragraph("6. Extracted Digital Identifiers", sec_style))
    id_rows = [["Type", "Value", "Classification", "Conf.*", "Status"]]
    for i in bundle["idents"][:40]:
        id_rows.append([
            _safe(i.id_type),
            _safe(i.value, 42),
            _safe(i.classification),
            f"{int(i.confidence * 100)}%",
            _safe(i.verification_status),
        ])
    if len(id_rows) == 1:
        id_rows.append(["—", "No extracted identifiers.", "—", "—", "—"])
    idt = Table(id_rows, colWidths=[28 * mm, 64 * mm, 34 * mm, 16 * mm, 34 * mm])
    idt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.4),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, bg_light]),
        ("PADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(idt)
    story.append(Paragraph("<i>*Confidence indicators assist prioritization only and never constitute legal proof.</i>", warn_style))

    # 7. Cross-Platform Matches
    story.append(Paragraph("7. Cross-Platform Correlations &amp; Conflicts", sec_style))
    rel_rows = [["Match Type", "Identifier", "Value", "Strength", "Review Status"]]
    for r in bundle["rels"]:
        rel_rows.append([
            _safe(r.match_type),
            _safe(r.shared_id_type),
            _safe(r.shared_value, 48),
            f"{int(r.strength_score * 100)}%",
            _safe(r.review_status),
        ])
    if len(rel_rows) == 1:
        rel_rows.append(["—", "—", "No cross-platform matches detected.", "—", "—"])
    rt = Table(rel_rows, colWidths=[28 * mm, 28 * mm, 66 * mm, 20 * mm, 34 * mm])
    rt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), police_blue),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.4),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, bg_light]),
        ("PADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(rt)

    # 8. Fraud-Pattern Findings
    story.append(Paragraph("8. Cybercrime Behaviour &amp; Fraud-Pattern Findings", sec_style))
    for f in bundle["findings"]:
        story.append(Paragraph(
            f"<b>{_safe(f.title)}</b> [{f.verification_status} | {int(f.confidence * 100)}% indicator] — {_safe(f.explanation, 260)}",
            body_style,
        ))
    if not bundle["findings"]:
        story.append(Paragraph("No automated fraud-pattern findings recorded.", body_style))

    # 9. Supporting Evidence References (SHA-256)
    story.append(Paragraph("9. Supporting Digital Evidence References (SHA-256 Verified)", sec_style))
    ev_rows = [["Evidence Ref", "Type", "Platform", "Status", "SHA-256 (Prefix)"]]
    for e in bundle["evidences"][:40]:
        ev_rows.append([
            _safe(e.evidence_ref),
            _safe(e.source_type),
            _safe(e.platform_key),
            _safe(e.verification_status),
            e.sha256_hash[:24] + "...",
        ])
    if len(ev_rows) == 1:
        ev_rows.append(["—", "No evidence records.", "—", "—", "—"])
    evt = Table(ev_rows, colWidths=[30 * mm, 36 * mm, 24 * mm, 32 * mm, 54 * mm])
    evt.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), navy),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.2),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, bg_light]),
        ("PADDING", (0, 0), (-1, -1), 3),
    ]))
    story.append(evt)

    # 10. Unverified Information
    story.append(Paragraph("10. Unverified Claims &amp; AI Inferences", sec_style))
    unv = [i for i in bundle["idents"] if i.classification in ("unverified_claim", "ai_inference")]
    if unv:
        for i in unv[:15]:
            story.append(Paragraph(
                f"• [{i.classification}] <b>{_safe(i.id_type)}:</b> {_safe(i.value)} — {_safe(i.explanation, 140)}",
                body_style,
            ))
    else:
        story.append(Paragraph("None recorded.", body_style))

    # 11. Investigator Remarks
    story.append(Paragraph("11. Investigator Remarks", sec_style))
    story.append(Paragraph(_safe(remarks or "No investigator remarks supplied at export time.", 600), body_style))

    # 12. Recommended Investigative Follow-Up
    story.append(Paragraph("12. Recommended Investigative Follow-Up", sec_style))
    default_fu = (
        "1. Verify disclosed UPI/payment identifiers via authorized banking/NPCI legal channels. "
        "2. Confirm domain registration/WHOIS and hosting attribution through official requests. "
        "3. Validate any investigator-approved cross-platform links with independent corroborating records."
    )
    story.append(Paragraph(_safe(followup or default_fu, 600), body_style))

    story.append(Spacer(1, 14))
    story.append(HRFlowable(width="100%", thickness=0.6, color=slate))
    story.append(Paragraph(
        f"Prepared by: {_safe(investigator_name)}  |  Sentinel AI Cybercrime Investigation Platform  |  Independent Law-Enforcement Workflow Tool",
        sub_style,
    ))

    doc.build(story)
    digest = _sha256_file(out_path)

    report = InvestigationReport(
        report_ref=report_ref,
        case_id=case.id,
        title=f"Investigation Report — {case.case_ref}",
        format="pdf",
        file_path=str(out_path),
        file_size_bytes=out_path.stat().st_size,
        sha256_hash=digest,
        investigator_remarks=remarks,
        recommended_followup=followup or default_fu,
        generated_by=investigator_name,
    )
    db.add(report)
    db.flush()
    log_audit(
        db,
        action="report_generated",
        entity_type="investigation_report",
        entity_id=report.id,
        case_id=case.id,
        details={"report_ref": report_ref, "format": "pdf", "sha256": digest},
        actor_name=investigator_name,
    )
    return report


def generate_csv_report(db: Session, case: Case, investigator_name: str, remarks: str = "", followup: str = "") -> InvestigationReport:
    bundle = _collect_case_bundle(db, case)
    report_ref = f"RPT-{uuid.uuid4().hex[:8].upper()}"
    out_path = REPORTS_DIR / f"{report_ref}_{case.case_ref}.csv"

    with out_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Section", "Type", "Platform", "Value/Summary", "Classification", "Confidence", "Verification Status", "Source/Ref", "Timestamp"])
        w.writerow(["Case", case.category, "all", f"{case.case_ref}: {case.title}", case.status, "", "", case.authorized_by, str(case.created_at)])
        for i in bundle["idents"]:
            w.writerow(["Identifier", i.id_type, i.platform_key, i.value, i.classification, f"{int(i.confidence*100)}%", i.verification_status, i.message_id or "", str(i.created_at)])
        for r in bundle["rels"]:
            w.writerow(["Correlation", r.match_type, "cross-platform", f"{r.shared_id_type}: {r.shared_value}", "lead_only", f"{int(r.strength_score*100)}%", r.review_status, r.id, str(r.created_at)])
        for fd in bundle["findings"]:
            w.writerow(["FraudPattern", fd.pattern_category, "", fd.title, "ai_lead", f"{int(fd.confidence*100)}%", fd.verification_status, fd.id, str(fd.created_at)])
        for ev in bundle["evidences"]:
            w.writerow(["Evidence", ev.source_type, ev.platform_key, ev.title, "immutable_original", "", ev.verification_status, f"{ev.evidence_ref} | {ev.sha256_hash}", str(ev.created_at)])

    digest = _sha256_file(out_path)
    report = InvestigationReport(
        report_ref=report_ref,
        case_id=case.id,
        title=f"Case Export CSV — {case.case_ref}",
        format="csv",
        file_path=str(out_path),
        file_size_bytes=out_path.stat().st_size,
        sha256_hash=digest,
        investigator_remarks=remarks,
        recommended_followup=followup,
        generated_by=investigator_name,
    )
    db.add(report)
    db.flush()
    log_audit(db, action="report_generated", entity_type="investigation_report", entity_id=report.id, case_id=case.id, details={"report_ref": report_ref, "format": "csv", "sha256": digest}, actor_name=investigator_name)
    return report


def generate_xlsx_report(db: Session, case: Case, investigator_name: str, remarks: str = "", followup: str = "") -> InvestigationReport:
    bundle = _collect_case_bundle(db, case)
    report_ref = f"RPT-{uuid.uuid4().hex[:8].upper()}"
    out_path = REPORTS_DIR / f"{report_ref}_{case.case_ref}.xlsx"

    wb = Workbook()
    header_fill = PatternFill(start_color="0B1F3A", end_color="0B1F3A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    def style_header(ws, headers):
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            c = ws.cell(row=1, column=col_idx)
            c.fill = header_fill
            c.font = header_font
            c.alignment = Alignment(horizontal="left", vertical="center")
        ws.freeze_panes = "A2"

    # Sheet 1: Case Overview
    ws = wb.active
    ws.title = "Case Overview"
    style_header(ws, ["Field", "Value"])
    for k, v in [
        ("Report Ref", report_ref),
        ("Case Ref", case.case_ref),
        ("Title", case.title),
        ("Status", case.status),
        ("Priority", case.priority),
        ("Category", case.category),
        ("Data Mode", "Demonstration" if case.is_demo else "Live Authorized"),
        ("Description", case.description),
        ("Engagement Objective", case.engagement_objective),
        ("Investigator Remarks", remarks),
        ("Recommended Follow-Up", followup),
        ("Generated By", investigator_name),
    ]:
        ws.append([k, v])
    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 80

    # Sheet 2: Identifiers
    ws2 = wb.create_sheet("Identifiers")
    style_header(ws2, ["Type", "Platform", "Value", "Normalized", "Classification", "Confidence", "Status", "Message ID", "Explanation"])
    for i in bundle["idents"]:
        ws2.append([i.id_type, i.platform_key, i.value, i.normalized_value, i.classification, round(i.confidence, 2), i.verification_status, i.message_id or "", i.explanation])

    # Sheet 3: Correlations
    ws3 = wb.create_sheet("Correlations")
    style_header(ws3, ["Match Type", "ID Type", "Shared Value", "Strength", "Review Status", "Explanation"])
    for r in bundle["rels"]:
        ws3.append([r.match_type, r.shared_id_type, r.shared_value, round(r.strength_score, 2), r.review_status, r.explanation])

    # Sheet 4: Fraud Findings
    ws4 = wb.create_sheet("Fraud Patterns")
    style_header(ws4, ["Category", "Title", "Confidence", "Status", "Explanation"])
    for fd in bundle["findings"]:
        ws4.append([fd.pattern_category, fd.title, round(fd.confidence, 2), fd.verification_status, fd.explanation])

    # Sheet 5: Evidence SHA-256
    ws5 = wb.create_sheet("Evidence SHA256")
    style_header(ws5, ["Evidence Ref", "Source Type", "Platform", "Title", "Status", "SHA-256", "AI Summary (Separate)"])
    for ev in bundle["evidences"]:
        ws5.append([ev.evidence_ref, ev.source_type, ev.platform_key, ev.title, ev.verification_status, ev.sha256_hash, ev.ai_summary])

    # Sheet 6: Profiles
    ws6 = wb.create_sheet("Suspect Profiles")
    style_header(ws6, ["Platform", "Account", "Fraud Category", "Risk Indicator", "Status", "Contacts", "Payments", "Websites"])
    for p in bundle["profiles"]:
        ws6.append([
            p.platform_key, p.account_identifier, p.possible_fraud_category, p.risk_indicator, p.verification_status,
            ", ".join(json.loads(p.contact_identifiers_json or "[]")),
            ", ".join(json.loads(p.payment_identifiers_json or "[]")),
            ", ".join(json.loads(p.associated_websites_json or "[]")),
        ])

    wb.save(out_path)
    digest = _sha256_file(out_path)
    report = InvestigationReport(
        report_ref=report_ref,
        case_id=case.id,
        title=f"Case Export XLSX — {case.case_ref}",
        format="xlsx",
        file_path=str(out_path),
        file_size_bytes=out_path.stat().st_size,
        sha256_hash=digest,
        investigator_remarks=remarks,
        recommended_followup=followup,
        generated_by=investigator_name,
    )
    db.add(report)
    db.flush()
    log_audit(db, action="report_generated", entity_type="investigation_report", entity_id=report.id, case_id=case.id, details={"report_ref": report_ref, "format": "xlsx", "sha256": digest}, actor_name=investigator_name)
    return report
