"""The LangGraph orchestration: graph shape, the reviewer's grounding check, and the explain -> review -> retry loop."""
import json
import time

import pytest

from app import db
from app.agents import persona_graph, run_graph
from app.agents.llm_client import LLMError
from app.agents.reviewer import Reviewer, revert
from app.engine import runner


def test_run_graph_shape():
    d = run_graph.describe()
    assert d["nodes"] == ["plan", "persona", "collect", "audit", "analyze", "explain", "review", "report"]
    edges = {(a, b): cond for a, b, cond in d["edges"]}
    assert edges[("plan", "persona")] is True            # Send fan-out, one branch per persona
    assert edges[("collect", "audit")] is True           # Send fan-out, one branch per page
    assert edges[("analyze", "explain")] and edges[("analyze", "report")]   # model optional
    assert edges[("review", "explain")] and edges[("review", "report")]     # reflection loop
    assert set(run_graph.NODE_AGENT.values()) == {"orchestrator", "persona", "auditor", "analyst", "reviewer", "reporter"}


def test_persona_graph_is_an_observe_think_act_loop():
    g = persona_graph.GRAPH.get_graph()
    edges = {(e.source, e.target) for e in g.edges}
    assert {("__start__", "observe"), ("observe", "think"), ("think", "act"), ("act", "observe")} <= edges
    assert {("observe", "__end__"), ("think", "__end__"), ("act", "__end__")} <= edges


class Ctx:
    run_id = "r-test"


def finding(fid, personas, why, fix="Raise the button text contrast to at least 4.5:1 against its background."):
    return {"id": fid, "personas": personas, "why": why, "fix": fix, "why_rule": "rule why", "fix_rule": "rule fix", "ai_explained": True}


def test_reviewer_flags_ungrounded_and_vague_explanations():
    r = Reviewer(Ctx())
    found = [
        finding("f1", ["priya"], "Priya couldn't read the faint button and left."),
        finding("f2", ["priya"], "Sam and Priya both struggled here."),          # Sam wasn't affected
        finding("f3", ["maya"], "Maya hesitated.", fix="Fix it."),               # vague fix
        {"id": "f4", "personas": ["maya"], "why": "rule", "fix": "rule", "ai_explained": False},  # never explained
    ]
    problems = r.check(found)
    assert "f1" not in problems
    assert "Sam" in problems["f2"][0]
    assert "vague" in problems["f3"][0]
    assert "f4" in problems
    assert revert(found, problems) == 2
    assert found[1]["why"] == "rule why" and not found[1]["ai_explained"]


class FakeLLM:
    """Stands in for the LangChain client: personas get an error (and fall back to rules); the analyst gets
    an ungrounded first answer, then a grounded one once the reviewer's notes arrive."""

    model, provider, disabled = "fake-model", "openai", None

    def __init__(self):
        self.usage = {"calls": 0, "failures": 0, "prompt_tokens": 0, "completion_tokens": 0, "by_agent": {}}
        self.analyst_calls = []

    def chat_json(self, messages, *, agent, **kw):
        self.usage["calls"] += 1
        if agent.startswith("persona:"):
            raise LLMError("offline in tests")
        body = json.loads(messages[1]["content"])
        self.analyst_calls.append(body)
        retry = "reviewer_feedback" in body
        out = []
        for f in body["findings"]:
            who = f["affected"][0].split()[0] if f["affected"] else "People"
            why = f"{who} lost time here." if retry else f"{who} and Sam lost time here."  # Sam never ran
            out.append({"id": f["id"], "why": why, "fix": "Label the control clearly and make it reachable by keyboard."})
        return {"findings": out, "themes": [] if retry else [{"name": "Access", "finding_ids": [body["findings"][0]["id"]], "insight": "x"}],
                "executive_summary": None if retry else "Two people tried; the store lost one at the basket."}


@pytest.mark.e2e
def test_review_loop_sends_back_then_approves(live_server, monkeypatch):
    fake = FakeLLM()
    monkeypatch.setattr(runner, "llm_key", lambda *a: "fake-key")
    monkeypatch.setattr(runner, "llm_model", lambda *a: "fake-model")
    monkeypatch.setattr(runner, "llm_provider", lambda: "openai")
    monkeypatch.setattr(runner, "make_client", lambda: fake)
    r = runner.create_run(target_kind="demo", app="larder", version="v1", url=None, goal=None, success_text=None,
                          journeys=None, personas=["maya", "priya"], mode="ai")
    end = time.time() + 180
    while db.get_run(r["id"])["status"] not in ("completed", "error"):
        assert time.time() < end, "run timed out"
        time.sleep(0.5)
    run = db.get_run(r["id"])
    assert run["status"] == "completed", run.get("error")
    actions = [(t["agent"], t["action"]) for t in db.list_traces(r["id"])]
    assert ("reviewer", "sent back") in actions and ("reviewer", "approved") in actions
    assert actions.index(("reviewer", "sent back")) < actions.index(("reviewer", "approved"))
    assert len(fake.analyst_calls) == 2 and "reviewer_feedback" in fake.analyst_calls[1]
    found = db.list_findings(r["id"])
    explained = [f for f in found if f.get("ai_explained")]
    assert explained and all("Sam" not in f["why"] for f in found)
    assert run["summary"]["text"].startswith("Two people tried")   # first-round summary kept through the retry
