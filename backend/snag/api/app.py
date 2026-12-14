"""The HTTP API: REST for checks, SSE for live events, and the MCP server mounted at /mcp.

Run: uvicorn snag.api.main:app --port 8000   (from backend/)
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from typing import Annotated

from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, ValidationError

from snag import scenarios
from snag.api.manager import Conflict, Manager, NotFound, Rejected
from snag.api.settings import Settings
from snag.api.store import Store
from snag.models import Answer, CheckRequest

HEARTBEAT_SECONDS = 15.0


class AnswersBody(BaseModel):
    answers: list[Answer] = Field(default=[], max_length=10)
    acknowledgements: dict[str, bool] = {}
    actor: str = Field(default="web user", min_length=1, max_length=80)


class ApproveBody(BaseModel):
    actor: str = Field(default="web user", min_length=1, max_length=80)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    store = Store(settings.database_url)
    manager = Manager(settings, store)

    from snag.api.mcp_server import build_mcp
    mcp = build_mcp(manager)
    mcp_app = mcp.streamable_http_app(streamable_http_path="/mcp", stateless_http=True, json_response=True,
                                      host=settings.host)

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI):
        interrupted = store.mark_interrupted()
        manager.bind_loop(asyncio.get_running_loop())
        if interrupted:
            print(f"snag: marked {interrupted} unfinished check(s) from an earlier run as FAILED")
        async with mcp.session_manager.run():
            yield
        manager.shutdown()
        store.close()

    app = FastAPI(title="Snag", version="0.1.0", lifespan=lifespan,
                  description="Acceptance checks for coding-agent changes.")
    app.state.manager = manager
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                       allow_methods=["GET", "POST"], allow_headers=["*"], expose_headers=["*"])

    def client_of(request: Request) -> str:
        if settings.trust_proxy and (fwd := request.headers.get("x-forwarded-for")):
            return fwd.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def guard(fn, *args):
        try:
            return fn(*args)
        except NotFound as e:
            raise HTTPException(404, f"no check {e}") from e
        except Conflict as e:
            raise HTTPException(409, str(e)) from e
        except Rejected as e:
            raise HTTPException(e.status, str(e)) from e

    # ---------------------------------------------------------------- lists

    @app.get("/api/health")
    def health():
        from snag.agent.llm import agent_mode
        return {"ok": True, "public_mode": settings.public_mode, "agent": agent_mode(),
                "sandbox": settings.sandbox or "local"}

    @app.get("/api/scenarios")
    def list_scenarios():
        return [s.public() | {"has_recorded_agent_run": s.agent_script is not None}
                for s in scenarios.list_scenarios()]

    @app.get("/api/repos")
    def list_repos():
        return scenarios.list_repos()

    @app.get("/api/checks")
    def recent_checks(limit: int = 20):
        return store.recent(min(max(limit, 1), 100))

    # ---------------------------------------------------------------- checks

    @app.post("/api/checks", status_code=201)
    def start_check(request: Request, body: Annotated[dict, Body()]):
        try:
            req = CheckRequest.model_validate(body)
        except ValidationError as e:
            raise HTTPException(422, e.errors(include_url=False, include_context=False)) from e
        job = guard(manager.submit, req, client_of(request))
        return {"check_id": job.id, "status": job.status, "review_url": manager.review_url(job.id)}

    @app.get("/api/checks/{check_id}")
    def get_check(check_id: str):
        return guard(manager.view, check_id)

    @app.get("/api/checks/{check_id}/events")
    async def events(check_id: str, request: Request, after: int | None = None):
        last = after if after is not None else int(request.headers.get("last-event-id") or 0)
        job = manager.jobs.get(check_id)
        if job is None and store.get(check_id) is None:
            raise HTTPException(404, f"no check {check_id}")
        return StreamingResponse(stream(manager, store, check_id, last, request),
                                 media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.post("/api/checks/{check_id}/answers", status_code=202)
    def answer(check_id: str, body: AnswersBody):
        job = guard(manager.answer, check_id, body.answers, body.acknowledgements, body.actor)
        return {"check_id": job.id, "status": "resuming"}

    @app.post("/api/checks/{check_id}/cancel", status_code=202)
    def cancel(check_id: str):
        job = guard(manager.cancel, check_id)
        return {"check_id": job.id, "status": job.status}

    @app.post("/api/checks/{check_id}/retry", status_code=201)
    def retry(check_id: str, request: Request):
        view = guard(manager.view, check_id)
        req = CheckRequest.model_validate(view["request"])
        job = guard(manager.submit, req, client_of(request))
        return {"check_id": job.id, "status": job.status, "review_url": manager.review_url(job.id),
                "retry_of": check_id}

    @app.post("/api/checks/{check_id}/approve-tests")
    def approve(check_id: str, body: ApproveBody):
        job, patch = guard(manager.approve, check_id, body.actor)
        return {"check_id": job.id, "approval": job.ctx.state.approval.model_dump(mode="json"), "tests_patch": patch}

    app.mount("/", mcp_app)  # last, so the API routes above match first; serves /mcp
    return app


async def stream(manager: Manager, store: Store, check_id: str, last: int, request: Request):
    def frame(ev: dict) -> str:
        return f"id: {ev['seq']}\ndata: {json.dumps(ev, default=str)}\n\n"

    yield "retry: 3000\n\n"
    job = manager.jobs.get(check_id)
    if job is None:  # finished in an earlier server run: replay and close
        for ev in store.events(check_id, last):
            yield frame(ev)
        return
    idx = last
    while True:
        waker = manager.waker(job)  # take it before reading, so no event slips between
        while idx < len(job.events):
            ev = job.events[idx]
            idx += 1
            yield frame(ev)
        if job.done and not job.busy:
            return
        if await request.is_disconnected():
            return
        try:
            await asyncio.wait_for(waker.wait(), HEARTBEAT_SECONDS)
        except asyncio.TimeoutError:
            yield ": heartbeat\n\n"

