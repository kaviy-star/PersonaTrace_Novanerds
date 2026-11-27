"""Model-backed persona brain (OpenAI or Gemini). The model role-plays the persona; perception limits are still enforced in code."""
from __future__ import annotations

import base64
import json

from .. import personas as personas_mod
from . import perception as P
from .session import HeuristicBrain, Plan, semantic

SYSTEM = """You are role-playing a specific person testing a website during a moderated usability study.
Stay in character: think aloud in first person, in the persona's own voice (short, natural, max 2 sentences).
You only know what the persona can perceive. Elements marked CANNOT SEE or CANNOT REACH are unusable for you.
Pursue the goal the way this persona realistically would. Give up if the persona realistically would.
Report friction you notice (confusing wording, unclear errors, trust concerns, too much effort, accessibility barriers).

Respond with JSON only:
{
  "thought": "first-person think-aloud",
  "status": "continue" | "done" | "give_up",
  "actions": [ {"op": "fill"|"select"|"check"|"click", "id": "<element id>", "value": "<text for fill/select>"} ],
  "friction": [ {"kind": "contrast|keyboard|jargon|error_message|account_wall|form_length|hidden_fee|small_target|slow|other",
                 "id": "<element id it concerns, if any>", "title": "short label", "observation": "what happened",
                 "severity": "critical|high|medium|low", "why": "impact on people like you", "fix": "concrete design fix"} ],
  "confidence": 0.0-1.0
}
Rules: at most one "click" and it must be the LAST action. Fill fields before clicking submit. Use the provided test data.
Use "done" only when the page clearly confirms the goal is complete."""


class LLMBrain:
    name = "ai"

    def __init__(self, client, vision: bool = True):
        self.client = client  # agents.llm_client.LLMClient (rate limited, retried, metered)
        self.vision = vision
        self.fallback = HeuristicBrain()
        self.errors = 0

    def _elements(self, sess, obs) -> tuple[str, dict]:
        lines, idmap = [], {}
        els = sorted(obs["elements"], key=lambda e: (not e["in_view"], e["page_y"]))[:90]
        for e in els:
            idmap[e["id"]] = e
            bits = [f'[{e["id"]}] {e["role"]} "{e["name"][:70]}"']
            if e.get("is_field"):
                if e["type"]:
                    bits.append(f"type={e['type']}")
                if e.get("value"):
                    bits.append(f"value='{e['value'][:30]}'")
                if e.get("required"):
                    bits.append("required")
                if e.get("describedby"):
                    bits.append(f"hint='{e['describedby'][:80]}'")
                if e.get("options"):
                    bits.append("options=" + "|".join(o["text"][:20] for o in e["options"][:8]))
            status, _ = P.see(sess.persona, e)
            if status == "blind":
                bits.append(f"CANNOT SEE (contrast {e['contrast']}:1)")
            elif status == "strain":
                bits.append(f"faint, hard to read ({e['contrast']}:1)")
            if sess.t.get("input") == "keyboard" and not e["focusable"]:
                bits.append("CANNOT REACH with keyboard")
            if e.get("disabled"):
                bits.append("disabled")
            lines.append(" ".join(bits))
        return "\n".join(lines), idmap

    def decide(self, sess, obs) -> Plan:
        try:
            return self._decide(sess, obs)
        except Exception as exc:  # noqa: BLE001
            self.errors += 1
            sess.history.append(f"(model error: {str(exc)[:80]}; used rule engine)")
            if self.errors == 1:
                from ..agents.bus import trace

                trace(sess.run["id"], f"persona:{sess.persona['id']}", "fell back", f"Using the rule engine: {str(exc)[:160]}")
            return self.fallback.decide(sess, obs)

    def _decide(self, sess, obs) -> Plan:
        listing, idmap = self._elements(sess, obs)
        data = {k: v for k, v in sess.data.items()}
        data.update(sess.overrides)
        errors = "; ".join(e["text"] for e in obs.get("errors", [])) or "none"
        user_text = (
            f"PERSONA\n{personas_mod.describe_for_llm(sess.persona)}\n\n"
            f"GOAL: {sess.journey['goal']}\nTEST DATA: {json.dumps(data)}\n"
            f"PATIENCE LEFT: {max(0, round(sess.patience, 1))} of {sess.t.get('patience')}\n\n"
            f"HISTORY:\n" + ("\n".join(sess.history[-8:]) or "(start)") + "\n\n"
            f"PAGE: {obs['title']} | {obs['url']}\nVISIBLE ERRORS: {errors}\n"
            f"PAGE TEXT (excerpt): {obs['text'][:1400]}\n\nINTERACTIVE ELEMENTS:\n{listing}"
        )
        content: list = [{"type": "text", "text": user_text}]
        if self.vision:
            try:
                img = sess.page.screenshot(type="jpeg", quality=55)
                content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(img).decode(), "detail": "low"}})
            except Exception:
                pass
        out = self.client.chat_json([{"role": "system", "content": SYSTEM}, {"role": "user", "content": content}],
                                    agent=f"persona:{sess.persona['id']}", attempts=2, timeout=45)
        thought = (out.get("thought") or "").strip()[:400] or None
        status = out.get("status", "continue")
        friction = [f for f in (out.get("friction") or []) if isinstance(f, dict) and f.get("title")][:3]
        kinds = {"contrast", "keyboard", "jargon", "error_message", "account_wall", "form_length", "hidden_fee", "small_target", "slow"}
        for f in friction:
            f["kind"] = str(f.get("kind", "other")).lower() if str(f.get("kind", "")).lower() in kinds else "other"
            f["el"] = idmap.get(str(f.get("id"))) if f.get("id") is not None else None
        sev_cost = {"critical": 2.0, "high": 1.2, "medium": 0.6, "low": 0.3}
        for f in friction:
            f["cost"] = sev_cost.get(str(f.get("severity", "medium")).lower(), 0.5)
            if f.get("severity") not in sev_cost:
                f["severity"] = None
        if status == "done":
            return Plan("done", thought=thought, friction=friction, reason="Persona reported the goal complete")
        if status == "give_up":
            return Plan("abandon", thought=thought, friction=friction, reason=thought or "Persona gave up")
        plan = Plan("act", thought=thought, friction=friction, confidence=out.get("confidence"))
        for a in out.get("actions") or []:
            el = idmap.get(str(a.get("id")))
            if not el:
                continue
            op = a.get("op")
            if op in ("fill", "select") and el.get("is_field"):
                val = a.get("value")
                if val is None:
                    continue
                if el["tag"] == "select":
                    opts = el.get("options") or []
                    match = next((o["value"] for o in opts if str(val).lower() in (o["text"].lower(), o["value"].lower())), None)
                    if match is None and opts:
                        match = next((o["value"] for o in opts if str(val).lower() in o["text"].lower()), opts[-1]["value"])
                    val = match
                plan.fills.append((el, val, semantic(el) or "llm"))
            elif op == "check" or (op == "click" and el.get("type") in ("checkbox", "radio")):
                plan.choices.append(el)
            elif op == "click":
                plan.target = el
        if plan.target is None and not plan.fills and not plan.choices:
            return self.fallback.decide(sess, obs)
        return plan
