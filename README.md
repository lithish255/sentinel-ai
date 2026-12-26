# Sentinel AI — Agentic AI-Powered Interactive Honeypot Platform

> **Independent Law-Enforcement Cybercrime Investigation Suite** (inspired by professional workflows such as Tamil Nadu Police applications — **no official police logos or government seals are copied**).

Sentinel AI preserves the core mission:

**CONNECT → ENGAGE → ANALYSE → EXTRACT → CORRELATE → VERIFY → PRESERVE → REPORT**

It provides authorized investigators with human-supervised engagement across messaging platforms and authorized e-commerce test storefronts, automated identifier extraction, cross-platform correlation (with interactive relationship graph), cybercrime behaviour analysis, suspect account lead profiling, SHA-256 digital evidence integrity, hash-chained audit logs, and PDF/CSV/XLSX reporting.

## Quick Start (Windows / macOS / Linux)

### 1. Backend (FastAPI + SQLAlchemy)
```powershell
cd sentinel-ai\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# Optional: copy .env.example to .env to configure PostgreSQL, LLM keys, or official Meta/Telegram/X credentials
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend (React + TypeScript + Vite)
Already built into `frontend/dist` and served automatically at **http://127.0.0.1:8000** by FastAPI!

For frontend hot-reload development:
```powershell
cd sentinel-ai\frontend
npm install
npm run dev   # http://localhost:5173 (proxies /api and /test-sites to :8000)
```

### 3. Authorized Evaluation Accounts (RBAC)
| Role | Username | Password | Permissions |
|---|---|---|---|
| Admin | `admin` | `Sentinel@2026` | Full access including user provisioning |
| Lead Investigator | `investigator` | `Investigate@2026` | Cases, authorize, takeover/pause/stop, review, reports |
| Intel Analyst | `analyst` | `Analyze@2026` | View, extract, correlate, review identifiers, reports |

## Key Implemented Capabilities
- **13 Fully Connected Navigation Screens** backed by real database records (`Dashboard`, `Investigation Cases`, `AI Conversation Monitor`, `Platform Integrations`, `Intelligence Extraction`, `Cross-Platform Correlation`, `E-Commerce Analysis`, `Suspect Account Profiles`, `Digital Evidence Centre`, `Fraud Pattern Analysis`, `Investigation Reports`, `Audit Logs`, `Settings & Administration`).
- **Two End-to-End Tested Messaging Webhook Integrations**: Telegram Bot API schema & Meta WhatsApp Business Cloud API schema, protected with HMAC-SHA256 signature verification (`POST /api/webhooks/telegram`, `POST /api/webhooks/whatsapp`, and interactive test dispatcher `/api/sandbox/send`). Official Bot/Cloud API live delivery activates automatically when credentials are set in `.env`.
- **Two Differently Structured Authorized E-Commerce Test Sites**:
  - **NovaDeals** (`/test-sites/novadeals`): Modern card-grid storefront + JSON REST live-chat widget (`/test-sites/novadeals/api/chat`).
  - **ApexKart** (`/test-sites/apexkart`): Classic HTML table catalog + traditional form POST enquiry (`/test-sites/apexkart/enquiry`).
- **Evidentiary Integrity**: Original records are locked and kept strictly separate from AI summaries, hashed with SHA-256 on disk + database, with export bundle hashing and uploaded-file hash verification.
- **Hash-Chained Audit Log**: Every login, case update, AI intervention, review decision, evidence preservation, and report generation is cryptographically linked (`GET /api/audit-logs/verify-chain`).
- **Formal Reports**: PDF (all 12 mandatory sections via ReportLab), XLSX (6-sheet workbook via openpyxl), and CSV exports generated dynamically from live DB records with SHA-256 hashes.

## Ethical & Safety Guardrails
- Authorized test accounts & consenting participants only.
- Never requests passwords, OTPs, CVVs, or executes financial transactions.
- Never bypasses authentication walls, CAPTCHAs, or rate limits.
- All AI outputs are framed as investigative leads — never legal proof.
- Human investigators always retain override, pause, takeover, and termination controls.

## Documentation
- [REQUIREMENTS_CHECKLIST.md](docs/REQUIREMENTS_CHECKLIST.md)
- [API_INTEGRATIONS.md](docs/API_INTEGRATIONS.md)
- [TESTING_AND_DEPLOYMENT.md](docs/TESTING_AND_DEPLOYMENT.md)
- [HACKATHON_DEMO_GUIDE.md](docs/HACKATHON_DEMO_GUIDE.md)
