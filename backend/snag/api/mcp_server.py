"""MCP server: lets a coding agent (e.g. Claude Code) submit its own change for a check.

Served over streamable HTTP at /mcp by the API process, so checks started here show up in the
web UI and share the same manager, limits and database.

There is deliberately no tool to answer questions, acknowledge findings or approve tests:
an agent must not be able to sign off on its own work. Those happen at review_url, by a person.
"""

from __future__ import annotations

from typing import Literal

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from snag import scenarios
from snag.api.manager import Conflict, Manager, NotFound, Rejected
from snag.models import CheckRequest, TaskType

INSTRUCTIONS = """\
Snag checks a code change before a person accepts it: it verifies the test results can be \
trusted, explores behaviour the tests don't pin down, and asks the person at most three \
questions. Start a check with start_check, then poll get_check every 10-20 seconds. When \
status is AWAITING_HUMAN, tell the user that Snag has questions for them and give them the \
review_url. You cannot answer those questions or approve the tests yourself; only the person \
can, in the web UI. Report the final verdict together with its 'does_not_mean' line."""


def build_mcp(manager: Manager) -> MCPServer:
    mcp = MCPServer(name="snag", title="Snag", instructions=INSTRUCTIONS, version="0.1.0")

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
    def list_scenarios() -> list[dict]:
        """List the bundled demo scenarios and the repositories a custom change can target."""
        out = [{"id": s.id, "title": s.title, "repo": s.repo, "task_type": s.task_type, "task": s.task}
               for s in scenarios.list_scenarios()]
        return out + [{"repo": r, "custom_changes": True} for r in scenarios.list_repos()]

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False))
    def start_check(scenario_id: str | None = None, repo_id: str | None = None, diff: str | None = None,
                    task_description: str = "",
                    task_type: Literal["bugfix", "feature", "refactor"] = "bugfix") -> dict:
        """Start a check. Give either scenario_id, or repo_id plus a unified diff of the change and
        the task the change was meant to accomplish. Returns check_id and review_url. Questions are
        answered by a human at review_url; there is no tool for that."""
        try:
            req = CheckRequest(scenario_id=scenario_id, repo_id=repo_id, diff=diff,
                               task_description=task_description, task_type=TaskType(task_type))
        except ValueError as e:
            raise ValueError(f"invalid request: {e}") from e
        try:
            job = manager.submit(req, "mcp")
        except Rejected as e:
            raise ValueError(str(e)) from e
        return {"check_id": job.id, "status": job.status, "review_url": manager.review_url(job.id)}

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
    def get_check(check_id: str) -> dict:
        """Status and, when finished, the verdict of a check. tests_patch is included only after a
        person approved the generated tests in the web UI."""
        try:
            view = manager.view(check_id)
        except (NotFound, Conflict) as e:
            raise ValueError(f"no check {check_id}") from e
        return summarize(view, manager.review_url(check_id))

    return mcp


def summarize(view: dict, review_url: str) -> dict:
    st = view.get("state") or {}
    out: dict = {"check_id": view["check_id"], "status": view["status"], "review_url": review_url}
    answered = {e["question_id"] for e in st.get("ledger", [])}
    out["open_questions"] = sum(1 for q in st.get("questions", []) if q["id"] not in answered)
    out["open_acknowledgements"] = len(st.get("open_acknowledgements", []))
    agent = st.get("agent") or {}
    if agent.get("summary"):
        out["agent_summary"] = agent["summary"]
    if st.get("fatal"):
        out["fatal"] = st["fatal"]
    rep = st.get("report")
    if rep:
        out.update(verdict=rep["verdict"], means=rep["means"], does_not_mean=rep["does_not_mean"],
                   summary=rep["summary"])
        if st.get("approval") and rep.get("tests_patch"):
            out["tests_patch"] = rep["tests_patch"]
    if view["status"] == "AWAITING_HUMAN":
        out["next_step"] = f"A person needs to answer Snag's questions at {review_url}"
    return out
