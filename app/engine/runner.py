"""Run API used by the web layer. Creates runs and hands them to the orchestrator agent."""
from __future__ import annotations

import os
import time

from .. import db
from ..config import LLM_PROVIDER, MAX_PERSONAS_PER_RUN, PROVIDERS, SELF_URL
from ..journeys import DEMO_APPS, custom_journey, get_journey
from ..personas import all_personas
from ..security import UnsafeURL, check_target_url
from . import findings as F


class RunError(ValueError):
    """A run request that can't be started; the message is shown to the user."""


def events_since(run_id: str, seq: int) -> list[dict]:
    from ..agents.bus import BUS

    return BUS.since(run_id, seq)


def provider_key(provider: str) -> str | None:
    p = PROVIDERS[provider]
    return db.get_secret(p["secret"]) or os.environ.get(p["env"]) or None


def llm_provider() -> str:
    """The chosen provider, or else the first one that has a key."""
    chosen = db.get_setting("llm_provider") or LLM_PROVIDER
    if chosen in PROVIDERS:
        return chosen
    return next((p for p in PROVIDERS if provider_key(p)), "openai")


def llm_key() -> str | None:
    return provider_key(llm_provider())


def llm_model(provider: str | None = None) -> str:
    provider = provider or llm_provider()
    return db.get_setting(f"{provider}_model") or PROVIDERS[provider]["default_model"]


def make_client():
    from ..agents.llm_client import LLMClient

    provider = llm_provider()
    return LLMClient(llm_key(), llm_model(provider), base_url=PROVIDERS[provider]["base_url"], provider=provider)


def create_run(*, target_kind: str, app: str | None, version: str | None, url: str | None, goal: str | None,
               success_text: str | None, journeys: list[str], personas: list[str], mode: str, label: str | None = None) -> dict:
    known = {p["id"] for p in all_personas()}
    personas = list(dict.fromkeys(p for p in personas if p in known))
    if not personas:
        raise RunError("Choose at least one persona.")
    if len(personas) > MAX_PERSONAS_PER_RUN:
        raise RunError(f"A run can include up to {MAX_PERSONAS_PER_RUN} personas.")
    if target_kind == "demo":
        if app not in DEMO_APPS or version not in ("v1", "v2"):
            raise RunError("Choose a demo app and version.")
        appd = DEMO_APPS[app]
        target_label = f"{appd['name']} {version}"
        js = [get_journey(j) for j in (journeys or appd["journeys"])]
        base = f"{SELF_URL}/demo/{app}/{version}"
    else:
        url = (url or "").strip()
        if url and "://" not in url:
            url = "https://" + url
        try:
            check_target_url(url)
        except UnsafeURL as exc:
            raise RunError(str(exc)) from exc
        target_label = url
        js = [custom_journey(url, goal or "complete the main task", success_text or "")]
        base = ""
    mode = "ai" if mode == "ai" and llm_key() else "heuristic"
    rid = db.new_id("r")
    run = {
        "id": rid, "created_at": time.time(), "status": "queued", "target_kind": target_kind, "app": app, "version": version,
        "url": url, "goal": goal, "base": base, "target_label": target_label, "label": label or target_label,
        "journeys": [j["id"] for j in js], "journey_defs": js, "personas": personas, "mode": mode,
        "model": llm_model() if mode == "ai" else None, "provider": llm_provider() if mode == "ai" else None, "progress": {"done": 0, "total": len(js) * len(personas)},
        "summary": {}, "review": {"signed_off": False},
    }
    db.save_run(run)
    order = 0
    for j in js:
        for pid in personas:
            db.save_session({"id": db.new_id("s"), "run_id": rid, "persona_id": pid, "journey_id": j["id"], "status": "queued", "ord": order})
            order += 1
    llm = make_client() if mode == "ai" else None
    from ..agents import orchestrator

    orchestrator.start(rid, llm=llm)
    return run


def recompute_summary(run_id: str) -> None:
    """Refresh the health score after a reviewer accepts or rejects findings."""
    run = db.get_run(run_id)
    if not run or run.get("status") != "completed":
        return
    summ = run.get("summary", {})
    summ["health"] = F.health_score(db.list_findings(run_id), db.list_sessions(run_id))
    db.update_run(run_id, summary=summ)
