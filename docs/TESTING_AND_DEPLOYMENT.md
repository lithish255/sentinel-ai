# Sentinel AI — Testing & Deployment Guide

## Production Deployment (PostgreSQL + Reverse Proxy)
1. Provision PostgreSQL 15+ and create database `sentinel_ai`.
2. Copy `backend/.env.example` to `backend/.env` and set:
   - `SENTINEL_ENV=production`
   - `SENTINEL_SECRET_KEY=<strong-random-64-char-hex>`
   - `DATABASE_URL=postgresql+psycopg://user:pass@db-host:5432/sentinel_ai`
   - Install optional driver: `pip install "psycopg[binary]>=3.2.0"`
   - Configure official API keys (`TELEGRAM_BOT_TOKEN`, `WHATSAPP_ACCESS_TOKEN`, `OPENAI_API_KEY` / `GEMINI_API_KEY`, etc.) and `SENTINEL_BASE_URL=https://your-domain`.
3. Build frontend:
   ```powershell
   cd frontend && npm ci && npm run build
   ```
4. Start backend behind HTTPS (Nginx/Caddy/IIS):
   ```powershell
   cd backend && uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
   ```

## Automated End-to-End Test Suite
Run `backend/test_e2e.py` to verify all critical paths:
```powershell
cd sentinel-ai\backend
.\.venv\Scripts\python.exe test_e2e.py
```
Covers: health check, invalid/valid JWT login, live dashboard stats, case creation & authorization, Telegram HMAC webhook rejection & acceptance, WhatsApp Meta schema HMAC webhook acceptance, cross-platform exact match + conflict detection, investigator approve/reject, AnyDesk escalation guardrail, pause/terminate enforcement, NovaDeals & ApexKart HTML + interaction logging, SHA-256 evidence integrity re-verification, PDF/CSV/XLSX export + hash verification, audit log hash-chain integrity, and RBAC enforcement.

## Incomplete / Externally Gated Integrations
To maintain strict honesty per the prompt:
- **Facebook Messenger live DMs**: Requires `META_PAGE_ACCESS_TOKEN` + Meta App Review (`pages_messaging`).
- **Instagram Direct Messages**: Requires Business/Creator account linked to Facebook Page + `instagram_manage_messages`.
- **X (Twitter) DMs**: Requires paid Basic/Pro API v2 tier + OAuth 2.0 DM scopes.
- **Live external Telegram Bot / WhatsApp Cloud API delivery**: Webhook receivers & outbound API clients are implemented; live delivery requires user-supplied bot/phone tokens in `.env`. Without tokens, both operate via genuine HMAC-SHA256 verified Authorized Sandbox Webhook bridges.
- **Optional External LLM**: Defaults to built-in `local:sentinel-adaptive-nlp-v1`; set `LLM_PROVIDER` + API key in `.env` for OpenAI/Gemini/Anthropic.
