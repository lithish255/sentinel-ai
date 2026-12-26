# Sentinel AI — Requirements Checklist

Derived from the **Master Development Prompt** and **TN Police Hackathon 2026** Problem Statement #3:
*"Agentic AI-Powered Interactive Honeypots for Cybercrime Suspect Identification and Profiling"* (Hosted by Cyber Crime Wing).

> **Note on source files:** No external PDF file or UI reference image files were attached in this session; implementation preserves every requirement from the Master Development Prompt. No official Tamil Nadu Police logos or government seals are copied.

| # | Module / Requirement | Status | Implementation |
|---|---|---|---|
| A | Investigator Dashboard (live DB stats, charts, activity, pending approvals) | Done & Tested | `GET /api/dashboard` + `Dashboard.tsx` |
| B | Case Management (CRUD, unique refs, status, account/site assignments, search, filters, history) | Done & Tested | `/api/cases` + `Cases.tsx` |
| C | Modular Messaging & Platform Integrations (6 platforms + 2 genuine E2E tested HMAC webhook integrations) | Done & Tested (Live APIs gated on `.env` tokens) | `services/connectors/*` + `integrations_router.py` + `Integrations.tsx` |
| D | Adaptive AI Conversation Engine (context-aware, unexpected inputs, approved boundaries, escalation, action logging) | Done & Tested | `services/ai_engine.py` + `ConversationMonitor.tsx` |
| E | E-Commerce Website Integration (2 differently structured authorized test sites, DOM parsing, chat widget & form detection, controlled interaction) | Done & Tested | `services/ecommerce.py` + `services/test_sites.py` (`/test-sites/novadeals`, `/test-sites/apexkart`) + `Ecommerce.tsx` |
| F | AI Investigative Information Extraction (names, phones, emails, handles, URLs, WA/TG, UPI, domains, geo claims; message-linked; 3-class taxonomy) | Done & Tested | `services/extractor.py` + `IntelligenceExtraction.tsx` |
| G | Cross-Platform Correlation + Interactive Relationship Graph (exact vs weak matches, conflicts, approve/reject/review) | Done & Tested | `services/correlation.py` + `CorrelationGraph.tsx` + `Correlation.tsx` |
| H | Cybercrime Behaviour Analysis (6 fraud categories, narratives, payment anomalies, claim shifts, evidence-linked) | Done & Tested | `services/behavior.py` + `FraudAnalysis.tsx` |
| I | Suspect Account Profiling (structured leads, contradictions, evidence refs, verification status) | Done & Tested | `services/profiling.py` + `SuspectProfiles.tsx` |
| J | Digital Evidence Management (immutable originals, SHA-256 hashing, export verification, separate AI summaries, audit events) | Done & Tested | `services/evidence.py` + `EvidenceCentre.tsx` |
| K | Investigation Reports (PDF 12 sections, CSV, XLSX generated from live DB data with SHA-256 digests) | Done & Tested | `services/reports.py` + `Reports.tsx` |
| L | Investigator Controls (approval, objectives/limits, monitoring, takeover, pause/terminate, verification, RBAC, hash-chained audit logs) | Done & Tested | `auth.py`, `audit.py`, `ConversationMonitor.tsx`, `AuditLogs.tsx`, `SettingsAdmin.tsx` |
| 5.1 | AI Explanation Panel | Done & Tested | `AiExplanationPanel.tsx` |
| 5.2 | Investigation Timeline | Done & Tested | `GET /api/cases/{id}/timeline` + `Cases.tsx` |
| 5.3 | Evidence Verification Screen | Done & Tested | `EvidenceCentre.tsx` (re-verify + file upload SHA-256) |
| 5.4 | Integration Health Monitor | Done & Tested | `Integrations.tsx` (`Connected`, `Pending Authorization`, `Restricted`, `Failed`, `Unsupported`) |
| 5.5 | Confidence & Verification Indicators | Done & Tested | `StatusBadge.tsx` (Observed / AI-Suggested / Verified / Rejected) |
| 5.6 | Controlled Demonstration Mode | Done & Tested | `is_demo` flags, scope toggle, & clear Demo vs Live banner |
