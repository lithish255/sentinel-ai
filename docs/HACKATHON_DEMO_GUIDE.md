# Sentinel AI — Hackathon Demonstration Guide (5–7 Minutes)

This walkthrough demonstrates every mandatory requirement using **authorized test accounts, consenting scenarios, and local test storefronts**.

## Step-by-Step Live Pitch Flow

1. **Sign In & Authority Framing (`Login`)**
   - Log in as `investigator` (`Investigate@2026`).
   - Highlight the deep navy law-enforcement aesthetic, independent shield mark (no copied government seals), and clear **Controlled Evaluation Notice** banner separating `DEMO` from `LIVE` records.

2. **Dashboard Overview (`Dashboard`)**
   - Toggle `All Records` / `Live Only` / `Demo Only` to prove every KPI, chart, and table updates dynamically from SQLite/PostgreSQL — zero hardcoded stats.

3. **Create & Authorize Case (`Investigation Cases`)**
   - Click **New Investigation Case**, create a test case (starts in `pending_approval`).
   - Click **Inspect → Authorize Case** to demonstrate human approval gates and engagement boundaries.

4. **Two Genuine Webhook Integrations (`Platform Integrations`)**
   - Point out honest health statuses: Telegram & WhatsApp (`Connected` via HMAC-SHA256 bridge), Messenger (`Pending Authorization`), Instagram (`Restricted`), X (`Unsupported`), E-Commerce (`Connected`).
   - Send a **Telegram** test message containing a UPI ID (`sharedlive@testupi`), phone, and domain.
   - Switch to **WhatsApp** schema and send a second message mentioning the **same UPI ID** but a **different claimed city**.
   - Show the live response displaying `HMAC Verified: YES`, extracted ID count, correlation count, and adaptive AI response.

5. **AI Controls & Ethical Guardrails (`AI Conversation Monitor`)**
   - Open the thread, show the immutable message SHA-256 tag vs. separate AI summary.
   - Demonstrate switching modes: `AI Auto`, `Supervised`, `Manual Takeover`, `Pause`, and `Terminate`.
   - Show how mentioning `AnyDesk` automatically triggers **Escalation Required** and halts automation.

6. **Intelligence Extraction & AI Explanation Panel (`Intelligence Extraction`)**
   - Filter by `UPI ID` and `Unverified Claim`.
   - Click **Explain** on a finding to open the **AI Explanation Panel** showing why it was extracted, confidence indicator (explicitly NOT proof), and linked original message.

7. **Cross-Platform Correlation & Interactive Graph (`Cross-Platform Correlation`)**
   - Inspect the interactive SVG relationship graph linking platforms → accounts → UPI/phone/domains.
   - Show exact matches (solid dark), weak handle similarities (dashed amber), and conflicting claims (dashed red).
   - Click **Why?**, then **Approve** or **Reject** a match as the investigator.

8. **Two Differently Structured E-Commerce Sites (`E-Commerce Analysis`)**
   - Open **NovaDeals** (modern card-grid + JSON REST chat widget) and **ApexKart** (classic HTML table catalog + POST enquiry form).
   - Send a permitted enquiry inside the UI and show the recorded HTTP 200 response saved straight into Evidence.

9. **Suspect Account Profiles & Fraud Analysis**
   - Open **Suspect Account Profiles** (framed strictly as investigative leads with contradictions & evidence refs).
   - Open **Fraud Pattern Analysis** to show 6-category detection with supporting original messages.

10. **SHA-256 Evidence Verification & Audit Chain (`Digital Evidence Centre` & `Audit Logs`)**
    - Click **Verify** on any evidence record to recompute DB + on-disk SHA-256 hashes live.
    - Export an evidence JSON bundle and test uploading it in the **SHA-256 Verification Screen**.
    - Open **Audit Logs** and click **Verify Audit Hash Chain**.

11. **Professional 12-Section Report (`Investigation Reports`)**
    - Generate and download **PDF**, **XLSX**, and **CSV** reports populated dynamically from the database, each stamped with its own SHA-256 digest.
