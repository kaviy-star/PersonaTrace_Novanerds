"""Reporter agent: writes the run summary, health score and usage, and archives raw evidence."""
from __future__ import annotations

import json
import time
from collections import defaultdict

from .. import db
from ..config import RUNS_DIR
from ..engine import findings as F
from ..personas import all_personas
from .bus import trace


def summary_text(run: dict, sessions: list[dict], found: list[dict], pmap: dict) -> str:
    ab = [s for s in sessions if s.get("status") != "completed"]
    first = lambda pid: pmap.get(pid, {}).get("name", pid).split()[0]  # noqa: E731
    stage_names = {st["id"]: st["name"] for j in run["journey_defs"] for st in j.get("stages", [])}
    stage_order = [st["id"] for j in run["journey_defs"] for st in j.get("stages", [])]
    parts = []
    if not ab:
        parts.append("Everyone finished" + (", but not without friction." if found else " without friction the agents could detect."))
    else:
        by_stage: dict[str, list[str]] = defaultdict(list)
        for s in sorted(ab, key=lambda x: stage_order.index(x["abandon_stage"]) if x.get("abandon_stage") in stage_order else 99):
            if s.get("status") == "error":
                where = "a browser error"
            else:
                where = stage_names.get(s.get("abandon_stage")) or (f"“{s['abandon_title']}”" if s.get("abandon_title") else "the first page")
            by_stage[where].append(first(s["persona_id"]))

        def names(v: list[str]) -> str:
            return v[0] if len(v) == 1 else ", ".join(v[:-1]) + " and " + v[-1]

        parts.append(" ".join(f"{names(v)} {'hit' if k == 'a browser error' else 'gave up at'} {k if k.startswith(chr(8220)) else k.lower()}."
                              for k, v in by_stage.items()))
    if found:
        top = found[0]
        who = [first(p) for p in top["personas"]]
        parts.append(f"Most urgent: {top['title'].rstrip('.')}" + (f" (affected {len(who)} of {len(sessions)})." if who else "."))
    blockers = sum(1 for f in found if f["abandoned"])
    if blockers:
        parts.append(f"{blockers} finding{'s' if blockers != 1 else ''} directly caused someone to abandon.")
    return " ".join(parts)


def summarize_run(run: dict, sessions: list[dict], found: list[dict], pmap: dict) -> dict:
    done = sum(1 for s in sessions if s.get("status") == "completed")
    return {
        "completed": done, "abandoned": len(sessions) - done, "total": len(sessions),
        "health": F.health_score(found, sessions),
        "priority_counts": {k: sum(1 for f in found if f["priority"] == k) for k in ("P0", "P1", "P2", "P3")},
        "findings": len(found), "text": summary_text(run, sessions, found, pmap),
        "avg_seconds": round(sum(s.get("est_seconds", 0) for s in sessions) / max(1, len(sessions))),
    }


class Reporter:
    def __init__(self, ctx):
        self.ctx = ctx
        self.run_id = ctx.run_id

    def run(self, found: list[dict]) -> dict:
        ctx = self.ctx
        run = db.get_run(self.run_id)
        sessions = db.list_sessions(self.run_id)
        pmap = {p["id"]: p for p in all_personas()}
        summary = summarize_run(run, sessions, found, pmap)
        analysis = getattr(ctx, "analysis", {}) or {}
        summary["themes"] = analysis.get("themes", [])
        if analysis.get("executive_summary"):
            summary["text_rule"], summary["text"] = summary["text"], analysis["executive_summary"]
        out = RUNS_DIR / self.run_id
        out.mkdir(parents=True, exist_ok=True)
        (out / "events.json").write_text(json.dumps({"events": ctx.events, "audits": ctx.audits}))
        usage = ctx.llm.usage if ctx.llm is not None else None
        started = run.get("started_at") or run["created_at"]
        db.update_run(self.run_id, status="completed", finished_at=time.time(), summary=summary, usage=usage,
                      duration=round(time.time() - started, 1))
        tok = f", {usage['prompt_tokens'] + usage['completion_tokens']:,} tokens over {usage['calls']} model calls" if usage else ""
        trace(self.run_id, "reporter", "published",
              f"Health {summary['health']}/100, {summary['completed']} of {summary['total']} completed, {len(found)} findings{tok}")
        return summary
