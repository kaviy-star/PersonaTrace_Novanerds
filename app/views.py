"""View-model helpers: shape stored runs into what templates render."""
from __future__ import annotations

import time
from collections import OrderedDict

from . import db
from .engine import findings as F
from .journeys import stage_for
from .personas import all_personas

STATUS_LABEL = {"completed": "Completed", "abandoned": "Abandoned", "error": "Error", "running": "Running", "queued": "Queued"}


def persona_map() -> dict[str, dict]:
    return {p["id"]: p for p in all_personas()}


def heat_level(v: float) -> int:
    if v <= 0.05:
        return 0
    if v < 1.0:
        return 1
    if v < 2.2:
        return 2
    if v < 3.6:
        return 3
    return 4


def journey_matrix(run: dict, sessions: list[dict], steps_by_session: dict[str, list[dict]]) -> list[dict]:
    """One matrix per journey: stages as columns, sessions as rows."""
    pmap = persona_map()
    out = []
    for j in run.get("journey_defs", []):
        js = [s for s in sessions if s["journey_id"] == j["id"]]
        stages = [{"id": st["id"], "name": st["name"]} for st in j.get("stages", [])]
        dynamic = not stages
        if dynamic:
            order: OrderedDict[str, str] = OrderedDict()
            for s in js:
                for st in steps_by_session.get(s["id"], []):
                    p = F.norm_path(st.get("path") or "/")
                    if p not in order and len(order) < 8:
                        order[p] = (st.get("title") or p)[:28]
            stages = [{"id": p, "name": name} for p, name in order.items()]

        def stage_of(step):
            if dynamic:
                return F.norm_path(step.get("path") or "/")
            return step.get("stage") or stage_for(j, step.get("path") or "")

        # Only show stages someone reached, unless the journey defines them (keep definition order).
        reached_any = set()
        rows = []
        for s in js:
            steps = steps_by_session.get(s["id"], [])
            cells: dict[str, dict] = {}
            last_stage = None
            for st in steps:
                sid = stage_of(st)
                if sid is None:
                    continue
                c = cells.setdefault(sid, {"heat": 0.0, "events": [], "first_step": st["idx"], "quote": None})
                for e in st.get("events", []):
                    c["heat"] += max(e.get("cost", 0), 0.25)
                    c["events"].append(e)
                if st.get("thought") and st.get("events") and not c["quote"]:
                    c["quote"] = st["thought"]
                last_stage = sid
                reached_any.add(sid)
            status = s.get("status", "queued")
            row_cells = []
            hit_end = False
            for st in stages:
                c = cells.get(st["id"])
                if hit_end or c is None:
                    row_cells.append({"stage": st["id"], "state": "unreached"})
                    continue
                state = "reached"
                if st["id"] == last_stage:
                    state = "done" if status == "completed" else "abandoned"
                    hit_end = True
                row_cells.append({"stage": st["id"], "state": state, "heat": round(c["heat"], 2), "level": heat_level(c["heat"]),
                                  "events": c["events"][:8], "step": c["first_step"], "quote": c["quote"]})
            rows.append({"session": s, "persona": pmap.get(s["persona_id"]), "cells": row_cells, "status": status})
        if not dynamic:
            stages = [st for st in stages if st["id"] in reached_any] or stages
            for r in rows:
                r["cells"] = [c for c in r["cells"] if c["stage"] in {st["id"] for st in stages}]
        funnel = []
        for i in range(len(stages)):
            n = sum(1 for r in rows if r["cells"][i]["state"] != "unreached")
            funnel.append(n)
        out.append({"journey": j, "stages": stages, "rows": rows, "funnel": funnel, "total": len(rows)})
    return out


def run_card(run: dict) -> dict:
    sessions = db.list_sessions(run["id"])
    pmap = persona_map()
    return {
        "run": run,
        "dots": [{"persona": pmap.get(s["persona_id"]), "status": s.get("status")} for s in sessions],
        "summary": run.get("summary") or {},
    }


def ago(ts: float | None) -> str:
    if not ts:
        return ""
    d = time.time() - ts
    if d < 60:
        return "just now"
    if d < 3600:
        return f"{int(d // 60)} min ago"
    if d < 86400:
        return f"{int(d // 3600)} h ago"
    return time.strftime("%d %b %Y", time.localtime(ts))


def fmt_secs(s: float | int | None) -> str:
    s = int(s or 0)
    if s < 60:
        return f"{s}s"
    return f"{s // 60}m {s % 60:02d}s"


def sparkline(values: list[float], w: int = 120, h: int = 28) -> str:
    if not values:
        return ""
    if len(values) == 1:
        values = values * 2
    n = len(values) - 1
    pts = [(round(i * w / n, 1), round(h - 2 - v * (h - 4), 1)) for i, v in enumerate(values)]
    return " ".join(f"{x},{y}" for x, y in pts)


def compare_runs(a: dict, b: dict) -> dict:
    fa, fb = db.list_findings(a["id"]), db.list_findings(b["id"])
    ka = {f["key"]: f for f in fa}
    kb = {f["key"]: f for f in fb}
    resolved = [ka[k] for k in ka if k not in kb]
    new = [kb[k] for k in kb if k not in ka]
    persisting = [(ka[k], kb[k]) for k in ka if k in kb]
    sa, sb = db.list_sessions(a["id"]), db.list_sessions(b["id"])
    pmap = persona_map()
    rows = []
    for pid in sorted({s["persona_id"] for s in sa} | {s["persona_id"] for s in sb}, key=lambda x: [p for p in pmap].index(x) if x in pmap else 99):
        x = next((s for s in sa if s["persona_id"] == pid), None)
        y = next((s for s in sb if s["persona_id"] == pid), None)
        rows.append({"persona": pmap.get(pid), "a": x, "b": y})
    return {"resolved": resolved, "new": new, "persisting": persisting, "rows": rows,
            "ha": (a.get("summary") or {}).get("health", 0), "hb": (b.get("summary") or {}).get("health", 0)}


AGENTS = {
    "orchestrator": ("Orchestrator", "Plans the run and fans out one branch per persona"),
    "persona": ("Persona agents", "Each person attempts the journey in their own browser"),
    "auditor": ("Auditor", "axe-core and custom checks on every page reached"),
    "analyst": ("UX analyst", "Groups, scores and explains findings"),
    "reviewer": ("Reviewer", "Checks model explanations against the evidence"),
    "reporter": ("Reporter", "Summary, health score and exports"),
}


def agent_kind(agent: str) -> str:
    return agent.split(":", 1)[0]


def pipeline(run: dict, sessions: list[dict], traces: list[dict]) -> list[dict]:
    """State of each agent stage for the run page: waiting | active | done | error."""
    status = run.get("status")
    seen = {agent_kind(t["agent"]) for t in traces}
    finished = sum(1 for s in sessions if s.get("status") in ("completed", "abandoned", "error"))
    audited = sum(1 for t in traces if t["agent"] == "auditor" and t["action"] == "audited")
    done_all = status == "completed"
    out = []
    for key, (name, desc) in AGENTS.items():
        if done_all or (key in ("orchestrator", "persona", "auditor") and status == "analyzing"):
            state = "done"
        elif status == "error" and key in seen:
            state = "error" if key == "orchestrator" else "done"
        elif key in seen:
            state = "active"
        else:
            state = "waiting"
        if key == "persona":
            meta = f"{finished} of {len(sessions)}"
            if state == "active" and finished == len(sessions):
                state = "done"
        elif key == "auditor":
            meta = f"{audited} page{'s' if audited != 1 else ''}"
        elif key == "orchestrator":
            meta = "AI personas" if run.get("mode") == "ai" else "Rule engine"
        elif key == "analyst":
            meta = f"{run.get('summary', {}).get('findings', 0)} findings" if done_all else ""
        elif key == "reviewer":
            sent_back = any(t["agent"] == "reviewer" and t["action"] == "sent back" for t in traces)
            meta = ("Not needed" if "reviewer" not in seen else "Sent back once" if sent_back else "Approved") if done_all else ""
        else:
            meta = f"Health {run['summary']['health']}" if done_all and run.get("summary") else ""
        out.append({"key": key, "name": name, "desc": desc, "state": state, "meta": meta})
    if status in ("queued", "running") and out[0]["state"] == "waiting":
        out[0]["state"] = "active"
    return out
