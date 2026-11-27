"""UX analyst agent: turns raw persona friction and audit issues into deduplicated, prioritised findings.

Two graph nodes use it (see run_graph.py):
  analyze (always, deterministic): group by root cause, score by severity x reach x abandonment.
  explain (when a model is connected): explain the top findings in plain language grounded in what the
          personas actually experienced, propose concrete fixes, cluster themes and draft an executive summary.
          If the reviewer sends findings back, only those are re-explained, with the reviewer's notes.
The rule-based text is kept alongside (why_rule / fix_rule) so a reviewer can always see both.
"""
from __future__ import annotations

import copy
import json
from collections import Counter

from .. import db
from ..config import ANALYST_MAX_FINDINGS
from ..engine import findings as F
from ..personas import all_personas
from .bus import trace

ANALYST_SYSTEM = """You are a senior UX researcher writing up a moderated usability study for a product team.
You receive findings that were detected automatically while simulated personas used a website.
For each finding, rewrite "why" (2 sentences max: the human impact, grounded in the named personas' experience)
and "fix" (1-2 sentences: a specific, buildable design change). Never invent evidence that isn't given.
Also group the findings into 2-4 themes and write a 3-sentence executive summary for a UX lead.

Respond with JSON only:
{"findings": [{"id": "...", "why": "...", "fix": "..."}],
 "themes": [{"name": "short theme", "finding_ids": ["..."], "insight": "one sentence"}],
 "executive_summary": "..."}"""


class UXAnalyst:
    def __init__(self, ctx):
        self.ctx = ctx
        self.run_id = ctx.run_id

    def group(self, events: list[dict], audits: list[dict]) -> list[dict]:
        """Deterministic stage: dedupe by root cause and prioritise."""
        ctx = self.ctx
        run = db.get_run(self.run_id)
        sessions = db.list_sessions(self.run_id)
        pmap = {p["id"]: p for p in all_personas()}
        friction = [e for e in events if e.get("type") != "specific_error"]
        found = F.build(run, sessions, friction, audits, pmap)
        trace(self.run_id, "analyst", "grouped",
              f"{len(friction)} persona signals and {len(audits)} audit issues became {len(found)} findings", findings=len(found))
        ctx.analysis = {"themes": self.rule_themes(found), "executive_summary": None}
        pc = Counter(f["priority"] for f in found)
        trace(self.run_id, "analyst", "prioritised", ", ".join(f"{pc.get(k, 0)} {k}" for k in ("P0", "P1", "P2", "P3")))
        return found

    def explain(self, found: list[dict], only: list[str] | None = None, notes: dict[str, list[str]] | None = None) -> list[dict]:
        """Model stage. Returns a new list; the input is left untouched so graph state stays consistent."""
        found = copy.deepcopy(found)
        sessions = db.list_sessions(self.run_id)
        pmap = {p["id"]: p for p in all_personas()}
        try:
            self.enrich(found, sessions, pmap, only=only, notes=notes)
        except Exception as exc:  # noqa: BLE001
            trace(self.run_id, "analyst", "enrich skipped", f"Model unavailable ({type(exc).__name__}); kept rule-based explanations")
        return found

    @staticmethod
    def rule_themes(found: list[dict]) -> list[dict]:
        by_cat: dict[str, list[dict]] = {}
        for f in found:
            by_cat.setdefault(f["category"], []).append(f)
        themes = []
        for cat, fs in sorted(by_cat.items(), key=lambda kv: -sum(f["priority_score"] for f in kv[1])):
            people = {p for f in fs for p in f["personas"]}
            themes.append({"name": cat, "finding_ids": [f["id"] for f in fs],
                           "insight": f"{len(fs)} finding{'s' if len(fs) != 1 else ''} affecting {len(people)} persona{'s' if len(people) != 1 else ''}."})
        return themes[:4]

    def enrich(self, found: list[dict], sessions: list[dict], pmap: dict, only: list[str] | None = None,
               notes: dict[str, list[str]] | None = None) -> None:
        top = found[:ANALYST_MAX_FINDINGS]
        if only:
            top = [f for f in top if f["id"] in set(only)]
            for f in top:  # start again from the rule text
                if "why_rule" in f:
                    f["why"] = f.pop("why_rule")
                if "fix_rule" in f:
                    f["fix"] = f.pop("fix_rule")
                f["ai_explained"] = False
        first = lambda pid: pmap.get(pid, {}).get("name", pid)  # noqa: E731
        payload = []
        for f in top:
            payload.append({
                "id": f["id"], "priority": f["priority"], "severity": f["severity"], "category": f["category"], "title": f["title"],
                "what": f["what"], "why": f["why"], "fix": f["fix"], "wcag": f.get("wcag"), "pages": f["pages"][:3],
                "affected": [first(p) for p in f["personas"]], "abandoned": [first(p) for p in f["abandoned"]],
                "persona_quotes": [{"persona": first(q["persona"]), "said": q["text"]} for q in f.get("quotes", [])][:3],
            })
        outcome = [{"persona": first(s["persona_id"]), "status": s.get("status"), "reason": s.get("reason")} for s in sessions]
        body = {"product": self.ctx.run["target_label"], "outcomes": outcome, "findings": payload}
        if notes:
            body["reviewer_feedback"] = {fid: msgs for fid, msgs in notes.items() if fid in by_id_set(top)}
            body["instruction"] = ("A reviewer sent these findings back. Address the feedback. Only mention a persona in a finding "
                                   "if they are listed in that finding's 'affected'. Themes and executive summary are optional this time.")
        user = json.dumps(body, ensure_ascii=False)
        what = f"re-explain {len(top)} finding{'s' if len(top) != 1 else ''} the reviewer sent back" if only else f"explain the top {len(top)} findings"
        trace(self.run_id, "analyst", "explaining", f"Asking {self.ctx.llm.model} to {what}")
        out = self.ctx.llm.chat_json([{"role": "system", "content": ANALYST_SYSTEM}, {"role": "user", "content": user}], agent="analyst")
        by_id = {f["id"]: f for f in top}
        n = 0
        for item in out.get("findings") or []:
            f = by_id.get(str(item.get("id")))
            if not f:
                continue
            why, fix = (item.get("why") or "").strip(), (item.get("fix") or "").strip()
            if why:
                f["why_rule"], f["why"] = f["why"], why[:600]
            if fix:
                f["fix_rule"], f["fix"] = f["fix"], fix[:600]
            f["ai_explained"] = bool(why or fix)
            n += bool(why or fix)
        ids = {f["id"] for f in found}
        themes = [{"name": str(t.get("name", ""))[:60], "insight": str(t.get("insight", ""))[:240],
                   "finding_ids": [i for i in t.get("finding_ids") or [] if i in ids]}
                  for t in out.get("themes") or [] if isinstance(t, dict) and t.get("name")]
        if themes:
            self.ctx.analysis["themes"] = themes[:4]
        if out.get("executive_summary"):
            self.ctx.analysis["executive_summary"] = str(out["executive_summary"]).strip()[:900]
        trace(self.run_id, "analyst", "explained", f"Rewrote {n} explanations, {len(themes)} themes")


def by_id_set(items: list[dict]) -> set[str]:
    return {f["id"] for f in items}
