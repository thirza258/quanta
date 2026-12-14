from __future__ import annotations

import os
import time

from fastapi import Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from quanta.core import audit

# POST routes that read their body as a stream under their own size cap (data lab M5).
STREAMED_UPLOADS = frozenset({"/api/v1/data/ingest"})


async def request_guards(request: Request, call_next):
    started = time.perf_counter()
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        origin = request.headers.get("origin")
        allowed = set(
            os.getenv(
                "ALLOWED_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173,http://localhost:8080,http://127.0.0.1:8080",
            ).split(",")
        )
        if origin and origin not in allowed:
            return JSONResponse({"detail": "Origin is not allowed."}, status_code=403)
        # A streamed upload route enforces its owner's own cap while it reads the body;
        # buffering it here would cap it at 1.5 MB and hold it in memory twice.
        if request.url.path not in STREAMED_UPLOADS:
            if int(request.headers.get("content-length", "0") or 0) > 1500000:
                return JSONResponse({"detail": "Request is too large."}, status_code=413)
            body = await request.body()
            if len(body) > 1500000:
                return JSONResponse({"detail": "Request is too large."}, status_code=413)
    response = await call_next(request)
    if audit.audited(request.method, request.url.path):
        await run_in_threadpool(audit.write, audit.event_of(request, response.status_code, started))
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    if request.url.path.startswith(
        (
            "/api/v1/auth",
            "/api/v1/workspace",
            "/api/v1/exams",
            "/api/v1/simulator",
            "/api/v1/assistant",
            "/api/v1/certificates",
            "/api/v1/research",
            "/api/v1/data",
            "/api/v1/risk",
            "/api/v1/contracts",
        )
    ):
        response.headers["Cache-Control"] = "no-store"
    return response
