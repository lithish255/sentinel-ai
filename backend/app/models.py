from __future__ import annotations

import datetime as dt
import uuid
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


def new_id() -> str:
    return str(uuid.uuid4())


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    description: Mapped[str] = mapped_column(String(255), default="")
    permissions_json: Mapped[str] = mapped_column(Text, default="[]")

    users: Mapped[list["User"]] = relationship(back_populates="role")


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    username: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(160), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    badge_number: Mapped[str] = mapped_column(String(60), default="")
    unit: Mapped[str] = mapped_column(String(120), default="Cyber Crime Investigation Unit")
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role_id: Mapped[str] = mapped_column(ForeignKey("roles.id"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)
    last_login_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)

    role: Mapped["Role"] = relationship(back_populates="users")


class Case(Base):
    __tablename__ = "cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_ref: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(80), default="general_cyber_fraud")
    status: Mapped[str] = mapped_column(String(40), default="pending_approval", index=True)
    # statuses: draft | pending_approval | active | paused | under_review | completed | closed
    priority: Mapped[str] = mapped_column(String(20), default="medium")  # low | medium | high | critical
    engagement_objective: Mapped[str] = mapped_column(Text, default="")
    engagement_limits: Mapped[str] = mapped_column(Text, default="No OTP/password requests. No financial transactions. No personal data submission. Escalate threats immediately.")
    assigned_investigator_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id"), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    authorized_by: Mapped[str] = mapped_column(String(160), default="")
    authorized_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    conversations: Mapped[list["Conversation"]] = relationship(back_populates="case", cascade="all, delete-orphan")
    events: Mapped[list["CaseEvent"]] = relationship(back_populates="case", cascade="all, delete-orphan")
    websites: Mapped[list["EcommerceSite"]] = relationship(back_populates="case", cascade="all, delete-orphan")


class CaseEvent(Base):
    __tablename__ = "case_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    actor: Mapped[str] = mapped_column(String(120), default="system")
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)

    case: Mapped["Case"] = relationship(back_populates="events")


class ConnectedPlatform(Base):
    __tablename__ = "connected_platforms"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    platform_key: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    # telegram | telegram_sandbox | whatsapp | whatsapp_sandbox | messenger | instagram | x_twitter | ecommerce
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    connector_type: Mapped[str] = mapped_column(String(40), default="official_api")
    # official_api | authorized_sandbox_webhook | controlled_browser
    status: Mapped[str] = mapped_column(String(40), default="pending_authorization")
    # connected | pending_authorization | restricted | failed | unsupported
    is_live_api: Mapped[bool] = mapped_column(Boolean, default=False)
    webhook_url: Mapped[str] = mapped_column(String(255), default="")
    last_error: Mapped[str] = mapped_column(Text, default="")
    permission_notes: Mapped[str] = mapped_column(Text, default="")
    capabilities_json: Mapped[str] = mapped_column(Text, default="[]")
    messages_received: Mapped[int] = mapped_column(Integer, default=0)
    messages_sent: Mapped[int] = mapped_column(Integer, default=0)
    last_checked_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    last_message_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)

    accounts: Mapped[list["PlatformAccount"]] = relationship(back_populates="platform")


class PlatformAccount(Base):
    __tablename__ = "platform_accounts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    platform_id: Mapped[str] = mapped_column(ForeignKey("connected_platforms.id"), nullable=False)
    case_id: Mapped[Optional[str]] = mapped_column(ForeignKey("cases.id"), nullable=True)
    account_handle: Mapped[str] = mapped_column(String(160), nullable=False)
    display_label: Mapped[str] = mapped_column(String(160), default="")
    account_role: Mapped[str] = mapped_column(String(40), default="authorized_test_account")
    # authorized_test_account | external_test_subject
    external_id: Mapped[str] = mapped_column(String(160), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)

    platform: Mapped["ConnectedPlatform"] = relationship(back_populates="accounts")


class Conversation(Base):
    __tablename__ = "conversations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), nullable=False, index=True)
    platform_id: Mapped[str] = mapped_column(ForeignKey("connected_platforms.id"), nullable=False)
    authorized_account_id: Mapped[Optional[str]] = mapped_column(ForeignKey("platform_accounts.id"), nullable=True)
    external_thread_id: Mapped[str] = mapped_column(String(160), default="", index=True)
    counterparty_handle: Mapped[str] = mapped_column(String(160), nullable=False)
    counterparty_display_name: Mapped[str] = mapped_column(String(160), default="")
    mode: Mapped[str] = mapped_column(String(30), default="ai_supervised")
    # ai_auto | ai_supervised | manual_takeover | paused | terminated
    approval_status: Mapped[str] = mapped_column(String(30), default="approved")
    # pending | approved | rejected
    objective: Mapped[str] = mapped_column(Text, default="")
    max_ai_turns: Mapped[int] = mapped_column(Integer, default=20)
    ai_turns_used: Mapped[int] = mapped_column(Integer, default=0)
    escalation_required: Mapped[bool] = mapped_column(Boolean, default=False)
    escalation_reason: Mapped[str] = mapped_column(Text, default="")
    ai_summary: Mapped[str] = mapped_column(Text, default="")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    case: Mapped["Case"] = relationship(back_populates="conversations")
    platform: Mapped["ConnectedPlatform"] = relationship()
    messages: Mapped[list["Message"]] = relationship(back_populates="conversation", cascade="all, delete-orphan")


class Message(Base):
    """Immutable original communication record (separate from AI summaries)."""
    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), nullable=False, index=True)
    external_message_id: Mapped[str] = mapped_column(String(160), default="")
    direction: Mapped[str] = mapped_column(String(20), nullable=False)  # inbound | outbound
    sender_type: Mapped[str] = mapped_column(String(30), nullable=False)  # external_subject | ai_agent | investigator | system
    sender_handle: Mapped[str] = mapped_column(String(160), default="")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    attachments_json: Mapped[str] = mapped_column(Text, default="[]")
    raw_payload_json: Mapped[str] = mapped_column(Text, default="{}")
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)  # SHA-256 of canonical message record
    is_immutable: Mapped[bool] = mapped_column(Boolean, default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    timestamp: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow, index=True)

    conversation: Mapped["Conversation"] = relationship(back_populates="messages")


class ExtractedIdentifier(Base):
    __tablename__ = "extracted_identifiers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), nullable=False, index=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), nullable=False, index=True)
    message_id: Mapped[Optional[str]] = mapped_column(ForeignKey("messages.id"), nullable=True, index=True)
    platform_key: Mapped[str] = mapped_column(String(60), default="")
    id_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    # name_alias | phone | email | username | profile_url | whatsapp_id | telegram_id | upi_id | payment_id | url | domain | geo_claim | organisation | other
    value: Mapped[str] = mapped_column(String(300), nullable=False)
    normalized_value: Mapped[str] = mapped_column(String(300), nullable=False, index=True)
    classification: Mapped[str] = mapped_column(String(30), default="directly_observed")
    # directly_observed | unverified_claim | ai_inference
    confidence: Mapped[float] = mapped_column(Float, default=0.8)  # 0.0-1.0 indicator, NOT proof
    explanation: Mapped[str] = mapped_column(Text, default="")
    source_excerpt: Mapped[str] = mapped_column(Text, default="")
    verification_status: Mapped[str] = mapped_column(String(30), default="ai_suggested")
    # observed | ai_suggested | verified | rejected
    reviewed_by: Mapped[str] = mapped_column(String(120), default="")
    reviewed_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)


class AccountRelationship(Base):
    __tablename__ = "account_relationships"
    __table_args__ = (
        UniqueConstraint("source_conversation_id", "target_conversation_id", "shared_value", "match_type", name="uq_rel_pair_val"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), nullable=False, index=True)
    source_conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), nullable=False)
    target_conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), nullable=False)
    match_type: Mapped[str] = mapped_column(String(30), nullable=False)
    # exact_match | weak_similarity | conflict
    shared_id_type: Mapped[str] = mapped_column(String(50), default="")
    shared_value: Mapped[str] = mapped_column(String(300), default="")
    strength_score: Mapped[float] = mapped_column(Float, default=0.5)
    explanation: Mapped[str] = mapped_column(Text, default="")
    supporting_message_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    caveat_note: Mapped[str] = mapped_column(
        Text,
        default="Shared identifiers indicate a possible investigative link only — not proof that both accounts belong to the same individual.",
    )
    review_status: Mapped[str] = mapped_column(String(30), default="pending")
    # pending | approved | rejected | needs_review
    reviewed_by: Mapped[str] = mapped_column(String(120), default="")
    reviewed_notes: Mapped[str] = mapped_column(Text, default="")
    reviewed_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)


class SuspectProfile(Base):
    """Structured investigative lead profile (NOT a proven real-world identity)."""
    __tablename__ = "suspect_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), nullable=False, index=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), unique=True, nullable=False)
    platform_key: Mapped[str] = mapped_column(String(60), default="")
    account_identifier: Mapped[str] = mapped_column(String(160), nullable=False)
    disclosed_names_json: Mapped[str] = mapped_column(Text, default="[]")
    contact_identifiers_json: Mapped[str] = mapped_column(Text, default="[]")
    payment_identifiers_json: Mapped[str] = mapped_column(Text, default="[]")
    associated_websites_json: Mapped[str] = mapped_column(Text, default="[]")
    related_test_accounts_json: Mapped[str] = mapped_column(Text, default="[]")
    possible_fraud_category: Mapped[str] = mapped_column(String(80), default="unclassified")
    key_findings_json: Mapped[str] = mapped_column(Text, default="[]")
    cross_platform_matches_json: Mapped[str] = mapped_column(Text, default="[]")
    contradictions_json: Mapped[str] = mapped_column(Text, default="[]")
    evidence_refs_json: Mapped[str] = mapped_column(Text, default="[]")
    verification_status: Mapped[str] = mapped_column(String(30), default="unverified_lead")
    # unverified_lead | under_review | investigator_verified | dismissed
    risk_indicator: Mapped[str] = mapped_column(String(20), default="medium")
    notes: Mapped[str] = mapped_column(Text, default="")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class FraudFinding(Base):
    __tablename__ = "fraud_findings"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), nullable=False, index=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), nullable=False, index=True)
    pattern_category: Mapped[str] = mapped_column(String(60), nullable=False)
    # investment_fraud | fake_employment | task_fraud | fraudulent_ecommerce | customer_care_impersonation | loan_financial_fraud
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    indicators_json: Mapped[str] = mapped_column(Text, default="[]")
    repeated_narratives_json: Mapped[str] = mapped_column(Text, default="[]")
    payment_requests_json: Mapped[str] = mapped_column(Text, default="[]")
    claim_changes_json: Mapped[str] = mapped_column(Text, default="[]")
    supporting_message_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    explanation: Mapped[str] = mapped_column(Text, default="")
    verification_status: Mapped[str] = mapped_column(String(30), default="ai_suggested")
    # ai_suggested | verified | rejected
    reviewed_by: Mapped[str] = mapped_column(String(120), default="")
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)


class EcommerceSite(Base):
    __tablename__ = "ecommerce_sites"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[Optional[str]] = mapped_column(ForeignKey("cases.id"), nullable=True, index=True)
    site_name: Mapped[str] = mapped_column(String(160), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    layout_type: Mapped[str] = mapped_column(String(80), default="unknown")
    is_authorized: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(40), default="discovered")
    products_json: Mapped[str] = mapped_column(Text, default="[]")
    seller_info_json: Mapped[str] = mapped_column(Text, default="{}")
    communication_interfaces_json: Mapped[str] = mapped_column(Text, default="[]")
    extracted_contacts_json: Mapped[str] = mapped_column(Text, default="[]")
    interactions_json: Mapped[str] = mapped_column(Text, default="[]")
    snapshot_hash: Mapped[str] = mapped_column(String(64), default="")
    analysis_notes: Mapped[str] = mapped_column(Text, default="")
    last_scanned_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)

    case: Mapped[Optional["Case"]] = relationship(back_populates="websites")


class EvidenceRecord(Base):
    """Preserved original evidence with SHA-256 verification and separate AI summary field."""
    __tablename__ = "evidence_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    evidence_ref: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(40), nullable=False)
    # message | conversation_export | website_snapshot | website_interaction | ai_action | report_export
    source_id: Mapped[str] = mapped_column(String(120), default="")
    platform_key: Mapped[str] = mapped_column(String(60), default="")
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    original_payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    ai_summary: Mapped[str] = mapped_column(Text, default="")  # Kept strictly separate from original_payload_json
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    storage_path: Mapped[str] = mapped_column(String(400), default="")
    verification_status: Mapped[str] = mapped_column(String(30), default="verified_intact")
    # verified_intact | tampered | pending_check
    last_verified_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    exported_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)
    preserved_by: Mapped[str] = mapped_column(String(120), default="system")
    is_locked: Mapped[bool] = mapped_column(Boolean, default=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)


class AIAction(Base):
    __tablename__ = "ai_actions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), nullable=False, index=True)
    conversation_id: Mapped[Optional[str]] = mapped_column(ForeignKey("conversations.id"), nullable=True, index=True)
    action_type: Mapped[str] = mapped_column(String(50), nullable=False)
    # reply_generated | reply_sent | reply_drafted | extraction | correlation | fraud_analysis | escalation | boundary_block | website_analysis
    model_used: Mapped[str] = mapped_column(String(80), default="local:sentinel-adaptive-nlp-v1")
    decision_summary: Mapped[str] = mapped_column(Text, nullable=False)
    reasoning: Mapped[str] = mapped_column(Text, default="")
    boundary_check: Mapped[str] = mapped_column(String(30), default="passed")  # passed | escalated | blocked
    supporting_message_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="executed")  # executed | pending_approval | rejected
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)


class InvestigatorApproval(Base):
    __tablename__ = "investigator_approvals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), nullable=False, index=True)
    approval_type: Mapped[str] = mapped_column(String(50), nullable=False)
    # case_engagement | ai_reply | relationship_match | ecommerce_interaction | manual_takeover | pause_stop
    target_type: Mapped[str] = mapped_column(String(40), default="")
    target_id: Mapped[str] = mapped_column(String(80), default="")
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending", index=True)
    # pending | approved | rejected
    requested_by: Mapped[str] = mapped_column(String(120), default="ai_agent")
    decided_by: Mapped[str] = mapped_column(String(120), default="")
    decision_notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)
    decided_at: Mapped[Optional[dt.datetime]] = mapped_column(DateTime, nullable=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    actor_user_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True)
    actor_name: Mapped[str] = mapped_column(String(120), default="system")
    actor_role: Mapped[str] = mapped_column(String(50), default="system")
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(50), default="")
    entity_id: Mapped[str] = mapped_column(String(80), default="")
    case_id: Mapped[Optional[str]] = mapped_column(String(36), nullable=True, index=True)
    details_json: Mapped[str] = mapped_column(Text, default="{}")
    ip_address: Mapped[str] = mapped_column(String(60), default="internal")
    prev_hash: Mapped[str] = mapped_column(String(64), default="0" * 64)
    entry_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow, index=True)


class InvestigationReport(Base):
    __tablename__ = "investigation_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    report_ref: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    format: Mapped[str] = mapped_column(String(10), nullable=False)  # pdf | csv | xlsx
    file_path: Mapped[str] = mapped_column(String(400), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    investigator_remarks: Mapped[str] = mapped_column(Text, default="")
    recommended_followup: Mapped[str] = mapped_column(Text, default="")
    generated_by: Mapped[str] = mapped_column(String(120), default="investigator")
    generated_at: Mapped[dt.datetime] = mapped_column(DateTime, default=utcnow)
