"""One persona attempting one journey in a real browser."""
from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .. import db
from ..config import MAX_STEPS, SESSION_TIMEOUT
from ..journeys import persona_data, stage_for
from . import perception as P

OBSERVE_JS = (Path(__file__).parent / "observe.js").read_text()

VAGUE_RE = re.compile(r"error\s*\d+|invalid input|form invalid|^required\.?$|try again|something went wrong|does not meet|declined|failed|^invalid", re.I)
BROKEN_RE = re.compile(r"\b(undefined|null|NaN)\b|\[object Object\]")
EXTRA_FIELD_RE = re.compile(r"company|fax|county|line 2|address2|hear|referr|middle", re.I)
SUGGEST = {
    "fulfilment": "Go to checkout", "consummate": "Place order", "cvv2": "Security code (3 digits on the back)",
    "cvc2": "Security code", "aforementioned": "I agree to the Terms and Privacy Notice", "hereby": "I agree to the Terms",
    "modality": "How would you like to be seen?", "telehealth": "Video call", "encounter": "Appointment", "appt": "Book an appointment",
    "prn": "NHS number (optional)", "dob": "Date of birth", "tel.": "Phone number", "phlebotomy": "Blood test",
    "immunisation": "Vaccination", "facility": "Clinic", "422": "Enter a phone number using digits only",
    "policy requirements": "Use at least 12 characters, including a number and a symbol",
}


LAST_STRAW = {
    "vague_error": "an unclear error", "detour": "the forced account wall", "hidden_fee": "a surprise fee",
    "data_loss": "a form that wiped their input", "too_many_fields": "a long form", "jargon": "confusing wording",
    "slow_response": "a slow response", "dead_end": "a button that did nothing", "low_contrast_struggle": "faint text",
    "small_target": "tiny buttons", "broken_text": "a broken confirmation", "focus_invisible": "invisible focus",
}


@dataclass
class Plan:
    kind: str  # act | abandon | done
    target: dict | None = None
    fills: list = field(default_factory=list)       # (el, value, semantic)
    choices: list = field(default_factory=list)     # elements to click/check before target
    thought: str | None = None
    reason: str | None = None
    friction: list = field(default_factory=list)    # from LLM
    confidence: float | None = None


def semantic(el: dict) -> str | None:
    t = el.get("type", "")
    text = " ".join([el.get("name", ""), el.get("placeholder", ""), el.get("field_name", ""), el.get("field_id", ""), el.get("autocomplete", "")]).lower()
    if t == "password":
        return "confirm_password" if re.search(r"confirm|repeat|again", text) else "password"
    rules = [
        (r"birth|\bdob\b|bday|dd/mm", "dob"), (r"e-?mail", "email"), (r"card|cc-number", "card_number"), (r"expir|\bexp\b|mm/yy|cc-exp", "expiry"),
        (r"cvc|cvv|security code|cc-csc", "cvc"), (r"phone|\btel\b|tel\.|mobile|\btel$", "phone"),
        (r"post ?code|zip|postal", "postcode"), (r"city|town", "city"), (r"line 2|address2|address-line2", None),
        (r"address|street", "address"), (r"country", "country"), (r"first name|given", "first_name"),
        (r"last name|surname|family", "last_name"), (r"company|organisation|fax|county|nhs|prn|search|coupon|promo", None),
        (r"name", "full_name"),
    ]
    for pat, sem in rules:
        if re.search(pat, text):
            return sem
    return None


class Session:
    def __init__(self, *, run: dict, sess: dict, persona: dict, journey: dict, start_url: str, page, brain,
                 emit: Callable[[dict], None], shots_dir: Path, media_prefix: str, audit_hook: Callable):
        self.run, self.sess, self.persona, self.journey = run, sess, persona, journey
        self.page, self.brain, self.emit = page, brain, emit
        self.start_url = start_url
        self.shots_dir, self.media_prefix = shots_dir, media_prefix
        self.audit_hook = audit_hook
        self.t = persona["traits"]
        self.data = persona_data(persona)
        self.overrides: dict[str, str] = {}
        self.patience = float(self.t.get("patience", 10))
        self.sentiment = 0.72
        self.events: list[dict] = []
        self.steps: list[dict] = []
        self.idx = 0
        self.once: set = set()
        self.tried: dict[str, int] = {}
        self.err_attempts: dict[str, int] = {}
        self.fixed: set = set()
        self.filled: dict[str, dict] = {}
        self.first_total = None
        self.form_pages: set = set()
        self.indicator_seen = False
        self.stages_reached: list[str] = []
        self.last_action_path = None
        self.last_hash = None
        self.pending_thought: list[str] = []
        self.history: list[str] = []
        self.est_seconds = 0.0
        self.outcome = None
        self.outcome_reason = ""
        self._pending_events: list[dict] = []
        self.visits: dict[str, int] = {}

    # ------------------------------------------------------------------ helpers
    def voice(self, key: str, **kw) -> str:
        tpl = self.persona["voice"].get(key, "")
        try:
            return tpl.format(goal=self.journey["goal"], **kw)
        except Exception:
            return tpl

    def observe(self) -> dict:
        for _ in range(3):
            try:
                return self.page.evaluate(OBSERVE_JS)
            except Exception:
                self.page.wait_for_timeout(400)
        return self.page.evaluate(OBSERVE_JS)

    def event(self, etype: str, obs: dict, label: str = "", cost: float = 0.0, el: dict | None = None,
              data: dict | None = None, thought: str | None = None, once_key: str | None = None, persona_level: bool = True) -> dict | None:
        k = once_key or f"{etype}|{obs.get('path')}|{label}"
        if k in self.once:
            return None
        self.once.add(k)
        ev = {
            "type": etype, "label": label, "cost": round(cost, 2), "path": obs.get("path"), "url": obs.get("url"),
            "stage": stage_for(self.journey, obs.get("path", "")), "journey": self.journey["id"],
            "persona": self.persona["id"] if persona_level else None, "session_id": self.sess["id"], "step": self.idx,
            "selector": (el or {}).get("selector"), "data": data or {}, "thought": thought, "caused_abandon": False,
        }
        self.events.append(ev)
        self._pending_events.append(ev)
        if cost:
            self.patience -= cost
            self.sentiment = max(0.02, self.sentiment - cost * 0.075)
            self.est_seconds += cost * 4.5
        if thought:
            self.pending_thought.append(thought)
        return ev

    def loc(self, el: dict):
        return self.page.locator(f'[data-pa="{el["id"]}"]').first

    def shot(self, el: dict | None) -> tuple[str, dict | None]:
        bbox = None
        if el is not None:
            try:
                lc = self.loc(el)
                lc.scroll_into_view_if_needed(timeout=1500)
                b = lc.bounding_box(timeout=1500)
                if b:
                    bbox = {"x": round(b["x"]), "y": round(b["y"]), "w": round(b["width"]), "h": round(b["height"])}
            except Exception:
                pass
        name = f"{self.idx:02d}.jpg"
        path = self.shots_dir / name
        try:
            self.page.screenshot(path=str(path), type="jpeg", quality=72)
        except Exception:
            pass
        return f"{self.media_prefix}/{name}", bbox

    def record(self, obs: dict, action: dict, outcome: str, el: dict | None = None, fills: list | None = None, thought: str | None = None, shot=None):
        img, bbox = shot if shot else self.shot(el)
        words = min(obs.get("word_count", 0), 260)
        read = words / max(60, self.t.get("reading_wpm", 220)) * 60 * (0.25 if self.t.get("skims") else 0.55)
        per_field = 9 if self.t.get("dexterity") == "reduced" else 7 if self.t.get("vision") == "low" else 2.5 if self.t.get("skims") else 4.5
        self.est_seconds += read + per_field * len(fills or []) + (3.5 if self.t.get("dexterity") == "reduced" else 1.4)
        thought_text = thought or " ".join(self.pending_thought) or None
        step = {
            "idx": self.idx, "url": obs.get("url"), "path": obs.get("path"), "title": obs.get("title"),
            "stage": stage_for(self.journey, obs.get("path", "")), "action": action, "outcome": outcome,
            "fills": [{"label": (f[0].get("name") or f[0].get("placeholder") or f[2] or "field")[:60], "value": self._mask(f[2], f[1]), "semantic": f[2]} for f in (fills or [])],
            "thought": thought_text, "events": [{"type": e["type"], "label": e["label"], "cost": e["cost"]} for e in self._pending_events],
            "sentiment": round(self.sentiment, 3), "patience": round(max(0.0, self.patience), 2),
            "patience_max": self.t.get("patience", 10), "elapsed": round(self.est_seconds, 1),
            "screenshot": img, "bbox": bbox, "viewport": obs.get("viewport"), "zoom": self.persona["emulation"].get("zoom", 1),
        }
        for e in self._pending_events:
            e.setdefault("screenshot", img)
            e["screenshot"] = e.get("screenshot") or img
            e["bbox"], e["viewport"] = bbox, obs.get("viewport")
        db.add_step(self.sess["id"], self.idx, step)
        self.steps.append(step)
        self.emit({"kind": "step", "session_id": self.sess["id"], "persona": self.persona["id"], "idx": self.idx,
                   "thought": thought_text, "screenshot": img, "outcome": outcome, "action": action.get("label") or action.get("op"),
                   "patience": step["patience"], "patience_max": step["patience_max"], "sentiment": step["sentiment"],
                   "events": step["events"], "stage": step["stage"]})
        self.history.append(f"Step {self.idx}: {action.get('op')} {action.get('label','')} -> {outcome}")
        self.pending_thought = []
        self._pending_events = []
        self.idx += 1

    @staticmethod
    def _mask(sem, val):
        if sem in ("password", "confirm_password", "card_number", "cvc"):
            return "•" * min(12, len(str(val)))
        return str(val)

    def value_for(self, el: dict, sem: str | None, obs: dict) -> str | None:
        if sem is None:
            return None
        if sem in self.overrides:
            return self.overrides[sem]
        if sem in ("password", "confirm_password"):
            hint = (el.get("describedby", "") + " " + el.get("name", "")).lower()
            if re.search(r"character|symbol|number", hint):
                self.overrides["password"] = self.overrides["confirm_password"] = "Sunflower#2291"
                return "Sunflower#2291"
            return self.data["password"]
        if sem == "dob" and el.get("type") != "date" and re.search(r"dd/mm", el.get("placeholder", "").lower()) and self.t.get("tech") == "high":
            return "14/03/1951"
        return self.data.get(sem)

    # ------------------------------------------------------------------ main loop
    # ------------------------------------------------------------------ agent loop steps
    # The loop itself is a LangGraph state machine (app/agents/persona_graph.py):
    #   observe -> think -> act -> observe ... until a step reports that the session ended.
    def begin(self) -> None:
        self._pending_events = []
        self.page.goto(self.start_url, wait_until="domcontentloaded")
        self.page.wait_for_load_state("networkidle", timeout=8000)
        self.pending_thought.append(self.voice("start"))
        self._noop = 0
        self._t_start = time.time()
        self._model_time = 0.0  # time spent waiting for the model isn't the persona's time
        self._obs: dict | None = None
        self._plan: Plan | None = None

    def step_observe(self) -> bool:
        """Perceive the page and check end conditions. Returns True when the session is over."""
        if self.idx >= MAX_STEPS:
            self.abandon(self.observe(), f"Gave up after {MAX_STEPS} steps")
            return True
        obs = self._obs = self.observe()
        if time.time() - self._t_start - self._model_time > SESSION_TIMEOUT:
            self.abandon(obs, f"Session timed out after {SESSION_TIMEOUT}s")
            return True
        stage = stage_for(self.journey, obs["path"])
        if stage and (not self.stages_reached or self.stages_reached[-1] != stage):
            self.stages_reached.append(stage)
        self.audit_hook(self.page, obs, self.journey["id"], stage)
        if self.last_hash != obs["hash"]:
            self.visits[obs["path"]] = self.visits.get(obs["path"], 0) + 1
        self.last_hash = obs["hash"]
        if self.visits.get(obs["path"], 0) > 4:
            self.pending_thought.append("I keep ending up back here. I'm going round in circles.")
            self.abandon(obs, "Went round in circles")
            return True
        if self.success(obs):
            self.page_events(obs)
            self.pending_thought.append(self.voice("success"))
            self.record(obs, {"op": "done", "label": "Goal reached"}, "done")
            self.finish("completed", "Reached the goal")
            return True
        self.page_events(obs)
        self.handle_errors(obs)
        if self.patience <= 0:
            self.abandon(obs, "Ran out of patience")
            return True
        return False

    def step_think(self) -> bool:
        """Ask the brain (model or rules) what this persona does next. Returns True when the session is over."""
        obs = self._obs
        t_think = time.time()
        plan = self._plan = self.brain.decide(self, obs)
        self._model_time += time.time() - t_think
        if plan.thought:
            self.pending_thought.insert(0, plan.thought)
        for fr in plan.friction:
            el = fr.get("el")
            self.event("llm_observation", obs, label=fr.get("title", "Observation")[:90], cost=fr.get("cost", 0.4), el=el,
                       data={"detail": fr.get("observation", ""), "why": fr.get("why", "Reported by the persona during the session."),
                             "fix_text": fr.get("fix", "Review this step with the persona's needs in mind."), "severity_override": fr.get("severity"),
                             "kind": fr.get("kind", "other"), "target": (el or {}).get("name", "")},
                       thought=None, once_key=f"llm|{obs['path']}|{fr.get('kind')}|{(el or {}).get('name') or fr.get('title', '')}")
        if plan.kind == "done":
            self.record(obs, {"op": "done", "label": "Persona believes goal is reached"}, "done")
            self.finish("completed", plan.reason or "Persona reported success")
            return True
        if plan.kind == "abandon":
            self.abandon(obs, plan.reason or "Couldn't find a way forward")
            return True
        return False

    def step_act(self) -> bool:
        """Carry out the plan in the browser. Returns True when the session is over."""
        plan = self._plan
        result = self.execute(plan, self._obs)
        if result == "blocked":
            if self.patience <= 0 or (plan.reason or "").startswith("Couldn't select"):
                self.abandon(self.observe(), plan.reason or "Blocked")
                return True
            return False
        if result == "no_change":
            self._noop += 1
            if self._noop >= 3:
                self.abandon(self.observe(), "Nothing on the page moved them forward")
                return True
        else:
            self._noop = 0
        if self.patience <= 0:
            self.abandon(self.observe(), "Ran out of patience")
            return True
        return False

    def success(self, obs: dict) -> bool:
        s = self.journey.get("success") or {}
        text = obs.get("text", "").lower()
        if s.get("url_contains") and s["url_contains"] in (obs.get("path") or ""):
            return True
        return any(t in text for t in s.get("text_any", []))

    # ------------------------------------------------------------------ page-level perception
    def page_events(self, obs: dict) -> None:
        m = BROKEN_RE.search(obs.get("text", ""))
        if m:
            snippet = obs["text"][max(0, m.start() - 6): m.end() + 2].strip()
            self.event("broken_text", obs, label=snippet, cost=P.cost(self.persona, "broken_text") + self.t.get("trust_sensitivity", 0.5),
                       thought=self.voice("broken_text", text=snippet))
        if obs.get("total") is not None:
            if self.first_total is None:
                self.first_total = obs["total"]
            elif obs["total"] > self.first_total + 0.009:
                c = 3.2 * self.t.get("trust_sensitivity", 0.5)
                self.event("hidden_fee", obs, label="total", cost=c, data={"before": f"£{self.first_total:.2f}", "after": f"£{obs['total']:.2f}"},
                           thought=self.voice("hidden_fee"), once_key="hidden_fee")
        fields = [e for e in obs["elements"] if e.get("is_field") and e["type"] not in ("checkbox", "radio")]
        if obs.get("step_indicator"):
            self.indicator_seen = True
        has_pw = any(e["type"] == "password" for e in fields)
        wants_account = any(k in self.journey.get("keywords", []) for k in ("sign up", "open an account", "create account"))
        if has_pw and not wants_account:
            guest = next((e for e in obs["elements"] if "guest" in e["name"].lower()), None)
            self.event("detour", obs, label="account wall", cost=P.cost(self.persona, "detour"), el=guest,
                       data={"size": round(guest["font_size"]) if guest else "?", "contrast": guest["contrast"] if guest else "?"},
                       thought=self.voice("detour"))
        jt, jtext = [], None
        for txt in obs.get("labels_text", []):
            terms, _ = P.understand(self.persona, txt)
            if terms:
                jt += [t for t in terms if t not in jt]
                jtext = jtext or txt
        if jt:
            _, jc = P.understand(self.persona, jtext)
            self.event("jargon", obs, label=jtext[:60], cost=jc, data={"terms": ", ".join(jt[:5]), "suggest": SUGGEST.get(jt[0].lower(), "plain words")},
                       thought=self.voice("jargon", label=jtext[:50]))
        ph = [e for e in fields if e.get("name_source") == "placeholder"]
        if ph:
            c = P.cost(self.persona, "placeholder_label")
            if c:
                self.event("placeholder_label", obs, label="fields", cost=c,
                           data={"count": len(ph), "labels": ", ".join(f"“{e['placeholder']}”" for e in ph[:4])},
                           thought="Once I start typing, the grey hint vanishes and I can't remember what the box wanted.")
        low_labels = [e for e in fields if e.get("label_contrast") and e["label_contrast"] < 4.5]
        if low_labels:
            st, c = P.see(self.persona, low_labels[0], contrast=low_labels[0]["label_contrast"])
            if st != "ok":
                e0 = low_labels[0]
                self.event("low_contrast_struggle", obs, label="Form field labels", cost=c, el=e0,
                           data={"contrast": e0["label_contrast"], "color": "light grey", "bg": "white"},
                           thought=self.voice("struggle_see", label="the field labels"))

    # ------------------------------------------------------------------ errors
    def handle_errors(self, obs: dict) -> None:
        if not obs.get("errors") or self.last_action_path != obs["path"]:
            return
        errs = [e for e in obs["errors"] if e["text"]]
        if not errs:
            return
        err = errs[0]
        text = err["text"]
        fields = [e for e in obs["elements"] if e.get("is_field") and e["type"] not in ("checkbox", "radio")]
        labels = [(e, (e["name"] or e["placeholder"]).lower()) for e in fields]
        mentioned = [e for e, lab in labels if lab and any(w in text.lower() for w in re.findall(r"[a-z]{4,}", lab))]
        tied = [e for e in obs["elements"] if e["id"] in {x.get("associated") for x in errs} | {x.get("near") for x in errs}]
        vague = bool(VAGUE_RE.search(text)) or (not tied and not mentioned)
        attempts = self.err_attempts.get(obs["path"], 0) + 1
        self.err_attempts[obs["path"]] = attempts
        terms, jc = P.understand(self.persona, text)
        if vague:
            self.event("vague_error", obs, label=text[:90], cost=P.cost(self.persona, "vague_error") + jc * 0.5,
                       data={"suggest": "Name the field and how to fix it"}, thought=self.voice("vague_error", error=text[:70]),
                       once_key=f"vague|{obs['path']}|{attempts}")
        else:
            self.event("specific_error", obs, label=text[:90], cost=P.cost(self.persona, "specific_error"),
                       thought=self.voice("specific_error"), once_key=f"spec|{obs['path']}|{attempts}")
        if not any(x.get("associated") or x.get("near") or x.get("role_alert") for x in errs):
            self.event("unassociated_error", obs, label=text[:90], cost=0.3 if self.t.get("vision") == "low" else 0,
                       persona_level=self.t.get("vision") == "low", once_key=f"unassoc|{obs['path']}")
        prev = self.filled.get(obs["path"], {})
        now = {e["selector"]: e.get("value") for e in fields}
        lost = [s for s, v in prev.items() if v and s in now and not now[s]]
        if len(lost) >= 2:
            self.event("data_loss", obs, label="form", cost=P.cost(self.persona, "data_loss"), data={"count": len(lost)},
                       thought=self.voice("data_loss"), once_key=f"loss|{obs['path']}")
        # decide which field to fix
        targets = [semantic(e) for e in tied + mentioned if semantic(e)]
        if not targets:
            order = ["phone", "dob", "password", "postcode", "card_number", "email"]
            present = {semantic(e) for e in fields}
            targets = [s for s in order if s in present and s not in self.fixed][:1]
        for sem in targets[:1]:
            self.fixed.add(sem)
            if sem == "phone":
                self.overrides["phone"] = re.sub(r"\D", "", self.data["phone"])
            elif sem == "dob":
                el = next((e for e in fields if semantic(e) == "dob"), {})
                self.overrides["dob"] = "1951-03-14" if el.get("type") == "date" else "14/03/1951"
            elif sem in ("password", "confirm_password"):
                self.overrides["password"] = self.overrides["confirm_password"] = "Sunflower#2291"
            elif sem == "card_number":
                self.overrides["card_number"] = re.sub(r"\D", "", self.data["card_number"])
        if targets:
            self.pending_thought.append(self.voice("retry"))
        if attempts > 3:
            self.patience = min(self.patience, 0)

    # ------------------------------------------------------------------ execution
    def execute(self, plan: Plan, obs: dict) -> str:
        target = plan.target
        page = self.page
        fills_done = []
        keyboard = self.t.get("input") == "keyboard"
        # perception check of the target itself (LLM plans included)
        if target is not None:
            status = self.check_target(target, obs)
            if status != "ok":
                self.patience -= 1.0
                why = "couldn't see it" if status == "blind" else "couldn't reach it with the keyboard"
                self.history.append(f"You tried \"{target['name'][:50]}\" but you {why}. Choose something else or give up.")
                self.record(obs, {"op": "blocked", "label": target["name"][:60]}, "blocked", el=target)
                return "blocked"
        # choices (radios, checkboxes, custom option widgets)
        for ch in plan.choices:
            if keyboard and not ch["focusable"]:
                self.event("keyboard_blocked", obs, label=ch["name"][:60], el=ch, cost=0,
                           data={"tag": ch["tag"], "tabs": 40}, thought=self.voice("keyboard_blocked", label=ch["name"][:40]))
                self.mark_abandon_cause()
                plan.reason = f"Couldn't select \u201c{ch['name'][:30]}\u201d with the keyboard"
                self.record(obs, {"op": "blocked", "label": ch["name"][:60]}, "blocked", el=ch)
                return "blocked"
            if not keyboard and P.miss_target(self.persona, ch):
                self.event("small_target", obs, label=ch["name"][:60] or "option", cost=0.8, el=ch, data={"w": ch["bbox"]["w"], "h": ch["bbox"]["h"]},
                           thought=self.voice("tiny_target", label=ch["name"][:40] or "the box"))
            terms, jc = P.understand(self.persona, ch["name"])
            if terms:
                self.event("jargon", obs, label=ch["name"][:60], cost=jc, el=ch,
                           data={"terms": ", ".join(terms), "suggest": SUGGEST.get(terms[0].lower(), "plain words")},
                           thought=self.voice("jargon", label=ch["name"][:50]))
            try:
                if keyboard:
                    self.loc(ch).focus()
                    page.keyboard.press("Space")
                elif ch.get("is_field"):
                    self.loc(ch).check(timeout=2500, force=True)
                else:
                    self.loc(ch).click(timeout=2500)
                fills_done.append((ch, ch["name"][:40] or "selected", "choice"))
            except Exception:
                pass
        # text fields and selects
        for el, val, sem in plan.fills:
            label = el.get("name") or el.get("placeholder") or ""
            terms, jc = P.understand(self.persona, label)
            if terms:
                self.event("jargon", obs, label=label[:60], cost=jc, el=el,
                           data={"terms": ", ".join(terms), "suggest": SUGGEST.get(terms[0].lower(), "a plain-language label")},
                           thought=self.voice("jargon", label=label[:50]))
            try:
                lc = self.loc(el)
                if el["tag"] == "select":
                    lc.select_option(val, timeout=2500)
                else:
                    lc.fill(str(val), timeout=2500)
                fills_done.append((el, val, sem))
            except Exception:
                try:
                    if el["tag"] != "select":
                        self.loc(el).type(str(val), timeout=2500)
                        fills_done.append((el, val, sem))
                except Exception:
                    pass
        if fills_done:
            n_fields = len([e for e in obs["elements"] if e.get("is_field") and e["type"] not in ("checkbox", "radio")])
            if n_fields > 8:
                extras = [e.get("name") or e.get("placeholder") for e in obs["elements"] if e.get("is_field") and EXTRA_FIELD_RE.search((e.get("name") or "") + " " + (e.get("placeholder") or "") + " " + e.get("field_name", ""))]
                self.event("too_many_fields", obs, label="form", cost=P.cost(self.persona, "too_many_fields"),
                           data={"count": n_fields, "extras": ", ".join(x.strip("*") for x in extras[:4]) or "several optional fields"},
                           thought=self.voice("too_many_fields"))
            self.form_pages.add(obs["path"])
            if len(self.form_pages) >= 3 and not self.indicator_seen:
                self.event("no_progress_indicator", obs, label="journey", cost=P.cost(self.persona, "no_progress_indicator"),
                           data={"count": len(self.form_pages)}, thought=self.voice("no_progress"), once_key="noprog")
            # remember what we typed to detect data loss later
            cur = self.observe()
            self.filled[obs["path"]] = {e["selector"]: e.get("value") for e in cur["elements"] if e.get("is_field") and e["type"] not in ("checkbox", "radio", "password")}
            # re-resolve target id after re-observing
            if target is not None:
                target = next((e for e in cur["elements"] if e["selector"] == target["selector"] and e["name"] == target["name"]), target)
        if target is None:
            self.record(obs, {"op": "fill", "label": f"Filled {len(fills_done)} fields"}, "progress", fills=fills_done)
            return "progress"

        label = target["name"][:70]
        terms, jc = P.understand(self.persona, label)
        if terms:
            self.event("jargon", obs, label=label, cost=jc, el=target,
                       data={"terms": ", ".join(terms), "suggest": SUGGEST.get(terms[0].lower(), "plain words")},
                       thought=self.voice("jargon", label=label[:50]))
        if P.miss_target(self.persona, target):
            self.event("small_target", obs, label=label, cost=1.0, el=target, data={"w": target["bbox"]["w"], "h": target["bbox"]["h"]},
                       thought=self.voice("tiny_target", label=label[:40]))
        if not self.pending_thought:
            self.pending_thought.append(self.voice("click", label=label[:50]))
        self.patience -= P.base_cost(self.persona)
        shot = self.shot(target)
        before_hash, before_url = obs["hash"], obs["url"]
        self.last_action_path = obs["path"]
        t0 = time.time()
        action = {"op": "click", "label": label, "selector": target.get("selector")}
        try:
            if keyboard:
                action["op"] = "keyboard"
                action["tabs"] = self.keyboard_activate(target, obs)
                page.wait_for_timeout(450)
            else:
                self.loc(target).click(timeout=4000)
            try:
                page.wait_for_load_state("domcontentloaded", timeout=9000)
                page.wait_for_load_state("networkidle", timeout=6000)
            except Exception:
                pass
        except Exception as exc:  # noqa: BLE001
            action["error"] = str(exc)[:120]
        dt = time.time() - t0
        self.est_seconds += dt
        if dt > 2.5:
            self.event("slow_response", obs, label=label, cost=P.cost(self.persona, "slow_response"), el=target,
                       data={"seconds": round(dt, 1)}, thought=self.voice("slow"))
        after = self.observe()
        changed = after["hash"] != before_hash or after["url"] != before_url
        outcome = "progress" if after["url"] != before_url else ("changed" if changed else "no_change")
        if after.get("errors") and after["path"] == obs["path"]:
            outcome = "error"
        if outcome == "no_change" and not target.get("is_field"):
            self.tried[f"{obs['path']}|{label}"] = self.tried.get(f"{obs['path']}|{label}", 0) + 1
            if target.get("disabled"):
                self.event("dead_end", obs, label=label, cost=P.cost(self.persona, "dead_end"), el=target, thought=self.voice("disabled"))
            elif self.tried[f"{obs['path']}|{label}"] >= 1:
                self.event("dead_end", obs, label=label, cost=P.cost(self.persona, "dead_end"), el=target, thought=self.voice("dead_end"))
        if outcome == "progress":
            self.sentiment = min(1.0, self.sentiment + 0.04)
        self.record(obs, action, outcome, el=target, fills=fills_done, shot=shot)
        return outcome

    def check_target(self, target: dict, obs: dict) -> str:
        """Persona-specific perception of a control. Returns ok | blind | keyboard."""
        status, c = P.see(self.persona, target)
        label = target["name"][:70]
        cdata = {"contrast": target["contrast"], "color": target["color"], "bg": target["bg"]}
        if status == "blind":
            self.event("low_contrast_blocked", obs, label=label, cost=0, el=target, data=cdata, thought=self.voice("cant_see"))
            return "blind"
        if status == "strain":
            self.event("low_contrast_struggle", obs, label=label, cost=c, el=target, data=cdata, thought=self.voice("struggle_see", label=label[:50]))
        if self.t.get("input") == "keyboard" and (not target["focusable"]):
            self.event("keyboard_blocked", obs, label=label, cost=0, el=target, data={"tag": target["tag"], "tabs": 40},
                       thought=self.voice("keyboard_blocked", label=label[:40]))
            return "keyboard"
        return "ok"

    def keyboard_activate(self, target: dict, obs: dict) -> int | None:
        page = self.page
        page.evaluate("() => { const b=document.body; b.setAttribute('tabindex','-1'); b.focus(); b.removeAttribute('tabindex'); }")
        for n in range(1, 61):
            page.keyboard.press("Tab")
            cur = page.evaluate("() => document.activeElement && document.activeElement.getAttribute('data-pa')")
            if cur == target["id"]:
                style = page.evaluate("""() => { const s = getComputedStyle(document.activeElement);
                    return [s.outlineStyle, s.outlineWidth, s.outlineColor, s.boxShadow, s.borderColor, s.backgroundColor].join('|'); }""")
                if style == target.get("outline"):
                    self.event("focus_invisible", obs, label="focus", cost=P.cost(self.persona, "focus_invisible"),
                               thought=self.voice("focus_lost"), once_key=f"focus|{obs['path']}")
                if n > 25:
                    self.est_seconds += n * 0.4
                key = "Space" if target.get("type") in ("checkbox", "radio") else "Enter"
                page.keyboard.press(key)
                return n
        raise RuntimeError("Target never received keyboard focus")

    # ------------------------------------------------------------------ endings
    def mark_abandon_cause(self) -> None:
        cands = [e for e in self.events if e.get("persona") and e["type"] not in ("specific_error",)]
        if not cands:
            return
        recent = [e for e in cands if e["step"] == self.idx and e["cost"] > 0.3] or [e for e in cands if e["step"] >= self.idx - 1] or cands
        worst = max(recent, key=lambda e: (e["type"] in ("keyboard_blocked", "low_contrast_blocked"), e["cost"]))
        worst["caused_abandon"] = True

    def abandon(self, obs: dict, reason: str) -> None:
        self.mark_abandon_cause()
        if reason == "Ran out of patience":
            cause = next((e for e in reversed(self.events) if e.get("caused_abandon")), None)
            if cause:
                reason = "Ran out of patience at " + LAST_STRAW.get(cause["type"], cause["type"].replace("_", " "))
        self.pending_thought.append(self.voice("abandon"))
        self.sentiment = max(0.02, self.sentiment - 0.2)
        self.record(obs, {"op": "abandon", "label": reason}, "abandoned")
        self.finish("abandoned", reason)

    def finish(self, status: str, reason: str) -> None:
        self.outcome, self.outcome_reason = status, reason
        if status == "completed":
            ideal = self.journey.get("ideal_steps", 6)
            if self.idx > ideal * 1.6 + 1:
                self.events.append({"type": "too_many_steps", "label": "journey", "cost": 0, "path": "", "journey": self.journey["id"],
                                    "persona": self.persona["id"], "session_id": self.sess["id"], "step": self.idx - 1,
                                    "data": {"steps": self.idx, "ideal": ideal}, "caused_abandon": False})

    def summary(self) -> dict:
        heat: dict[str, float] = {}
        for e in self.events:
            st = e.get("stage") or "other"
            if e.get("persona"):
                heat[st] = round(heat.get(st, 0) + max(e.get("cost", 0), 0.3), 2)
        return {
            "status": self.outcome or "abandoned", "reason": self.outcome_reason, "steps": self.idx,
            "est_seconds": round(self.est_seconds), "sentiment": [s["sentiment"] for s in self.steps],
            "final_sentiment": round(self.sentiment, 2), "stages_reached": self.stages_reached,
            "abandon_stage": (self.stages_reached[-1] if self.stages_reached else None) if self.outcome != "completed" else None,
            "stage_heat": heat, "friction_count": len([e for e in self.events if e.get("persona") and e["cost"] > 0]),
            "patience_left": round(max(0, self.patience), 2),
            "abandon_title": (self.steps[-1].get("title") or "").split("|")[0].strip()[:40] if self.steps and self.outcome != "completed" else None,
        }


# ====================================================================== heuristic brain
class HeuristicBrain:
    """Rule-based persona model. Deterministic and offline."""

    name = "heuristic"

    def score(self, sess: Session, el: dict) -> float:
        name = (el.get("name") or "").lower()
        if not name:
            return -99
        s = 0.0
        best = 0.0
        for k in sess.journey.get("keywords", []):
            if k in name:
                best = max(best, 10 + len(k))
        if best == 0:  # abbreviations and stems: "appt" ~ "appointment", "register" ~ "registration"
            for tok in re.findall(r"[a-z]{3,}", name):
                for k in sess.journey.get("keywords", []):
                    if " " in k or tok == k or tok[0] != k[0]:
                        continue
                    it = iter(k)
                    if (len(tok) >= 4 and k.startswith(tok[:4])) or all(ch in it for ch in tok):
                        best = max(best, 8 + min(len(tok), 6))
        s += best
        for a in sess.journey.get("avoid", []):
            if a in name:
                s -= 30
        if el["role"] == "button" or el["tag"] == "button" or "btn" in el.get("selector", ""):
            s += 3
        b = el["bbox"]
        s += min(4.0, (b["w"] * b["h"]) / 5000)
        if el.get("in_nav"):
            s -= 6 if sess.idx > 0 else 0
        href = el.get("href_path")
        if href:
            if href == el.get("_path"):
                s -= 20
            elif sess.visits.get(href):
                s -= 6
        if el.get("form") and el["role"] == "button":
            s += 4
        s -= 14 * sess.tried.get(f"{el.get('_path','')}|{el['name'][:70]}", 0)
        return s

    def decide(self, sess: Session, obs: dict) -> Plan:
        for e in obs["elements"]:
            e["_path"] = obs["path"]
        clickables = [e for e in obs["elements"] if not e.get("is_field") and e["role"] != "hidden" and not e.get("disabled")]
        scored = sorted(((self.score(sess, e), e) for e in clickables), key=lambda x: -x[0])
        scored = [(s, e) for s, e in scored if s >= 11]
        if not scored:
            return Plan("abandon", reason="Couldn't find anything that looked like the next step")
        top_score = scored[0][0]
        chosen = None
        missed = None
        for s, e in scored:
            if s < top_score * 0.6:
                break
            status, _ = P.see(sess.persona, e)
            if status == "blind":
                sess.check_target(e, obs)
                missed = missed or f"Couldn't see \u201c{e['name'][:40]}\u201d ({e['contrast']}:1 contrast)"
                continue
            if sess.t.get("input") == "keyboard" and not e["focusable"]:
                sess.check_target(e, obs)
                missed = missed or f"Couldn't reach \u201c{e['name'][:40]}\u201d with the keyboard"
                continue
            chosen = e
            break
        if chosen is None:
            sess.mark_abandon_cause()
            return Plan("abandon", reason=missed or "Couldn't perceive or reach the next step")
        plan = Plan("act", target=chosen)
        # fill the form the target submits (or all fields if it's a lone form)
        in_form = chosen.get("form") or chosen["type"] == "submit" or chosen["tag"] == "button"
        if in_form:
            fields = [e for e in obs["elements"] if e.get("is_field")]
            groups: dict[str, list] = {}
            for f in fields:
                if f["type"] == "radio":
                    groups.setdefault(f["field_name"], []).append(f)
            prefs = sess.journey.get("choices", {}).get("radio", [])
            for radios in groups.values():
                if any(r["checked"] for r in radios):
                    continue
                pick = next((r for p in prefs for r in radios if p in r["name"].lower()), radios[0])
                plan.choices.append(pick)
            for f in fields:
                if f["type"] == "checkbox" and not f["checked"] and sess.journey.get("choices", {}).get("agree") and re.search(r"agree|accept|terms|consent|acknowledge", f["name"].lower()):
                    plan.choices.append(f)
            for f in fields:
                if f["type"] in ("checkbox", "radio"):
                    continue
                if f["tag"] == "select":
                    opts = f.get("options") or []
                    cur = next((o for o in opts if o["value"] == f.get("value")), None)
                    prompt_like = cur is None or not cur["value"] or re.search(r"\?|select|choose", cur["text"].lower())
                    if prompt_like:
                        good = [o for o in opts if o["value"] and not re.search(r"\?|select|choose", o["text"].lower())]
                        pick = next((o for p in prefs for o in good if p in o["text"].lower()), good[0] if good else None)
                        if pick:
                            plan.fills.append((f, pick["value"], "choice"))
                    continue
                sem = semantic(f)
                want = sess.value_for(f, sem, obs)
                if want is None:
                    if f.get("required") and not f.get("value"):
                        plan.fills.append((f, "n/a", "unknown"))
                    continue
                if f.get("value") != want:
                    plan.fills.append((f, want, sem))
        # custom (non-native) option widgets that match the journey's preferred choices
        prefs = sess.journey.get("choices", {}).get("radio", [])
        for e in clickables:
            if e["native"] or e is chosen:
                continue
            if any(p == e["name"].lower().strip() or p in e["name"].lower() for p in prefs) and f"choice|{obs['path']}|{e['name']}" not in sess.once:
                sess.once.add(f"choice|{obs['path']}|{e['name']}")
                plan.choices.append(e)
                break
        return plan
