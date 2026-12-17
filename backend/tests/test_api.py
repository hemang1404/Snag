"""The HTTP API, SSE stream and MCP endpoint, through FastAPI's test client."""

import json
import time

import pytest
from fastapi.testclient import TestClient

from snag.api.app import create_app
from snag.api.settings import Settings

MCP_HEADERS = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}


def client(**kw) -> TestClient:
    kw.setdefault("database_url", "sqlite://")
    return TestClient(create_app(Settings(host="0.0.0.0", **kw)))


def wait_for(c: TestClient, cid: str, statuses: set[str], timeout: float = 120) -> dict:
    end = time.time() + timeout
    while time.time() < end:
        v = c.get(f"/api/checks/{cid}").json()
        if v["status"] in statuses:
            return v
        time.sleep(0.3)
    raise AssertionError(f"check {cid} stuck in {v['status']}")


def sse(c: TestClient, cid: str, last: int = 0) -> list[dict]:
    out = []
    with c.stream("GET", f"/api/checks/{cid}/events", headers={"Last-Event-ID": str(last)}) as s:
        for line in s.iter_lines():
            if line.startswith("data:"):
                out.append(json.loads(line[5:]))
    return out


def mcp(c: TestClient, method: str, params: dict | None = None) -> dict:
    r = c.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
               headers=MCP_HEADERS)
    assert r.status_code == 200, r.text
    return r.json()


def mcp_tool(c: TestClient, name: str, args: dict) -> dict:
    res = mcp(c, "tools/call", {"name": name, "arguments": args})["result"]
    if res.get("isError"):
        return {"error": res["content"][0]["text"]}
    return res.get("structuredContent") or json.loads(res["content"][0]["text"])


def test_full_flow_questions_answers_approval_and_mcp():
    with client() as c:
        assert [t["name"] for t in mcp(c, "tools/list")["result"]["tools"]] == \
            ["list_scenarios", "start_check", "get_check"]  # no answer or approve tool
        started = mcp_tool(c, "start_check", {"scenario_id": "01_regression"})
        cid = started["check_id"]
        assert started["review_url"].endswith(f"/check?id={cid}")

        v = wait_for(c, cid, {"AWAITING_HUMAN"})
        qs = v["state"]["questions"]
        assert qs and all("option_1_side" not in q for q in qs)  # sides hidden until answered
        waiting = mcp_tool(c, "get_check", {"check_id": cid})
        assert waiting["open_questions"] == len(qs) and "next_step" in waiting

        assert c.post(f"/api/checks/{cid}/approve-tests", json={}).status_code == 409
        assert c.post(f"/api/checks/{cid}/answers",
                      json={"answers": [{"question_id": "nope", "choice": "NOT_SURE"}]}).status_code == 409
        answers = [{"question_id": q["id"],
                    "choice": "OPTION_1" if q["option_1"]["outcome"] == "return" else "OPTION_2"} for q in qs]
        assert c.post(f"/api/checks/{cid}/answers", json={"answers": answers, "actor": "tester"}).status_code == 202

        v = wait_for(c, cid, {"DONE", "FAILED"})
        assert v["state"]["report"]["verdict"] == "DEFECT_FOUND"
        assert all("option_1_side" in q for q in v["state"]["questions"])  # revealed after answering

        events = sse(c, cid)
        seqs = [e["seq"] for e in events]
        assert seqs == list(range(1, len(seqs) + 1)) and events[-1]["type"] == "end"
        tail = sse(c, cid, last=seqs[-3])
        assert [e["seq"] for e in tail] == seqs[-2:]  # Last-Event-ID resumes after the given event

        assert "tests_patch" not in mcp_tool(c, "get_check", {"check_id": cid})  # not before approval
        r = c.post(f"/api/checks/{cid}/approve-tests", json={"actor": "tester"})
        assert r.status_code == 200 and r.json()["tests_patch"].startswith("diff --git")
        assert r.json()["approval"]["actor"] == "tester"
        assert mcp_tool(c, "get_check", {"check_id": cid})["tests_patch"].startswith("diff --git")


def test_cancel_while_waiting_and_retry():
    with client() as c:
        cid = c.post("/api/checks", json={"scenario_id": "01_regression"}).json()["check_id"]
        wait_for(c, cid, {"AWAITING_HUMAN"})
        assert c.post(f"/api/checks/{cid}/cancel").status_code == 202
        v = wait_for(c, cid, {"CANCELLED"}, timeout=30)
        assert v["state"]["report"] is None
        assert sse(c, cid)[-1]["type"] == "end"
        assert c.post(f"/api/checks/{cid}/cancel").status_code == 409

        r = c.post(f"/api/checks/{cid}/retry")
        assert r.status_code == 201 and r.json()["retry_of"] == cid
        new = r.json()["check_id"]
        assert new != cid
        c.post(f"/api/checks/{new}/cancel")  # cancel while running
        assert wait_for(c, new, {"CANCELLED", "FAILED"}, timeout=60)["status"] == "CANCELLED"


def test_public_mode_limits():
    with client(public_mode=True, checks_per_hour_per_client=1) as c:
        diff = c.post("/api/checks", json={"repo_id": "tinyutils", "diff": "x", "task_description": "t"})
        assert diff.status_code == 403  # custom code needs an isolated sandbox
        assert c.post("/api/checks", json={"scenario_id": "nope"}).status_code == 404
        assert c.post("/api/checks", json={}).status_code == 422
        first = c.post("/api/checks", json={"scenario_id": "07_refactor"})
        assert first.status_code == 201
        assert c.post("/api/checks", json={"scenario_id": "07_refactor"}).status_code == 429
        c.post(f"/api/checks/{first.json()['check_id']}/cancel")
        wait_for(c, first.json()["check_id"], {"CANCELLED", "DONE", "FAILED"}, timeout=60)


def test_finished_checks_survive_a_restart(tmp_path):
    db = f"sqlite:///{tmp_path / 'snag.db'}"
    with client(database_url=db) as c:
        cid = c.post("/api/checks", json={"scenario_id": "07_refactor"}).json()["check_id"]
        wait_for(c, cid, {"DONE", "FAILED"})
        before = sse(c, cid)
    with client(database_url=db) as c:
        v = c.get(f"/api/checks/{cid}").json()
        assert v["live"] is False and v["status"] == "DONE" and v["state"]["report"]["verdict"]
        assert [e["seq"] for e in sse(c, cid)] == [e["seq"] for e in before]
        assert c.post(f"/api/checks/{cid}/cancel").status_code == 409
        assert c.get("/api/checks/doesnotexist").status_code == 404


@pytest.mark.parametrize("args", [{}, {"scenario_id": "01_regression", "repo_id": "tinyutils", "diff": "x"}])
def test_mcp_start_check_rejects_bad_requests(args):
    with client() as c:
        assert "error" in mcp_tool(c, "start_check", args)


def test_every_stage_summary_is_small_and_serialisable():
    """The trace view shows these; they must never fail or balloon."""
    import json

    from snag import scenarios
    from snag.human import SimulatedHuman
    from snag.models import CheckRequest
    from snag.pipeline import graph, runner
    sc = scenarios.load("01_regression")
    state, _ = runner.run_check(CheckRequest(scenario_id=sc.id), SimulatedHuman(sc.reference_dir, sc.sim_ack))
    for name in ["prepare", "integrity", "floor", "explore", "cluster", "compile", "report"]:
        out = graph._stage_summary(name, state)
        assert out and len(json.dumps(out)) < 2000, name
    assert graph._stage_summary("report", state)["verdict"] == "DEFECT_FOUND"
