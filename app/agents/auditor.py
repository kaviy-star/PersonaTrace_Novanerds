"""Accessibility auditor agent: re-renders each page snapshot a persona reached and audits it.

Working from snapshots (not live pages) decouples auditing from persona sessions: personas never wait
for axe, the same page is audited once per run however many personas visit it, and auditor workers
scale independently.
"""
from __future__ import annotations

from ..engine.audit import audit_page
from ..engine.session import OBSERVE_JS
from .bus import Job, trace


def handle(job: Job, browser) -> list[dict]:
    snap = job.payload
    vp = snap.get("viewport") or {"w": 1280, "h": 800}
    context = browser.new_context(viewport={"width": max(1024, vp.get("w", 1280)), "height": max(700, vp.get("h", 800))})
    try:
        page = context.new_page()
        page.set_content(snap["html"], wait_until="load", timeout=15000)
        obs = page.evaluate(OBSERVE_JS)
        obs["path"], obs["url"] = snap["path"], snap["url"]
        issues = audit_page(page, obs, snap["journey"], snap["stage"])
        axe = sum(1 for i in issues if i.get("source") == "axe-core")
        trace(job.run_id, "auditor", "audited", f"{snap['path']}: {len(issues)} issue{'s' if len(issues) != 1 else ''} ({axe} from axe-core)",
              path=snap["path"], issues=len(issues))
        return issues
    finally:
        context.close()
