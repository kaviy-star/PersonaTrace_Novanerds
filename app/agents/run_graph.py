"""A PersonaTrace run as a LangGraph StateGraph: the multi-agent orchestration.

    START -> plan ==Send x N==> persona ──> collect ==Send x M==> audit ──> analyze ─┬─> explain -> review ─┬─> report -> END
                                               \\________(no pages)________/           \\____(no model)_____/│     ^
                                                                                          explain <─(retry)──┘     │
                                                                                                review ──(accept)──┘
Agents and the nodes they own
  orchestrator  plan, collect   plans persona sessions; fans them out with LangGraph's Send API (map), joins (reduce)
  persona       persona         one branch per persona; runs that persona's own LangGraph (observe -> think -> act)
                                on a browser worker
  auditor       audit           one branch per unique page reached; axe-core and custom checks on its snapshot
  analyst       analyze,        groups and scores findings (rules); explains them with the model (LangChain)
                explain
  reviewer      review          grounding check on the model's explanations; sends failures back once (reflection)
  reporter      report          health score, summary, usage; publishes findings

State flows through typed channels. Parallel branches write to list channels with an `operator.add` reducer,
so persona events and audit issues merge without locks. Routing is conditional: no model connected means no
explain/review; a page-less run skips auditing.
"""
from __future__ import annotations

import operator
import time
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from .. import db
from ..config import JOB_MAX_ATTEMPTS, PERSONA_WORKERS
from ..personas import all_personas
from .bus import BUS, trace


class RunState(TypedDict, total=False):
    run_id: str
    session_ids: list[str]
    outcomes: Annotated[list[dict], operator.add]   # one per persona branch
    events: Annotated[list[dict], operator.add]     # friction events from every persona
    pages: list[str]                                 # unique pages to audit
    audits: Annotated[list[dict], operator.add]     # issues from every audit branch
    findings: list[dict]
    use_model: bool
    review_round: int
    review_verdict: str
    review_notes: dict[str, list[str]]
    summary: dict


class PersonaTask(TypedDict):
    session_id: str


class AuditTask(TypedDict):
    page: str


def _ctx(config):
    return config["configurable"]["ctx"]


# ---------------------------------------------------------------- orchestrator
def plan(state: RunState, config) -> RunState:
    ctx = _ctx(config)
    run = ctx.run
    sessions = db.list_sessions(ctx.run_id)
    db.update_run(ctx.run_id, status="running", started_at=time.time())
    BUS.publish(ctx.run_id, {"kind": "run_started"})
    engine = f"AI personas ({run['model']})" if run["mode"] == "ai" else "rule engine"
    n, j = len(sessions), len(ctx.jdefs)
    trace(ctx.run_id, "orchestrator", "planned",
          f"{n} persona session{'s' if n != 1 else ''} across {j} journey{'s' if j != 1 else ''}, {engine}",
          sessions=n, workers=PERSONA_WORKERS)
    trace(ctx.run_id, "orchestrator", "dispatched", f"Fanned out {n} persona branches onto {PERSONA_WORKERS} browser workers")
    return {"session_ids": [s["id"] for s in sessions]}


def fan_out_personas(state: RunState) -> list[Send]:
    return [Send("persona", {"session_id": sid}) for sid in state["session_ids"]]


def collect(state: RunState, config) -> RunState:
    ctx = _ctx(config)
    pages = sorted(k for k, v in ctx.snapshots.items() if v.get("html"))
    finished = sum(1 for o in state.get("outcomes", []) if o["status"] == "completed")
    trace(ctx.run_id, "orchestrator", "personas done",
          f"{len(state.get('outcomes', []))} persona agents reported back ({finished} finished); {len(pages)} unique pages to audit")
    return {"pages": pages}


def fan_out_audits(state: RunState) -> list[Send] | str:
    return [Send("audit", {"page": p}) for p in state["pages"]] or "analyze"


# ---------------------------------------------------------------- persona agents
def persona(task: PersonaTask, config) -> RunState:
    from .orchestrator import PERSONA_POOL

    ctx = _ctx(config)
    s = db.get_session(task["session_id"])
    p = next((x for x in all_personas() if x["id"] == s["persona_id"]), None)
    try:
        events = PERSONA_POOL.call("persona", ctx.run_id, {"session": s, "persona": p}, max_attempts=JOB_MAX_ATTEMPTS, timeout=60 * 30) or []
    except Exception as exc:  # noqa: BLE001  (after retries on a fresh browser)
        s.update(status="error", reason=f"{type(exc).__name__}: {str(exc)[:140]}", ended_at=time.time())
        db.save_session(s)
        BUS.publish(ctx.run_id, {"kind": "session_finished", "session_id": s["id"], "persona": s["persona_id"], "status": "error", "reason": s["reason"]})
        trace(ctx.run_id, f"persona:{s['persona_id']}", "failed", s["reason"])
        events = []
    ctx.persona_done()
    status = (db.get_session(s["id"]) or s).get("status")
    return {"events": events, "outcomes": [{"session_id": s["id"], "persona": s["persona_id"], "status": status}]}


# ---------------------------------------------------------------- accessibility auditor
def audit(task: AuditTask, config) -> RunState:
    from .orchestrator import AUDIT_POOL

    ctx = _ctx(config)
    snap = ctx.snapshots.get(task["page"]) or {}
    try:
        issues = AUDIT_POOL.call("audit", ctx.run_id, snap, max_attempts=1, timeout=120) or []
    except Exception as exc:  # noqa: BLE001
        trace(ctx.run_id, "auditor", "failed", f"{snap.get('path', task['page'])}: {type(exc).__name__}")
        issues = []
    return {"audits": issues}


# ---------------------------------------------------------------- UX analyst
def analyze(state: RunState, config) -> RunState:
    from .analyst import UXAnalyst

    ctx = _ctx(config)
    ctx.events, ctx.audits = state.get("events", []), state.get("audits", [])
    ctx.snapshots.clear()  # page HTML isn't needed past auditing
    db.update_run(ctx.run_id, status="analyzing")
    BUS.publish(ctx.run_id, {"kind": "analyzing"})
    found = UXAnalyst(ctx).group(ctx.events, ctx.audits)
    return {"findings": found, "use_model": ctx.model_ready and bool(found), "review_round": 0, "review_notes": {}}


def route_after_analyze(state: RunState) -> str:
    return "explain" if state.get("use_model") else "report"


def explain(state: RunState, config) -> RunState:
    from .analyst import UXAnalyst

    ctx = _ctx(config)
    notes = state.get("review_notes") or {}
    found = UXAnalyst(ctx).explain(state["findings"], only=list(notes) or None, notes=notes or None)
    return {"findings": found, "review_round": state.get("review_round", 0) + 1}


# ---------------------------------------------------------------- reviewer
def review(state: RunState, config) -> RunState:
    from .reviewer import Reviewer

    ctx = _ctx(config)
    found = [dict(f) for f in state["findings"]]
    verdict, problems = Reviewer(ctx).review(found, state.get("review_round", 1))
    if verdict == "retry" and not ctx.model_ready:  # the model went away mid-run: nothing to retry with
        verdict, problems = Reviewer(ctx).review(found, 99)
    return {"findings": found, "review_verdict": verdict, "review_notes": problems if verdict == "retry" else {}}


def route_after_review(state: RunState) -> str:
    return "explain" if state.get("review_verdict") == "retry" else "report"


# ---------------------------------------------------------------- reporter
def report(state: RunState, config) -> RunState:
    from .reporter import Reporter

    ctx = _ctx(config)
    found = state.get("findings", [])
    db.replace_findings(ctx.run_id, found)
    return {"summary": Reporter(ctx).run(found)}


def build():
    g = StateGraph(RunState)
    g.add_node("plan", plan)
    g.add_node("persona", persona, input_schema=PersonaTask)
    g.add_node("collect", collect)
    g.add_node("audit", audit, input_schema=AuditTask)
    g.add_node("analyze", analyze)
    g.add_node("explain", explain)
    g.add_node("review", review)
    g.add_node("report", report)
    g.add_edge(START, "plan")
    g.add_conditional_edges("plan", fan_out_personas, ["persona"])
    g.add_edge("persona", "collect")
    g.add_conditional_edges("collect", fan_out_audits, ["audit", "analyze"])
    g.add_edge("audit", "analyze")
    g.add_conditional_edges("analyze", route_after_analyze, ["explain", "report"])
    g.add_edge("explain", "review")
    g.add_conditional_edges("review", route_after_review, ["explain", "report"])
    g.add_edge("report", END)
    return g.compile(name="personatrace_run")


GRAPH = build()

# Which agent owns each node, for the UI and docs.
NODE_AGENT = {"plan": "orchestrator", "collect": "orchestrator", "persona": "persona", "audit": "auditor",
              "analyze": "analyst", "explain": "analyst", "review": "reviewer", "report": "reporter"}


def run(ctx) -> RunState:
    return GRAPH.invoke({"run_id": ctx.run_id}, config={"configurable": {"ctx": ctx}, "recursion_limit": 40,
                                                         "max_concurrency": 32, "run_name": f"run:{ctx.run_id}"})


def describe() -> dict:
    """Nodes and edges of the compiled graph (for the How it works page and docs)."""
    g = GRAPH.get_graph()
    return {"nodes": [n for n in g.nodes if not n.startswith("__")],
            "edges": [(e.source, e.target, bool(e.conditional)) for e in g.edges],
            "mermaid": g.draw_mermaid()}
