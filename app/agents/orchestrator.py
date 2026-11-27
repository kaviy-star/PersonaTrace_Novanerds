"""Orchestrator: owns the browser worker pools and the per-run context, and runs each test as a LangGraph.

The control flow of a run lives in `run_graph.py` (a LangGraph StateGraph). This module provides what
the graph's nodes share while it executes: the run context (model client, page snapshots, progress)
and the two browser worker pools the persona and auditor nodes dispatch work onto.
"""
from __future__ import annotations

import re
import threading
import time
import traceback

from .. import db
from ..config import AUDIT_WORKERS, PERSONA_WORKERS
from ..engine.findings import norm_path
from ..logging_setup import get
from .bus import BUS, WorkerPool, trace

log = get("orchestrator")

REGISTRY: dict[str, RunContext] = {}
_reg_lock = threading.Lock()


class RunContext:
    """Shared, thread-safe state for one run while its agents work.

    Graph state carries the run's data flow (events, page keys, audit issues, findings); this context holds
    what can't or shouldn't be copied between graph steps: the model client and the page snapshots' HTML.
    """

    def __init__(self, run: dict, llm=None):
        self.run = run
        self.run_id = run["id"]
        self.jdefs = {j["id"]: j for j in run["journey_defs"]}
        self.llm = llm
        self.events: list[dict] = []
        self.audits: list[dict] = []
        self.snapshots: dict[str, dict] = {}
        self.done = 0
        self.total = run.get("progress", {}).get("total", 0)
        self.analysis: dict = {}
        self.lock = threading.Lock()

    @property
    def model_ready(self) -> bool:
        return self.llm is not None and not getattr(self.llm, "disabled", None)

    def persona_done(self) -> None:
        with self.lock:
            self.done += 1
            db.update_run(self.run_id, progress={"done": self.done, "total": self.total})

    def snapshot(self, page, obs: dict, journey_id: str, stage: str | None) -> str | None:
        """Keep a script-free copy of a page the first time any persona reaches it. Returns its key, or None if seen."""
        key = f"{journey_id}|{norm_path(obs['path'])}"
        with self.lock:
            if key in self.snapshots:
                return None
            self.snapshots[key] = {}
        try:
            html = page.content()
        except Exception:
            with self.lock:
                self.snapshots.pop(key, None)
            return None
        html = re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.S | re.I)
        base = f'<base href="{obs["url"]}">'
        html = re.sub(r"<head([^>]*)>", lambda m: f"<head{m.group(1)}>{base}", html, count=1, flags=re.I) if re.search(r"<head", html, re.I) else base + html
        with self.lock:
            self.snapshots[key] = {"html": html, "url": obs["url"], "path": obs["path"], "title": obs.get("title"), "journey": journey_id,
                                   "stage": stage, "viewport": obs.get("viewport")}
        return key


from . import auditor, persona_agent  # noqa: E402  (handlers import REGISTRY lazily)

PERSONA_POOL = WorkerPool("persona", PERSONA_WORKERS, persona_agent.handle)
AUDIT_POOL = WorkerPool("auditor", AUDIT_WORKERS, auditor.handle)


def start(run_id: str, llm=None) -> None:
    threading.Thread(target=_orchestrate, args=(run_id, llm), daemon=True, name=f"orchestrator-{run_id}").start()


def _orchestrate(run_id: str, llm) -> None:
    from . import run_graph

    run = db.get_run(run_id)
    ctx = RunContext(run, llm)
    with _reg_lock:
        REGISTRY[run_id] = ctx
    try:
        run_graph.run(ctx)
        BUS.publish(run_id, {"kind": "run_finished", "status": "completed"})
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        db.update_run(run_id, status="error", error=f"{type(exc).__name__}: {str(exc)[:300]}", finished_at=time.time())
        trace(run_id, "orchestrator", "error", str(exc)[:200])
        BUS.publish(run_id, {"kind": "run_finished", "status": "error"})
    finally:
        with _reg_lock:
            REGISTRY.pop(run_id, None)


def stats() -> dict:
    return {"persona_pool": PERSONA_POOL.stats(), "audit_pool": AUDIT_POOL.stats(), "active_runs": len(REGISTRY)}
