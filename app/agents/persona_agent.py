"""Persona agent: one simulated person attempting one journey in an isolated browser context.

Runs on a browser worker. The turn-by-turn loop is the LangGraph in persona_graph.py.
"""
from __future__ import annotations

import time

from .. import db
from ..config import RUNS_DIR
from ..engine.session import HeuristicBrain, Session
from ..security import request_blocked
from . import persona_graph
from .bus import BUS, Job, trace


def _brain(ctx):
    if ctx.llm is not None:
        from ..engine.llm import LLMBrain

        return LLMBrain(ctx.llm)
    return HeuristicBrain()


def handle(job: Job, browser) -> list[dict]:
    """Returns the session's friction events. Pages it reaches are snapshotted into the run context for the auditor."""
    from .orchestrator import REGISTRY

    ctx = REGISTRY[job.run_id]
    run = ctx.run
    s = job.payload["session"]
    persona = job.payload["persona"]
    journey = ctx.jdefs[s["journey_id"]]
    agent = f"persona:{persona['id']}"
    em = persona["emulation"]
    zoom = float(em.get("zoom", 1) or 1)
    t = persona["traits"]

    if job.attempts > 1:  # clean slate for a retry
        db.clear_steps(s["id"])
        trace(run["id"], agent, "retrying", f"Attempt {job.attempts} after a browser failure")

    context = browser.new_context(
        viewport={"width": round(em.get("width", 1280) / zoom), "height": round(em.get("height", 800) / zoom)},
        device_scale_factor=zoom,
        reduced_motion="reduce" if t.get("tech") == "low" else "no-preference",
        locale="es-CO" if t.get("language") == "intermediate" else "en-GB",
    )
    context.route("**/*", lambda route: route.abort() if request_blocked(route.request.url) else route.continue_())
    try:
        page = context.new_page()
        page.set_default_timeout(8000)
        shots = RUNS_DIR / run["id"] / s["id"]
        shots.mkdir(parents=True, exist_ok=True)
        s.update(status="running", started_at=time.time())
        db.save_session(s)
        BUS.publish(run["id"], {"kind": "session_started", "session_id": s["id"], "persona": persona["id"], "journey": journey["id"]})
        how = f"{int(zoom * 100)}% zoom, {'keyboard only' if t.get('input') == 'keyboard' else 'mouse'}"
        trace(run["id"], agent, "started", f"{persona['name']} began “{journey['name']}” ({how})")
        start = run["base"] + journey["start"] if run["target_kind"] == "demo" else journey["start"]
        sess = Session(run=run, sess=s, persona=persona, journey=journey, start_url=start, page=page, brain=_brain(ctx),
                       emit=lambda ev: BUS.publish(run["id"], ev), shots_dir=shots,
                       media_prefix=f"/media/{run['id']}/{s['id']}", audit_hook=ctx.snapshot)
        summary = persona_graph.run(sess)
        s.update(summary)
        s["ended_at"] = time.time()
        db.save_session(s)
        friction = summary.get("friction_count", 0)
        if s["status"] == "completed":
            trace(run["id"], agent, "completed", f"Finished in {summary['steps']} steps with {friction} friction points")
        else:
            trace(run["id"], agent, "abandoned", f"{s.get('reason')} (after {summary['steps']} steps)")
        BUS.publish(run["id"], {"kind": "session_finished", "session_id": s["id"], "persona": persona["id"], "status": s["status"],
                                "reason": s.get("reason"), "steps": s.get("steps")})
        return sess.events
    finally:
        try:
            context.close()
        except Exception:
            pass
