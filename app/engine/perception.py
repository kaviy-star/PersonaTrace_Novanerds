"""How a persona perceives a control: can they see it, understand it, operate it, and what it costs them."""
from __future__ import annotations

import re

JARGON = {
    "fulfilment", "fulfillment", "consummate", "cvv2", "cvc2", "verification value", "aforementioned", "hereby",
    "annexes", "thereto", "inclusive of", "modality", "telehealth", "encounter", "phlebotomy", "immunisation",
    "appt", "prn", "dob", "tel.", "facility", "remit", "beneficiary", "heretofore", "pursuant", "utilise",
    "commence", "terminate", "consignee", "tender", "remittance", "policy requirements", "422",
    "authenticate", "provision", "onboard",
}
ACRONYM_OK = {"UK", "US", "OK", "FAQ", "VAT", "ID", "PIN", "AM", "PM", "GP", "NHS", "COVID", "AER", "FSC", "EU", "SMS", "DD", "MM", "YY", "YYYY", "CTA"}
WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9.'\-]*")


def jargon_terms(text: str) -> list[str]:
    if not text:
        return []
    low = text.lower()
    found = [j for j in JARGON if (j in low if " " in j else re.search(rf"\b{re.escape(j)}" + ("" if j.endswith(".") else r"\b"), low))]
    for w in WORD_RE.findall(text):
        bare = w.strip(".")
        if 2 <= len(bare) <= 4 and bare.isupper() and bare not in ACRONYM_OK and bare.lower() not in found:
            found.append(bare)
    return sorted(set(found), key=len, reverse=True)


def see(persona: dict, el: dict, contrast: float | None = None) -> tuple[str, float]:
    """Returns (status, cost) where status is ok | strain | blind."""
    t = persona["traits"]
    c = el.get("contrast", 21) if contrast is None else contrast
    need = 3.0 if el.get("large_text") else 4.5
    vision = t.get("vision", "typical")
    if vision == "low":
        if c < 2.2:
            return "blind", 0.0
        if c < need:
            return "strain", 1.4
    elif vision == "aging":
        if c < 2.0:
            return "strain", 1.5
        if c < need:
            return "strain", 0.8
    else:
        if c < 1.9:
            return "strain", 0.4
    return "ok", 0.0


def understand(persona: dict, label: str) -> tuple[list[str], float]:
    t = persona["traits"]
    terms = jargon_terms(label)
    if not terms:
        return [], 0.0
    lang, tech = t.get("language", "native"), t.get("tech", "medium")
    if lang == "intermediate":
        return terms, 1.6
    if tech == "low":
        return terms, 0.9
    if tech == "medium":
        return terms, 0.6
    return [], 0.0


def miss_target(persona: dict, el: dict) -> bool:
    """Reduced dexterity: physical target (CSS px x zoom, label included) under ~36px gets missed."""
    if persona["traits"].get("dexterity") != "reduced":
        return False
    zoom = float(persona.get("emulation", {}).get("zoom", 1) or 1)
    b = el.get("bbox") or {}
    w, h = b.get("w", 99), b.get("h", 99)
    lb = el.get("label_bbox")
    if lb:
        w, h = max(w, lb["w"]), max(h, lb["h"])
    return min(w, h) * zoom < 36


def base_cost(persona: dict) -> float:
    return 0.55 if persona["traits"].get("skims") else 0.3


COSTS = {
    "vague_error": {"default": 2.2, "impatient": 3.0, "low_tech": 2.6, "intermediate": 2.6},
    "specific_error": {"default": 0.6},
    "detour": {"default": 1.0, "impatient": 4.6, "first": 1.4},
    "too_many_fields": {"default": 0.6, "impatient": 2.2, "low_tech": 1.2},
    "slow_response": {"default": 0.6, "impatient": 1.8, "low_tech": 1.0},
    "data_loss": {"default": 3.0},
    "dead_end": {"default": 1.5},
    "placeholder_label": {"default": 0.0, "low_vision": 0.9, "low_tech": 0.7},
    "focus_invisible": {"default": 0.0, "keyboard": 0.8},
    "broken_text": {"default": 0.6},
    "no_progress_indicator": {"default": 0.3, "low_tech": 0.8},
}


def cost(persona: dict, kind: str) -> float:
    t = persona["traits"]
    table = COSTS.get(kind, {"default": 0.5})
    tags = []
    if t.get("skims") or t.get("patience", 10) <= 6:
        tags.append("impatient")
    if t.get("tech") == "low":
        tags.append("low_tech")
    if t.get("language") == "intermediate":
        tags.append("intermediate")
    if t.get("vision") == "low":
        tags.append("low_vision")
    if t.get("input") == "keyboard":
        tags.append("keyboard")
    if persona.get("archetype", "").lower().startswith("first"):
        tags.append("first")
    vals = [table[k] for k in tags if k in table]
    return max(vals) if vals else table["default"]
