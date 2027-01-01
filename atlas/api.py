"""Same-origin API for an explicitly local role-switching lab."""

from __future__ import annotations

import hashlib
import json
import secrets
import time
from dataclasses import dataclass
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, Query, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import RequestResponseEndpoint
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .catalog import Catalog
from .config import ROOT, Problem, Role, Settings
from .content import MAX_BYTES
from .engine import Assistant

REPORT_LABELS = {
    "paired-verified": "Handbook · final review · 32",
    "observatory-verified": "Observatory · final review · 24",
    "cooperative-verified": "Cooperative · final review · 24",
    "studio-verified": "Print studio · final review · 24",
    "holdout-verified": "Earlier questions · final · 12",
    "cases-verified": "Development · final · 30",
    "observatory-first": "Observatory · first run · 24",
    "cooperative-first": "Cooperative · first run · 24",
    "paired-checked": "Handbook · units only · 32",
    "cooperative-checked": "Cooperative · units only · 24",
    "studio-checked": "Print studio · units only · 24",
    "holdout-checked": "Earlier cases · units only · 12",
    "cases-checked": "Development · units only · 30",
    "studio-results": "New print studio · 24",
    "paired-results": "Bilingual review · 32",
    "paired-original-hybrid": "Original model · 32",
    "paired-original-retrieval": "Hybrid search only · 32",
    "paired-original-lexical": "Keyword search only · 32",
    "added-regression": "Earlier questions retested · 12",
    "calibration-regression": "Development retested · 30",
    "holdout-results": "Original additional set · 12",
    "reference": "Original calibration · 30",
    "lexical": "Original keywords · 30",
    "initial": "First Qwen run · 30",
    "conservative": "Two-pass 1.7B · 30",
    "large-first": "First 4B run · 30",
}


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class RoleChange(Command):
    role: Role


class Question(Command):
    question: str = Field(min_length=3, max_length=500)


class Proposal(Command):
    fragment_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    note: str = Field(min_length=5, max_length=600)


class Decision(Command):
    decision: Literal["approve", "reject"]
    confirmed: Literal[True]


@dataclass(frozen=True)
class Identity:
    session: str
    role: Role
    csrf: str

    @property
    def creator(self) -> str:
        return self.role + ":" + self.session


def sid(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def actor(request: Request) -> Identity:
    token = request.cookies.get("atlas_session", "")
    catalog: Catalog = request.app.state.catalog
    with catalog.connection() as db:
        row = db.execute(
            "SELECT * FROM sessions WHERE sid=? AND expires_at>?", (sid(token), int(time.time()))
        ).fetchone()
    if row is None:
        raise Problem("session_required", 401)
    if request.method != "GET" and (
        request.headers.get("origin") != str(request.base_url).rstrip("/")
        or not secrets.compare_digest(request.headers.get("x-atlas-csrf", ""), row["csrf"])
    ):
        raise Problem("invalid_csrf", 403)
    return Identity(row["sid"], row["access"], row["csrf"])


Viewer = Annotated[Identity, Depends(actor)]


def create_app(config: Settings | None = None) -> FastAPI:
    settings = config or Settings.environment()
    catalog = Catalog(settings)
    catalog.seed()
    bot = Assistant(catalog)

    app = FastAPI(
        title="AtlasAI · local evidence API",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/openapi.json",
    )
    app.state.catalog = catalog
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.middleware("http")
    async def private_response(request: Request, call_next: RequestResponseEndpoint) -> Response:
        if int(request.headers.get("content-length") or 0) > MAX_BYTES:
            return JSONResponse({"error": "invalid_size"}, 413)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'self'; style-src 'self' 'unsafe-inline'"
        )
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Problem)
    async def on_error(_request: Request, error: Problem) -> JSONResponse:
        return JSONResponse({"error": error.code}, error.status)

    def describe(row: Identity) -> dict[str, Any]:
        return {
            "role": row.role,
            "csrf": row.csrf,
            "search": settings.search,
            "selector": settings.selector,
            "storage": settings.storage,
            "daily_limit": settings.daily_token_limit,
        }

    @app.get("/api/session")
    def session(request: Request, response: Response) -> dict[str, Any]:
        try:
            viewer = actor(request)
        except Problem:
            token = secrets.token_urlsafe(32)
            viewer = Identity(sid(token), "reader", secrets.token_urlsafe(32))
            with catalog.connection(write=True) as db:
                now = int(time.time())
                db.execute("DELETE FROM sessions WHERE expires_at<=?", (now,))
                db.execute(
                    "INSERT INTO sessions VALUES(?,?,?,?)",
                    (viewer.session, viewer.role, viewer.csrf, now + 14400),
                )
            response.set_cookie(
                "atlas_session",
                token,
                max_age=14400,
                httponly=True,
                samesite="strict",
                secure=request.url.scheme == "https",
            )
        return describe(viewer)

    @app.post("/api/session")
    def choose_demo_role(value: RoleChange, viewer: Viewer) -> dict[str, Any]:
        """Explicit local demonstration of two personas, never proof of external identity."""
        replacement = Identity(viewer.session, value.role, secrets.token_urlsafe(32))
        with catalog.connection(write=True) as db:
            changed = db.execute(
                "UPDATE sessions SET access=?,csrf=? WHERE sid=? AND csrf=?",
                (replacement.role, replacement.csrf, viewer.session, viewer.csrf),
            )
            if changed.rowcount != 1:
                raise Problem("invalid_csrf", 403)
        return describe(replacement)

    @app.get("/api/documents")
    def library(viewer: Viewer) -> dict[str, Any]:
        return {"documents": catalog.library(viewer.role)}

    @app.get("/api/documents/{slug}")
    def document(
        slug: str, viewer: Viewer, revision: Annotated[int | None, Query(ge=1)] = None
    ) -> dict[str, Any]:
        return catalog.document(viewer.role, slug, revision)

    @app.get("/api/documents/{slug}/file")
    def original(
        slug: str, viewer: Viewer, revision: Annotated[int | None, Query(ge=1)] = None
    ) -> Response:
        doc = catalog.document(viewer.role, slug, revision)
        raw = catalog.bridge.load(doc["stored_in"], doc["sha256"])
        if hashlib.sha256(raw).hexdigest() != doc["sha256"]:
            raise Problem("corrupt_evidence", 503)
        suffix = {"text/plain": ".txt", "application/pdf": ".pdf", "text/markdown": ".md"}[
            doc["media_type"]
        ]
        return Response(
            content=raw,
            media_type=doc["media_type"],
            headers={
                "Content-Disposition": f'attachment; filename="{doc["slug"]}-v{doc["revision"]}{suffix}"'
            },
        )

    @app.get("/api/fragments/{fragment_id}")
    def open_fragment(fragment_id: str, viewer: Viewer) -> dict[str, Any]:
        return catalog.fragment(viewer.role, fragment_id)

    @app.post(
        "/api/documents/{slug}",
        status_code=201,
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {
                    media: {"schema": {"type": "string", "format": "binary"}}
                    for media in ("text/plain", "text/markdown", "application/pdf")
                },
            }
        },
    )
    async def ingest(
        slug: str,
        request: Request,
        viewer: Viewer,
        title: Annotated[str, Query(min_length=1, max_length=110)],
        category: Annotated[str, Query(min_length=1, max_length=40)] = "Uploaded",
        access: Role = "reader",
        expected_revision: Annotated[int, Query(ge=0)] = 0,
    ) -> dict[str, Any]:
        if viewer.role != "reviewer":
            raise Problem("reviewer_required", 403)
        raw = bytearray()
        async for part in request.stream():
            if len(raw) + len(part) > MAX_BYTES:
                raise Problem("invalid_size", 413)
            raw.extend(part)
        return await run_in_threadpool(
            catalog.ingest,
            slug=slug,
            title=title,
            category=category,
            access=access,
            expected_revision=expected_revision,
            media_type=request.headers.get("content-type", "").split(";")[0],
            raw=bytes(raw),
        )

    @app.post("/api/ask")
    def ask(value: Question, viewer: Viewer) -> dict[str, Any]:
        return bot.ask(viewer.role, viewer.session, value.question)

    @app.get("/api/traces")
    def recent(viewer: Viewer) -> dict[str, Any]:
        return {"items": bot.recent(viewer.session, viewer.role)}

    @app.get("/api/traces/{trace_id}")
    def get_trace(trace_id: str, viewer: Viewer) -> dict[str, Any]:
        return bot.trace(viewer.session, viewer.role, trace_id)

    @app.post("/api/proposals", status_code=201)
    def propose(value: Proposal, viewer: Viewer) -> dict[str, Any]:
        return catalog.propose(viewer.role, viewer.creator, value.fragment_id, value.note)

    @app.get("/api/proposals")
    def proposals(viewer: Viewer) -> dict[str, Any]:
        return {"items": catalog.reviews(viewer.role, viewer.creator)}

    @app.post("/api/proposals/{proposal_id}/decision")
    def decide(proposal_id: str, value: Decision, viewer: Viewer) -> dict[str, Any]:
        status = catalog.decide(viewer.role, viewer.creator, proposal_id, value.decision == "approve")
        return {"status": status}

    @app.get("/api/evaluation")
    def report(viewer: Viewer) -> dict[str, Any]:
        """Measured reference reports only. Never imply they are the current user's traces."""
        reports = {}
        for name in REPORT_LABELS:
            path = ROOT / "eval" / f"{name}.json"
            if path.exists():
                reports[name] = json.loads(path.read_text())
        return {"reports": reports, "labels": {name: REPORT_LABELS[name] for name in reports}}

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {
            "service": "atlasai",
            "search": settings.search,
            "selector": settings.selector,
            "storage": settings.storage,
        }

    if (ROOT / "web/dist/index.html").is_file():
        app.mount("/", StaticFiles(directory=ROOT / "web/dist", html=True), name="web")
    return app
