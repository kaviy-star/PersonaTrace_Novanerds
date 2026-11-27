"""Turns persona friction events and accessibility audits into deduplicated, prioritised findings."""
from __future__ import annotations

import hashlib
import re

SEV_WEIGHT = {"critical": 42, "high": 30, "medium": 17, "low": 7}
SEV_ORDER = ["low", "medium", "high", "critical"]

# type -> catalog entry. {label}, {detail} etc. are filled from event data.
CATALOG: dict[str, dict] = {
    "low_contrast_blocked": {
        "category": "Accessibility", "severity": "high", "wcag": "1.4.3 Contrast (Minimum), AA", "effort": "S",
        "title": "“{label}” is too faint to find",
        "what": "The control renders at {contrast}:1 contrast ({color} on {bg}). WCAG AA needs 4.5:1 for text this size.",
        "why": "People with low vision, cataracts or a glare-heavy screen can't locate the control at all, so the journey stops here.",
        "fix": "Give the control a solid fill or dark text so it reaches at least 4.5:1 (for example #FFFFFF on #3D5A40, 8.3:1), and make primary actions the most visually prominent element on the page.",
    },
    "low_contrast_struggle": {
        "category": "Accessibility", "severity": "medium", "wcag": "1.4.3 Contrast (Minimum), AA", "effort": "S",
        "title": "“{label}” is hard to read",
        "what": "Text renders at {contrast}:1 ({color} on {bg}), below the 4.5:1 minimum.",
        "why": "Readers with aging or low vision slow down, squint or misread the control, and are more likely to give up.",
        "fix": "Darken the text or background until contrast is at least 4.5:1. Avoid light grey for labels and actions.",
    },
    "jargon": {
        "category": "Content", "severity": "medium", "wcag": "3.1.3 Unusual Words, AAA", "effort": "S",
        "title": "Unclear wording: {label}",
        "what": "The label uses terms people may not know: {terms}.",
        "why": "Non-native speakers and first-time visitors pause, translate or guess. Guessing on a payment or medical form erodes confidence.",
        "fix": "Use plain verbs that describe what happens next, for example “{suggest}”. Keep the same wording through the flow.",
    },
    "small_target": {
        "category": "Accessibility", "severity": "medium", "wcag": "2.5.8 Target Size (Minimum), AA", "effort": "S",
        "title": "“{label}” is too small to tap reliably",
        "what": "The target is {w}×{h}px. People with tremor need at least 24×24px, ideally 44×44px.",
        "why": "Missed taps cause hesitation and accidental clicks on nearby controls, especially for older adults.",
        "fix": "Increase the hit area to at least 44px high with padding, and keep 8px spacing from neighbouring targets.",
    },
    "keyboard_blocked": {
        "category": "Accessibility", "severity": "critical", "wcag": "2.1.1 Keyboard, A", "effort": "S",
        "title": "“{label}” can't be reached with a keyboard",
        "what": "The control is a <{tag}> with a click handler but no tabindex or role, so Tab skips it ({tabs} Tab presses tried).",
        "why": "Keyboard and switch users, and many screen reader users, have no way to continue. This is a hard block, not friction.",
        "fix": "Use a native <button> or <a href> for actions. If a custom element is unavoidable, add role=\"button\", tabindex=\"0\" and Enter/Space handlers.",
    },
    "focus_invisible": {
        "category": "Accessibility", "severity": "high", "wcag": "2.4.7 Focus Visible, AA", "effort": "S",
        "title": "Keyboard focus is invisible",
        "what": "Focused controls look identical to unfocused ones. The stylesheet removes the outline (e.g. *:focus {{ outline: none }}).",
        "why": "Keyboard users lose track of where they are and have to guess before pressing Enter.",
        "fix": "Remove the global outline reset and add a :focus-visible style with a 3px outline at 3:1 contrast against the background.",
    },
    "vague_error": {
        "category": "Friction", "severity": "high", "wcag": "3.3.1 Error Identification, A", "effort": "M",
        "title": "Error message doesn't say what's wrong: “{label}”",
        "what": "After submitting, the page shows “{label}” without naming the field or how to fix it.",
        "why": "People re-check every field and guess at formats. Low-confidence users often abandon instead.",
        "fix": "Name the field and the fix next to it (e.g. “Enter a phone number with at least 10 digits”), link it from an error summary, and tie it to the input with aria-describedby.",
    },
    "unassociated_error": {
        "category": "Accessibility", "severity": "medium", "wcag": "3.3.1 Error Identification, A", "effort": "S",
        "title": "Error isn't connected to the field it's about",
        "what": "The message “{label}” isn't linked to an input (no aria-describedby, not next to the field, no role=alert).",
        "why": "Screen reader users don't hear it, and magnifier users zoomed in on the field never see it.",
        "fix": "Place each error beside its field, reference it with aria-describedby and set aria-invalid=\"true\". Announce the summary with role=\"alert\".",
    },
    "data_loss": {
        "category": "Friction", "severity": "critical", "wcag": "3.3.4 Error Prevention, AA", "effort": "M",
        "title": "The form clears everything after an error",
        "what": "When validation fails, all {count} fields come back empty.",
        "why": "People must retype everything, which doubles effort and is a top reason older adults abandon forms.",
        "fix": "Re-render the form with submitted values preserved and only flag the invalid field.",
    },
    "too_many_fields": {
        "category": "Friction", "severity": "medium", "wcag": None, "effort": "M",
        "title": "{count} fields to fill on one page",
        "what": "The form asks for {count} inputs, including some that aren't needed to finish: {extras}.",
        "why": "Every extra field costs time and attention. Impatient users drop off; others wonder why the data is needed.",
        "fix": "Cut to what's needed to finish the task. Make optional fields clearly optional or remove them, and use autocomplete attributes.",
    },
    "placeholder_label": {
        "category": "Accessibility", "severity": "high", "wcag": "3.3.2 Labels or Instructions, A", "effort": "S",
        "title": "Fields use placeholder text instead of labels",
        "what": "{count} inputs rely on placeholder text as the only label ({labels}). It disappears on typing and is low contrast.",
        "why": "People with memory or vision impairments forget what a field was for mid-entry, and screen readers may skip it.",
        "fix": "Add a visible <label for> above every input. Keep hints as separate text linked with aria-describedby.",
    },
    "detour": {
        "category": "Friction", "severity": "high", "wcag": None, "effort": "M",
        "title": "Forced account wall before checkout",
        "what": "The journey goes through a sign-in page. The guest option is a {size}px link at {contrast}:1 contrast.",
        "why": "Forced registration is a leading cause of checkout abandonment. Power users leave and first-timers lose trust.",
        "fix": "Make guest checkout the default. Offer account creation after the order, pre-filled with the details already given.",
    },
    "slow_response": {
        "category": "Friction", "severity": "medium", "wcag": None, "effort": "M",
        "title": "“{label}” takes {seconds}s with no feedback",
        "what": "Clicking it froze the page for {seconds}s. Nothing showed that the request was in progress.",
        "why": "People click again (risking double orders) or assume it's broken and leave.",
        "fix": "Disable the button and show a progress state immediately (“Placing your order…”). Aim for under 1s response.",
    },
    "hidden_fee": {
        "category": "Trust", "severity": "high", "wcag": None, "effort": "S",
        "title": "A fee appears only at the last step",
        "what": "The total rose from {before} to {after} on the payment page with no earlier mention.",
        "why": "Unexpected costs are the most cited reason for cart abandonment and make careful users doubt the site.",
        "fix": "Show every fee in the basket and on product pages, and keep the total identical through checkout.",
    },
    "broken_text": {
        "category": "Trust", "severity": "high", "wcag": None, "effort": "S",
        "title": "Page shows “{label}”",
        "what": "The confirmation shows a placeholder value from the code: “{label}”.",
        "why": "People can't tell if the booking or order went through, so they call support or try again and create duplicates.",
        "fix": "Render the real reference and a full summary of what was booked. Treat missing data as an error, never as text.",
    },
    "dead_end": {
        "category": "Friction", "severity": "high", "wcag": None, "effort": "M",
        "title": "“{label}” does nothing",
        "what": "Activating the control produced no visible change: same page, no message.",
        "why": "People assume the site is broken. Most try once more, then leave.",
        "fix": "Make sure the control performs its action, or explain why it can't (e.g. inline validation), and give feedback within 100ms.",
    },
    "no_progress_indicator": {
        "category": "Friction", "severity": "low", "wcag": "2.4.8 Location, AAA", "effort": "S",
        "title": "Multi-step form with no sense of progress",
        "what": "The journey spans {count} form pages without “Step X of Y” or a progress bar.",
        "why": "People can't judge how much is left, so anxious and busy users are more likely to stop.",
        "fix": "Add a step indicator (“Step 2 of 3”) and name the next step on each Continue button.",
    },
    "too_many_steps": {
        "category": "Friction", "severity": "medium", "wcag": None, "effort": "L",
        "title": "Journey takes {steps} steps (ideal: {ideal})",
        "what": "Completing the task took {steps} interactions against an ideal path of {ideal}.",
        "why": "Each extra step increases drop-off, especially for impatient and low-confidence users.",
        "fix": "Remove detours, merge short pages and pre-fill known information.",
    },
    "llm_observation": {
        "category": "Friction", "severity": "medium", "wcag": None, "effort": "M",
        "title": "{label}",
        "what": "{detail}",
        "why": "{why}",
        "fix": "{fix_text}",
    },
    # ---- audit-only types
    "missing_lang": {
        "category": "Accessibility", "severity": "medium", "wcag": "3.1.1 Language of Page, A", "effort": "S",
        "title": "Page language isn't declared",
        "what": "The <html> element has no lang attribute.",
        "why": "Screen readers may read the page in the wrong accent or voice, and browser translation is less reliable for non-native speakers.",
        "fix": "Add lang=\"en\" (or the correct language) to the <html> element.",
    },
    "img_alt": {
        "category": "Accessibility", "severity": "medium", "wcag": "1.1.1 Non-text Content, A", "effort": "S",
        "title": "Images without alternative text",
        "what": "{count} image(s) have no alt attribute.",
        "why": "Screen reader users hear the file name or nothing at all.",
        "fix": "Add alt text describing the image's purpose, or alt=\"\" if it's decorative.",
    },
    "mouse_only": {
        "category": "Accessibility", "severity": "high", "wcag": "2.1.1 Keyboard, A", "effort": "S",
        "title": "Mouse-only control: “{label}”",
        "what": "A <{tag}> responds to clicks but isn't focusable and has no role.",
        "why": "Keyboard, switch and voice-control users can't operate it.",
        "fix": "Replace with a native <button> or <a href>, or add role, tabindex=\"0\" and key handlers.",
    },
}

AXE_SEVERITY = {"critical": "high", "serious": "high", "moderate": "medium", "minor": "low"}


def norm_path(path: str) -> str:
    p = re.sub(r"^/demo/[a-z]+/v\d+", "", path or "") or "/"
    p = re.sub(r"/\d+(?=/|$)", "/:id", p)
    return p


def norm_label(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()[:60]


def _stem(sel: str | None) -> str | None:
    if not sel:
        return None
    s = re.sub(r":nth-of-type\(\d+\)", "", sel)
    return s if ("." in s or "#" in s or "[" in s) else None


SITE_WIDE = {"missing_lang", "img_alt", "focus_invisible", "placeholder_label"}


def key_for(ev: dict) -> str:
    t = ev["type"]
    path = norm_path(ev.get("path", ""))
    if t in SITE_WIDE:
        return t
    if t == "axe":
        return f"axe|{(ev.get('data') or {}).get('rule', ev.get('label'))}"
    if t == "jargon":
        return f"jargon|{path}"
    if t in ("keyboard_blocked", "mouse_only"):
        stem = _stem(ev.get("selector"))
        return f"keyboard|{path}|{stem or norm_label(ev.get('label'))}"
    if t == "small_target":
        stem = _stem(ev.get("selector"))
        return f"small_target|{stem or norm_label(ev.get('label'))}"
    if t in ("focus_invisible", "placeholder_label", "too_many_fields", "data_loss", "detour", "hidden_fee", "missing_lang", "img_alt", "no_progress_indicator", "too_many_steps"):
        return f"{t}|{path if t not in ('focus_invisible', 'no_progress_indicator', 'too_many_steps') else ev.get('journey', '')}"
    if t == "keyboard_blocked":
        return f"keyboard|{path}|{norm_label(ev.get('label'))}"
    if t == "mouse_only":
        return f"keyboard|{path}|{norm_label(ev.get('label'))}"
    if t in ("low_contrast_blocked", "low_contrast_struggle"):
        return f"contrast|{path}|{norm_label(ev.get('label'))}"
    if t == "llm_observation":
        return llm_key(ev, path)
    if t == "vague_error":
        return f"vague_error|{path}"
    return f"{t}|{path}|{norm_label(ev.get('label'))}"


def llm_key(ev: dict, path: str) -> str:
    """File a model-reported friction under the same root cause as the matching detector finding.

    The model classifies its report (kind) and names the element; that's enough to reuse the
    rule keys, so "Low contrast button" from a persona merges with "'Add to basket' is too faint".
    """
    d = ev.get("data") or {}
    kind, target = d.get("kind", "other"), d.get("target") or ""
    stem = _stem(ev.get("selector"))
    if kind == "contrast" and target:
        return f"contrast|{path}|{norm_label(target)}"
    if kind == "keyboard" and (stem or target):
        return f"keyboard|{path}|{stem or norm_label(target)}"
    if kind == "small_target" and (stem or target):
        return f"small_target|{stem or norm_label(target)}"
    mapped = {"jargon": "jargon", "error_message": "vague_error", "account_wall": "detour", "form_length": "too_many_fields",
              "hidden_fee": "hidden_fee"}
    if kind in mapped:
        return f"{mapped[kind]}|{path}"
    if kind != "other":
        return f"llm|{kind}|{path}"  # same kind of problem on the same page = one finding
    return f"llm|{norm_label(ev.get('label'))}"


LLM_ONLY_KEYS = ("detail", "why", "fix_text", "severity_override", "kind", "target")


class _SafeDict(dict):
    def __missing__(self, k):
        return ""


def _fmt(s: str | None, data: dict) -> str | None:
    if s is None:
        return None
    try:
        return s.format_map(_SafeDict(data))
    except Exception:
        return s


def priority(sev: str, reach: int, total_personas: int, abandoned: int) -> tuple[float, str]:
    score = SEV_WEIGHT.get(sev, 10)
    score += 26 * (reach / max(1, total_personas))
    score += min(28, abandoned * 16)
    score = min(100, round(score, 1))
    label = "P0" if score >= 75 else "P1" if score >= 55 else "P2" if score >= 35 else "P3"
    return score, label


def build(run: dict, sessions: list[dict], events: list[dict], audits: list[dict], personas: dict[str, dict]) -> list[dict]:
    """events: persona friction events; audits: page-level accessibility issues (already event-shaped)."""
    groups: dict[str, dict] = {}
    total_personas = max(1, len(run.get("personas", [])))
    stronger = {"low_contrast_blocked": 2, "low_contrast_struggle": 1, "keyboard_blocked": 2, "mouse_only": 1}

    def merge(ev: dict, source: str):
        k = key_for(ev)
        g = groups.get(k)
        if g is None:
            g = groups[k] = {"key": k, "type": ev["type"], "source": set(), "events": [], "personas": set(), "journeys": set(),
                             "abandoned": set(), "paths": set(), "data": dict(ev.get("data") or {}), "label": ev.get("label", ""),
                             "selector": ev.get("selector"), "stage": ev.get("stage")}
        elif g["type"] == "llm_observation" and ev["type"] != "llm_observation":
            # a detector confirmed what a persona reported: the detector's wording and severity win
            g["type"], g["label"] = ev["type"], ev.get("label", "")
            g["labels"] = []
            g["persona_reports"] = [{"persona": e.get("persona"), "text": (e.get("data") or {}).get("detail", "")}
                                    for e in g["events"] if e["type"] == "llm_observation"]
            g["data"] = {k: v for k, v in g["data"].items() if k not in LLM_ONLY_KEYS}
            g["data"].update(ev.get("data") or {})
            g["selector"] = ev.get("selector") or g.get("selector")
        elif stronger.get(ev["type"], 0) > stronger.get(g["type"], 0):
            g["type"] = ev["type"]
            g["data"].update(ev.get("data") or {})
        corroborating = ev["type"] == "llm_observation" and g["type"] != "llm_observation"
        if corroborating:
            g.setdefault("persona_reports", []).append({"persona": ev.get("persona"), "text": (ev.get("data") or {}).get("detail", "")})
        for dk, dv in ({} if corroborating else (ev.get("data") or {})).items():
            if dk == "nodes" and dk in g["data"]:
                have = {n["html"] for n in g["data"]["nodes"]}
                g["data"]["nodes"].extend(n for n in dv if n["html"] not in have)
            elif dk == "terms" and dk in g["data"] and dv not in g["data"]["terms"]:
                g["data"]["terms"] += ", " + dv
            else:
                g["data"].setdefault(dk, dv)
        g.setdefault("labels", [])
        if ev.get("label") and ev["label"] not in g["labels"] and not corroborating:
            g["labels"].append(ev["label"])
        g["source"].add(source)
        g["events"].append(ev)
        if ev.get("persona"):
            g["personas"].add(ev["persona"])
        if ev.get("journey"):
            g["journeys"].add(ev["journey"])
        if ev.get("caused_abandon") and ev.get("persona"):
            g["abandoned"].add(ev["persona"])
        if ev.get("path"):
            g["paths"].add(norm_path(ev["path"]))
        if ev.get("selector") and not g.get("selector"):
            g["selector"] = ev["selector"]

    for ev in events:
        merge(ev, "persona")
    for ev in audits:
        merge(ev, ev.get("source", "audit"))

    out = []
    for k, g in groups.items():
        t = g["type"]
        cat = CATALOG.get(t)
        data = {"label": g["label"], **g["data"]}
        if t == "jargon":
            labs = g.get("labels", [])[:3]
            data["label"] = ", ".join(f"\u201c{lab[:48]}\u201d" for lab in labs) + ("\u2026" if len(g.get("labels", [])) > 3 else "")
        if t == "axe":
            cat = {
                "category": "Accessibility", "severity": AXE_SEVERITY.get(data.get("impact", "moderate"), "medium"),
                "wcag": data.get("wcag"), "effort": "S", "title": data.get("help", "Accessibility issue"),
                "what": data.get("what", ""), "why": data.get("why", "Assistive technology users may be unable to use this part of the page."),
                "fix": data.get("fix", ""),
            }
        if not cat:
            continue
        sev = data.get("severity_override") or cat["severity"]
        if g["abandoned"]:
            sev = "critical" if sev in ("high", "critical") else "high"
        elif len(g["personas"]) >= 3 and SEV_ORDER.index(sev) < SEV_ORDER.index("high"):
            sev = SEV_ORDER[SEV_ORDER.index(sev) + 1]
        reach = len(g["personas"])
        score, plabel = priority(sev, reach, total_personas, len(g["abandoned"]))
        if not g["personas"]:
            score = round(score * 0.8, 1)
            plabel = "P0" if score >= 75 else "P1" if score >= 55 else "P2" if score >= 35 else "P3"
        evid = []
        quotes = []
        for ev in g["events"]:
            if ev.get("session_id") is not None and len(evid) < 6:
                evid.append({"session_id": ev["session_id"], "step": ev.get("step"), "persona": ev.get("persona"),
                             "screenshot": ev.get("screenshot"), "bbox": ev.get("bbox"), "viewport": ev.get("viewport")})
            if ev.get("thought") and ev.get("persona") and len(quotes) < 4 and ev["persona"] not in {q["persona"] for q in quotes}:
                quotes.append({"persona": ev["persona"], "text": ev["thought"]})
        for rep in g.get("persona_reports", []):
            if rep["persona"] and rep["text"] and len(quotes) < 4 and rep["persona"] not in {q["persona"] for q in quotes}:
                quotes.append({"persona": rep["persona"], "text": rep["text"]})
        why = _fmt(cat["why"], data)
        affected = [personas[p]["name"].split()[0] for p in g["personas"] if p in personas]
        if affected:
            who = ", ".join(affected[:-1]) + (" and " if len(affected) > 1 else "") + affected[-1]
            ab = [personas[p]["name"].split()[0] for p in g["abandoned"] if p in personas]
            why += f" In this run it affected {who}" + (f"; {', '.join(ab)} abandoned the journey here." if ab else ".")
        fid = hashlib.md5((run["id"] + k).encode()).hexdigest()[:12]
        out.append({
            "id": fid, "key": k, "type": t, "run_id": run["id"],
            "category": cat["category"], "severity": sev, "severity_default": sev,
            "wcag": cat.get("wcag"), "effort": cat.get("effort", "M"),
            "title": _fmt(cat["title"], data), "what": _fmt(cat["what"], data), "why": why, "fix": _fmt(cat["fix"], data),
            "personas": sorted(g["personas"]), "abandoned": sorted(g["abandoned"]), "journeys": sorted(g["journeys"]),
            "pages": sorted(g["paths"]), "stage": g.get("stage"), "selector": g.get("selector"), "label": g["label"],
            "sources": sorted(g["source"]), "occurrences": len(g["events"]),
            "evidence": evid, "quotes": quotes, "nodes": data.get("nodes", [])[:6],
            "priority_score": score, "priority": plabel,
            "status": "open", "reviewer_note": "", "reviewed_by": None, "reviewed_at": None,
        })
    out.sort(key=lambda f: -f["priority_score"])
    return out


def health_score(findings: list[dict], sessions: list[dict]) -> int:
    if not sessions:
        return 0
    done = sum(1 for s in sessions if s.get("status") == "completed")
    completion = done / len(sessions)
    penalty = sum({"critical": 9, "high": 5, "medium": 2.2, "low": 0.8}.get(f["severity"], 1) for f in findings if f.get("status") != "rejected")
    return max(0, min(100, round(completion * 55 + max(0, 45 - penalty))))
