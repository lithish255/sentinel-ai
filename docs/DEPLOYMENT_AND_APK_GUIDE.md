# Sentinel AI — Production Cloud Deployment & Android APK Guide

> **Verified Stack Audit:**
> - **Frontend:** React 18 + TypeScript + Vite (`frontend/`)
> - **Backend:** **Python (FastAPI + SQLAlchemy + ReportLab + OpenPyXL + BeautifulSoup4)** (`backend/`) — *not Node.js/Express*
> - **Database:** SQLAlchemy (`sqlite:///./sentinel_ai.db` locally; **PostgreSQL-ready** via `DATABASE_URL` with `psycopg[binary]` enabled and automatic `postgres://` → `postgresql+psycopg://` normalization)
> - **Android Wrapper:** **Capacitor Android** (`in.sentinelai.cybercrime`) generated at `frontend/android/`
>
> FastAPI already serves the compiled React SPA (`frontend/dist`), all `/api/*` endpoints, and both authorized test storefronts (`/test-sites/novadeals`, `/test-sites/apexkart`) from a **single origin** — eliminating CORS complexity on the web deployment!

---

## 1. Local Device & Software Environment Audit

| Component | Detected on Your Machine | Sufficient? |
|---|---|---|
| OS | Windows 11 Home (64-bit) | Yes |
| CPU | Intel Core i5-13420H (8 cores / 12 threads) | Yes |
| RAM | 15.7 GB total (~5.4 GB free) | Yes |
| Storage | 540.8 GB free / 817.1 GB total | Yes |
| Node.js / npm | `v26.15.1` / `11.21.3` | Installed |
| Python | `3.15.3` | Installed (Render pinned to `3.12.7` in `render.yaml`) |
| Git | `2.56.1.windows.2` | Installed |
| Java JDK (`java`/`javac`) | **Missing** | Needed *only* for local APK build (cloud build uses GitHub Actions) |
| Android SDK / `adb` | **Missing** | Needed *only* for local APK build (cloud build uses GitHub Actions) |
| GitHub CLI (`gh`) | Missing (Optional) | Optional |

### Recommended Software Breakdown
- **Mandatory (for fastest tomorrow-deadline launch):**
  - Git (already installed) + free **GitHub** account (https://github.com)
  - Free **Neon PostgreSQL** account (https://neon.tech) — no credit card
  - Free **Render** account (https://render.com) — no credit card for Free web service
  - Physical **Android smartphone** for final APK install test
- **Optional (only if building APK locally on laptop instead of GitHub Actions):**
  - Eclipse Temurin **JDK 21** (required by Capacitor 9 / AGP 9.4): https://adoptium.net/temurin/releases/?version=21
  - **Android Studio** (includes Android SDK & build tools): https://developer.android.com/studio
  - **VS Code**: https://code.visualstudio.com
  - **Postman**: https://www.postman.com/downloads/

---

## 2. Verified Free Cloud Hosting Selection (2026 Limits)

| Layer | Recommended Service | Free Limits & Behavior | Important Caveat |
|---|---|---|---|
| **Backend + SPA + Test Sites** | **Render Free Web Service** (`render.yaml` ready) | $0/mo, 512 MB RAM, 750 hrs/mo, 5 GB bandwidth, auto HTTPS/SSL, free `*.onrender.com` URL | Sleeps after **15 min idle**; first request takes **30–60s cold start** |
| **PostgreSQL Database** | **Neon Free Tier** | $0/mo, **1 GB storage**, 100 CU-hrs/mo, 5 GB egress, **never expires** | Compute scales to zero after 5 min idle (1–2s wake-up) |
| *Alternative DB (avoid for >30d)* | Render Free Postgres | 1 GB storage, does not sleep | **Deleted after 30 days** unless upgraded |
| *Alternative DB* | Supabase Free Tier | 500 MB storage + Auth/Storage | **Pauses after 7 days** of zero activity (manual restore) |
| *Optional Split Frontend* | Cloudflare Pages / Vercel | Cloudflare: unlimited static bandwidth, commercial OK. Vercel: 100 GB/mo, non-commercial only | Not required because Render serves `frontend/dist` directly from the same HTTPS origin |

**Recommendation for Tomorrow's Hackathon:** **Render Free Web Service + Neon PostgreSQL Free**. Zero credit card, persistent database that never expires in 30 days, automatic HTTPS, and one clean URL for judges (e.g., `https://sentinel-ai-hackathon.onrender.com`).

> **Hackathon Judge Tip:** Open your Render URL **2 minutes before** judges test it so the free container wakes up and responds instantaneously!

---

## 3. Step-by-Step Cloud Deployment (10 Minutes)

### Step A — Create Neon PostgreSQL Database
1. Sign up at https://neon.tech → **Create Project** (name: `sentinel-ai`, region: Singapore / nearest).
2. Copy the **Connection String** (starts with `postgresql://...sslmode=require`).
   - Sentinel AI's `backend/app/database.py` automatically converts `postgres://` / `postgresql://` to `postgresql+psycopg://`!

### Step B — Push Code to GitHub
```powershell
cd C:\Users\lithi\.gemini\antigravity\scratch\sentinel-ai
git init
git add .
git commit -m "Sentinel AI production deploy + Capacitor Android"
git branch -M main
git remote add origin https://github.com/<YOUR_USERNAME>/sentinel-ai.git
git push -u origin main
```

### Step C — Deploy on Render Using `render.yaml`
1. Go to https://dashboard.render.com → **New +** → **Blueprint**.
2. Connect your GitHub repo `sentinel-ai` (Render automatically detects [render.yaml](../render.yaml)).
3. Fill in the prompted environment variables:
   - `DATABASE_URL` = *(paste your Neon connection string)*
   - `SENTINEL_BASE_URL` = *(your assigned URL, e.g. `https://sentinel-ai-hackathon.onrender.com` — update after creation if Render adds a suffix)*
4. Click **Apply**. Wait ~3–5 minutes for build + `GET /api/health` check.
5. Open your live URL → verify login (`investigator` / `Investigate@2026`), Dashboard charts, `HALT AI`, NovaDeals, ApexKart, and Evidence SHA-256 verification.

---

## 4. Generating the Real Installable Android APK (Two Options)

The native **Capacitor Android** project is already generated in `frontend/android/` with:
- Package ID: `in.sentinelai.cybercrime`
- App Name: `Sentinel AI`
- Splash Screen & Status Bar color: `#0b2342` (Kavalan Navy)
- Android hardware **Back button** navigation + **Offline detection banner** + HTTPS-only (`cleartext: false`)

### Option 1 (Recommended — No 5 GB Android Studio Download Needed): GitHub Actions Cloud Build
Workflow ready at [.github/workflows/build-android-apk.yml](../.github/workflows/build-android-apk.yml)!

1. Open your GitHub repo → **Actions** tab → **Build Sentinel AI Android APK**.
2. Click **Run workflow** → paste your live Render URL (e.g. `https://sentinel-ai-hackathon.onrender.com`).
3. Wait ~4 minutes for the green checkmark.
4. Download **`SentinelAI-Debug-APK`** artifact → unzip → you have **`app-debug.apk`**, ready to install on any Android phone!
5. *(Optional Signed Release APK)* Generate a keystore once (`keytool -genkey -v -keystore sentinel-release.jks -keyalg RSA -keysize 2048 -validity 10000 -alias sentinel`), base64-encode it into GitHub repo secrets:
   - `ANDROID_KEYSTORE_BASE64`
   - `ANDROID_KEYSTORE_PASSWORD`
   - `ANDROID_KEY_ALIAS`
   - `ANDROID_KEY_PASSWORD`
   Re-run the workflow → download **`SentinelAI-Release-APK`** (`app-release.apk`).

### Option 2 (Local Build on Your Windows Laptop)
After installing **Temurin JDK 21** and **Android Studio** (with Android SDK API 37 / build-tools):
```powershell
cd C:\Users\lithi\.gemini\antigravity\scratch\sentinel-ai\frontend
$env:VITE_API_BASE_URL="https://sentinel-ai-hackathon.onrender.com"
npm run build
npx cap sync android
cd android
.\gradlew.bat assembleDebug
```
Output APK: `frontend\android\app\build\outputs\apk\debug\app-debug.apk`

---

## 5. Installing the APK on Any Android Phone
1. Transfer `app-debug.apk` (or `app-release.apk`) to the Android device (USB / Drive / WhatsApp).
2. Tap the `.apk` file → if prompted, allow **Install unknown apps** for your file manager/browser.
3. Tap **Install** → **Open** **Sentinel AI**.
4. Confirm it launches over HTTPS directly against your Render cloud URL (no laptop or localhost needed!).

---

## 6. Security Hardening Implemented in This Audit
- **Security headers middleware:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy`, `Permissions-Policy`, and `Strict-Transport-Security` (HSTS) over HTTPS.
- **Sliding-window rate limiting:** `20 req/min` on `POST /api/auth/login` and `240 req/min` on `/api/*`.
- **Upload size guard:** `POST /api/evidence/verify-upload` capped at `10 MB` (returns HTTP `413`).
- **Global exception handler:** Prevents raw stack traces from leaking in production.
- **PostgreSQL URL normalizer:** Handles `postgres://` / `postgresql://` seamlessly with `psycopg3` + `pool_recycle=300`.
- **Secrets isolated:** `.gitignore` blocks `.env`, `*.db`, `*.keystore`, `*.jks`; frontend only reads public `VITE_API_BASE_URL`.
- **Android HTTPS-only:** `cleartext: false`, `allowMixedContent: false`, `webContentsDebuggingEnabled: false`.
