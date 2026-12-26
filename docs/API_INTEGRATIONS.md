# Sentinel AI — API & Platform Integration Reference

All protected endpoints require `Authorization: Bearer <JWT>` returned by `POST /api/auth/login`.

## Core REST API Endpoints

| Domain | Method & Path | Purpose |
|---|---|---|
| Auth / RBAC | `POST /api/auth/login` | Authenticate user, return JWT + role profile |
| Auth / RBAC | `GET /api/auth/me` | Current user session |
| Auth / RBAC | `GET /api/auth/users` / `POST /api/auth/users` | List / provision users (Admin) |
| Dashboard | `GET /api/dashboard?mode=all\|live\|demo` | Live DB metrics, intel breakdown, fraud counts, health |
| Cases | `GET /api/cases`, `POST /api/cases`, `GET /api/cases/{id}`, `PATCH /api/cases/{id}` | Case CRUD, search & filters |
| Cases | `POST /api/cases/{id}/authorize` | Investigator approves engagement boundaries |
| Cases | `POST /api/cases/{id}/accounts` | Assign authorized account to case |
| Cases | `GET /api/cases/{id}/timeline` | Chronological events, messages, AI actions, identifiers |
| Conversations | `GET /api/conversations`, `GET /api/conversations/{id}` | Threads, immutable messages, AI decisions |
| Controls | `POST /api/conversations/{id}/control` | Switch `ai_auto`, `ai_supervised`, `manual_takeover`, `paused`, `terminated` |
| Controls | `POST /api/conversations/{id}/send-manual` | Investigator manual reply |
| Controls | `POST /api/conversations/{id}/approve-draft/{action_id}` | Approve & send pending AI draft reply |
| Extraction | `GET /api/identifiers`, `PATCH /api/identifiers/{id}` | Filter & verify/reject extracted entities |
| Correlation | `GET /api/correlations`, `POST /api/correlations/run`, `GET /api/correlations/graph`, `PATCH /api/correlations/{id}` | Exact/weak/conflict signals, SVG graph data, investigator approval |
| Fraud Analysis | `GET /api/fraud-findings`, `PATCH /api/fraud-findings/{id}` | 6-category pattern leads & verification |
| Profiling | `GET /api/profiles`, `PATCH /api/profiles/{id}` | Suspect account leads & status |
| E-Commerce | `GET /api/ecommerce`, `POST /api/ecommerce`, `POST /api/ecommerce/{id}/scan`, `POST /api/ecommerce/{id}/interact` | Authorized DOM scan & permitted interaction |
| Evidence | `GET /api/evidence`, `POST /api/evidence/{id}/verify`, `GET /api/evidence/{id}/export`, `POST /api/evidence/verify-upload` | SHA-256 verification & export |
| Reports | `GET /api/reports`, `POST /api/reports/generate`, `GET /api/reports/{id}/download` | PDF / CSV / XLSX generation & download |
| Audit | `GET /api/audit-logs`, `GET /api/audit-logs/verify-chain` | Hash-chained audit log & integrity verify |
| Settings | `GET /api/settings/status`, `POST /api/settings/seed-demo` | Runtime info, credential flags, demo loader |

## Platform Connectors Status & Requirements

| Platform | Default Status | Official Live Requirement |
|---|---|---|
| Telegram (`telegram`) | **Connected** (HMAC Sandbox Bridge — E2E Tested) | Set `TELEGRAM_BOT_TOKEN` & `TELEGRAM_WEBHOOK_SECRET` in `.env` |
| WhatsApp (`whatsapp`) | **Connected** (HMAC Meta Schema Bridge — E2E Tested) | Set `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN` |
| Facebook Messenger (`messenger`) | **Pending Authorization** | Set `META_PAGE_ACCESS_TOKEN` + Meta App Review (`pages_messaging`) |
| Instagram DM (`instagram`) | **Restricted** | Business/Creator account linked to FB Page + `instagram_manage_messages` |
| X / Twitter (`x_twitter`) | **Unsupported (Tier Restricted)** | Paid Basic/Pro X API v2 + OAuth 2.0 `dm.read`/`dm.write` |
| E-Commerce (`ecommerce`) | **Connected** | Controlled DOM inspector + permitted chat/form bridge for approved URLs |

## Optional External LLM Configuration
By default, Sentinel AI runs its built-in **adaptive local NLP response engine** (`local:sentinel-adaptive-nlp-v1`) so zero external API keys are required. To enable an external LLM with structured JSON outputs:
```env
LLM_PROVIDER=gemini   # or openai | anthropic
GEMINI_API_KEY=...
```
