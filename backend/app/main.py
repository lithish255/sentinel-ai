from __future__ import annotations

import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import BASE_DIR, settings
from .database import Base, SessionLocal, engine
from .routers import auth_router, cases_router, evidence_router, integrations_router, intel_router
from .services.seed import seed_core, seed_demo_dataset


# Lightweight in-memory sliding-window rate limiter (auth + webhooks)
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
LOGIN_LIMIT_PER_MIN = 20
API_LIMIT_PER_MIN = 240


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_core(db)
        db.commit()
        await seed_demo_dataset(db)
        db.commit()
    finally:
        db.close()
    yield


app = FastAPI(
    title="Sentinel AI — Cybercrime Investigation Platform",
    description=(
        "Agentic AI-Powered Interactive Honeypot for Cybercrime Suspect Identification and Profiling. "
        "Authorized hackathon & educational investigation platform with human-in-the-loop controls."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_and_rate_limit(request: Request, call_next):
    now = time.monotonic()
    client_ip = (
        request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        or (request.client.host if request.client else "unknown")
    )
    path = request.url.path

    if path == "/api/auth/login" and request.method == "POST":
        q = _RATE_BUCKETS[f"login:{client_ip}"]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= LOGIN_LIMIT_PER_MIN:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many login attempts. Please wait a minute and try again."},
            )
        q.append(now)
    elif path.startswith("/api/") and path != "/api/health":
        q = _RATE_BUCKETS[f"api:{client_ip}"]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= API_LIMIT_PER_MIN:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please slow down requests."},
            )
        q.append(now)

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=(self)"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com data:; "
        "img-src 'self' data: https:; "
        "connect-src 'self' https:; "
        "frame-ancestors 'self';"
    )
    if settings.ENV == "production" or request.headers.get("x-forwarded-proto") == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response


@app.exception_handler(Exception)
async def global_exception_handler(_request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An internal server error occurred. Please retry.",
            "error_type": type(exc).__name__,
        },
    )

app.include_router(auth_router.router)
app.include_router(cases_router.router)
app.include_router(integrations_router.router)
app.include_router(intel_router.router)
app.include_router(evidence_router.router)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "Sentinel AI Backend",
        "llm_mode": settings.active_llm_mode,
        "version": "1.0.0",
    }


# Serve compiled React frontend if built
FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith(("api/", "test-sites/")):
            return JSONResponse(status_code=404, content={"detail": f"API endpoint '/{full_path}' not found"})
        candidate = FRONTEND_DIST / full_path
        if candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))

    @app.api_route("/api/{api_path:path}", methods=["POST", "PUT", "PATCH", "DELETE"])
    def missing_api_route(api_path: str):
        return JSONResponse(status_code=404, content={"detail": f"API endpoint '/api/{api_path}' not found"})
