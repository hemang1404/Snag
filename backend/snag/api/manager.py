"""Runs checks in the background and keeps their event logs.

The pipeline is synchronous (it waits on subprocesses), so each check's stages run in a worker
thread from a bounded pool; checks beyond the pool size wait their turn. Events emitted from
the worker are numbered, persisted and handed to SSE subscribers on the event loop.

A check pauses at AWAITING_HUMAN holding its sandbox and graph checkpoint in memory; the
person's answers resume it in a worker thread.
"""

from __future__ import annotations

import asyncio
import hashlib
import threading
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from snag import scenarios
from snag.api.settings import Settings
from snag.api.store import Store, now
from snag.models import Answer, Approval, CheckRequest, CheckState, CheckStatus, Severity
from snag.pipeline import graph, runner, stages

TERMINAL = {CheckStatus.DONE, CheckStatus.FAILED, CheckStatus.CANCELLED}
SNAPSHOT_ON = {"status", "finding", "agent_finished", "question", "answer", "verdict", "fatal", "error",
               "cancelled", "approved", "end", "prepared"}


class Conflict(Exception):
    pass


class NotFound(Exception):
    pass


class Rejected(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


@dataclass
class Job:
    id: str
    request: CheckRequest
    events: list[dict] = field(default_factory=list)
    cancelled: threading.Event = field(default_factory=threading.Event)
    lock: threading.Lock = field(default_factory=threading.Lock)
    ctx: stages.Ctx | None = None
    status: str = CheckStatus.CREATED.value
    busy: bool = False
    snapshot: dict | None = None
    waker: asyncio.Event | None = None

    @property
    def done(self) -> bool:
        return self.status in {s.value for s in TERMINAL}


def project(state: CheckState) -> dict:
    """What the UI and API may see. Question sides stay hidden until that question is answered,
    so the person can't tell which option is the agent's change."""
    d = state.model_dump(mode="json", exclude={"observations", "inputs", "input_origin",
                                               "test_literal_calls", "fix_test_calls"})
    answered = {e.question_id for e in state.ledger}
    for q in d["questions"]:
        if q["id"] not in answered:
            q.pop("option_1_side", None)
            q.pop("option_2_side", None)
    d["inputs_per_function"] = {fid: len(v) for fid, v in state.inputs.items()}
    d["open_acknowledgements"] = [f.id for f in state.integrity
                                  if f.severity == Severity.NEEDS_ACK and f.acknowledged is None]
    return d


class Manager:
    def __init__(self, settings: Settings, store: Store):
        self.settings = settings
        self.store = store
        self.jobs: dict[str, Job] = {}
        self.pool = ThreadPoolExecutor(max_workers=settings.max_concurrent, thread_name_prefix="snag-check")
        self.loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop

    def shutdown(self) -> None:
        for job in self.jobs.values():
            job.cancelled.set()
        self.pool.shutdown(wait=False, cancel_futures=True)

    # -------------------------------------------------------------- events

    def _emit(self, job: Job, type_: str, data: dict) -> None:
        """Called from worker threads and the loop."""
        with job.lock:
            seq = len(job.events) + 1
            ev = {"seq": seq, "type": type_, "data": data, "at": now()}
            job.events.append(ev)
            if type_ == "status":
                job.status = data["status"]
        self.store.add_event(job.id, seq, type_, data, ev["at"])
        if type_ in SNAPSHOT_ON:
            self._snapshot(job)
        self._wake(job)

    def _snapshot(self, job: Job) -> None:
        ctx = job.ctx or graph.get(job.id)
        if ctx is None:
            return
        job.snapshot = project(ctx.state)
        self.store.save_state(job.id, job.status, job.snapshot, ctx.state.budget.llm_cost_usd)

    def _wake(self, job: Job) -> None:
        if self.loop is None:
            return

        def wake() -> None:
            old, job.waker = job.waker, asyncio.Event()
            if old is not None:
                old.set()
        try:
            self.loop.call_soon_threadsafe(wake)
        except RuntimeError:  # loop closed during shutdown
            pass

    def waker(self, job: Job) -> asyncio.Event:
        if job.waker is None:
            job.waker = asyncio.Event()
        return job.waker

    # -------------------------------------------------------------- lifecycle

    def config(self) -> stages.Config:
        s = self.settings
        cfg = stages.Config(agent_max_steps=s.agent_max_steps, agent_max_cost_usd=s.agent_max_cost_usd,
                            agent_max_seconds=s.agent_max_seconds)
        since = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
        if self.store.spend_since(since) >= s.daily_spend_cap_usd:
            cfg.agent_disabled_reason = f"the server's daily model budget (${s.daily_spend_cap_usd:.2f}) is used up"
        return cfg

    def rate_limited(self, client: str) -> bool:
        if not self.settings.public_mode:
            return False
        since = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        return self.store.count_since(client, since) >= self.settings.checks_per_hour_per_client

    def submit(self, request: CheckRequest, client: str) -> Job:
        """Validate, rate-limit, then start. Shared by the HTTP API and the MCP server."""
        self.validate(request)
        if self.rate_limited(client):
            raise Rejected(429, f"limit of {self.settings.checks_per_hour_per_client} checks per hour reached")
        return self.start(request, client)

    def validate(self, req: CheckRequest) -> None:
        if req.scenario_id:
            try:
                scenarios.load(req.scenario_id)
            except (KeyError, OSError) as e:
                raise Rejected(404, f"unknown scenario {req.scenario_id}") from e
            return
        if req.repo_id not in scenarios.list_repos():
            raise Rejected(404, f"unknown repo {req.repo_id}")
        if self.settings.public_mode and (self.settings.sandbox or "local") == "local":
            # A custom diff is arbitrary code: only run it in an isolated sandbox.
            raise Rejected(403, "custom changes need an isolated sandbox; this server only runs bundled scenarios")

    def start(self, request: CheckRequest, client: str | None = None) -> Job:
        job = Job(id=uuid.uuid4().hex[:10], request=request)
        self.jobs[job.id] = job
        self.store.create(job.id, request.model_dump(mode="json"), client)
        self._emit(job, "created", {"check_id": job.id, "request": request.model_dump(mode="json")})
        self._emit(job, "status", {"status": CheckStatus.CREATED.value})
        job.busy = True
        self.pool.submit(self._run_start, job)
        return job

    def _run_start(self, job: Job) -> None:
        try:
            if job.cancelled.is_set():
                self._emit(job, "cancelled", {})
                self._emit(job, "status", {"status": CheckStatus.CANCELLED.value})
                return
            job.ctx = runner.start_check(job.request, check_id=job.id, sandbox=self.settings.sandbox,
                                         emit=lambda t, p: self._emit(job, t, p), config=self.config(),
                                         is_cancelled=job.cancelled.is_set)
            st = job.ctx.state.status
            if st != CheckStatus.AWAITING_HUMAN:
                runner.finish_check(job.ctx, [], {}, "system")  # releases the graph thread
            self._after_run(job)
        except Exception as e:  # noqa: BLE001 - e.g. an unknown scenario
            self._emit(job, "error", {"message": str(e), "trace": traceback.format_exc()[-2000:]})
            self._emit(job, "status", {"status": CheckStatus.FAILED.value})
        finally:
            job.busy = False
            self._wake(job)

    def _after_run(self, job: Job) -> None:
        st = job.ctx.state.status
        if job.status != st.value:
            self._emit(job, "status", {"status": st.value})
        if st in TERMINAL:
            self._emit(job, "end", {"status": st.value})

    def answer(self, check_id: str, answers: list[Answer], acks: dict[str, bool], actor: str) -> Job:
        job = self._live(check_id)
        with job.lock:
            if job.busy or job.status != CheckStatus.AWAITING_HUMAN.value:
                raise Conflict(f"check is {job.status}, not waiting for answers")
            qids = {q.id for q in job.ctx.state.questions}
            unknown = [a.question_id for a in answers if a.question_id not in qids]
            if unknown:
                raise Conflict(f"unknown question id(s): {', '.join(unknown)}")
            fids = {f.id for f in job.ctx.state.integrity if f.severity == Severity.NEEDS_ACK}
            bad = [k for k in acks if k not in fids]
            if bad:
                raise Conflict(f"unknown acknowledgement id(s): {', '.join(bad)}")
            job.busy = True
        self.pool.submit(self._run_finish, job, answers, acks, actor)
        return job

    def _run_finish(self, job: Job, answers, acks, actor: str) -> None:
        try:
            runner.finish_check(job.ctx, answers, acks, actor)
            self._after_run(job)
        except Exception as e:  # noqa: BLE001
            self._emit(job, "error", {"message": str(e), "trace": traceback.format_exc()[-2000:]})
            self._emit(job, "status", {"status": CheckStatus.FAILED.value})
            self._emit(job, "end", {"status": CheckStatus.FAILED.value})
        finally:
            job.busy = False
            self._wake(job)

    def cancel(self, check_id: str) -> Job:
        job = self._live(check_id)
        if job.done:
            raise Conflict(f"check is already {job.status}")
        job.cancelled.set()
        self._emit(job, "cancel_requested", {})
        with job.lock:
            waiting = not job.busy and job.ctx is not None and job.status == CheckStatus.AWAITING_HUMAN.value
            if waiting:
                job.busy = True
        if waiting:
            job.ctx.state.status = CheckStatus.CANCELLED
            self._emit(job, "cancelled", {})
            self.pool.submit(self._run_finish, job, [], {}, "system")  # closes the sandbox
        elif job.ctx is not None or graph.get(job.id) is not None:
            ctx = job.ctx or graph.get(job.id)
            if self.settings.sandbox == "docker":
                ctx.sb.close()  # stops whatever is running in the container right now
        return job

    def approve(self, check_id: str, actor: str) -> tuple[Job, str]:
        job = self._live(check_id)
        if job.status != CheckStatus.DONE.value or job.ctx is None:
            raise Conflict("tests can be approved only after the check is done")
        rep = job.ctx.state.report
        if rep is None or not rep.tests_patch:
            raise Conflict("this check produced no verified tests to approve")
        patch = rep.tests_patch
        if job.ctx.state.approval is None:
            job.ctx.state.approval = Approval(actor=actor, patch_hash=hashlib.sha256(patch.encode()).hexdigest()[:16])
            self._emit(job, "approved", job.ctx.state.approval.model_dump(mode="json"))
        return job, patch

    # -------------------------------------------------------------- reads

    def _live(self, check_id: str) -> Job:
        job = self.jobs.get(check_id)
        if job is None:
            if self.store.get(check_id) is not None:
                raise Conflict("this check is from an earlier server run and can no longer change")
            raise NotFound(check_id)
        return job

    def view(self, check_id: str) -> dict:
        job = self.jobs.get(check_id)
        if job is not None:
            if not job.busy and job.ctx is not None:
                job.snapshot = project(job.ctx.state)  # safe: no worker is touching the state
            return {"check_id": job.id, "status": job.status, "live": True,
                    "request": job.request.model_dump(mode="json"), "state": job.snapshot,
                    "last_event": len(job.events)}
        row = self.store.get(check_id)
        if row is None:
            raise NotFound(check_id)
        return {"check_id": row["id"], "status": row["status"], "live": False, "request": row["request"],
                "state": row["state"], "last_event": None}

    def review_url(self, check_id: str) -> str:
        return f"{self.settings.public_url}/check?id={check_id}"
