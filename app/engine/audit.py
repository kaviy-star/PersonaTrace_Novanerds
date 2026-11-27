"""Page-level accessibility audit: axe-core plus checks axe can't make (placeholder labels, mouse-only widgets...)."""
from __future__ import annotations

import re
from pathlib import Path

AXE_PATH = Path(__file__).resolve().parent.parent / "static" / "vendor" / "axe.min.js"

AXE_FIX = {
    "color-contrast": "Raise text contrast to 4.5:1 (3:1 for large text). Check muted greys, placeholder text and text on images.",
    "label": "Give every input a programmatic label with <label for> or aria-label.",
    "button-name": "Give the button visible text or an aria-label that describes the action.",
    "link-name": "Make link text describe the destination; add aria-label for icon-only links.",
    "document-title": "Add a unique, descriptive <title> to each page.",
    "heading-order": "Use headings in order (h1, then h2...) so the page outline makes sense.",
    "page-has-heading-one": "Add one <h1> that names the page.",
    "select-name": "Associate a <label> with every <select>.",
    "aria-allowed-attr": "Remove ARIA attributes that aren't allowed on this role.",
    "list": "Only put <li> elements directly inside <ul> or <ol>.",
    "autocomplete-valid": "Use valid autocomplete tokens (name, email, tel, postal-code...).",
    "nested-interactive": "Don't nest interactive controls inside each other.",
}


def run_axe(page) -> list[dict]:
    if not AXE_PATH.exists():
        return []
    try:
        if not page.evaluate("typeof window.axe !== 'undefined'"):
            page.add_script_tag(path=str(AXE_PATH))
        res = page.evaluate(
            """async () => {
              const r = await axe.run(document, {
                runOnly: { type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa'] },
                rules: { 'html-has-lang': {enabled:false}, 'image-alt': {enabled:false}, 'target-size': {enabled:false}, 'region': {enabled:false} },
                resultTypes: ['violations'],
              });
              return r.violations.map(v => ({
                id: v.id, impact: v.impact, help: v.help, description: v.description, helpUrl: v.helpUrl, tags: v.tags,
                nodes: v.nodes.slice(0, 8).map(n => ({ target: (n.target || []).join(' '), html: (n.html || '').slice(0, 220),
                  summary: (n.failureSummary || '').slice(0, 300), data: (n.any && n.any[0] && n.any[0].data) || null })),
                count: v.nodes.length,
              }));
            }"""
        )
    except Exception:
        return []
    return res or []


def _wcag(tags: list[str]) -> str | None:
    for t in tags:
        m = re.fullmatch(r"wcag(\d)(\d)(\d+)", t)
        if m:
            level = "AA" if any(x in tags for x in ("wcag2aa", "wcag21aa", "wcag22aa")) else "A"
            return f"{m.group(1)}.{m.group(2)}.{m.group(3)}, {level}"
    return None


def audit_page(page, obs: dict, journey_id: str, stage: str | None) -> list[dict]:
    path = obs["path"]
    base = {"path": path, "journey": journey_id, "stage": stage, "source": "audit"}
    out: list[dict] = []

    if not obs.get("lang"):
        out.append({**base, "type": "missing_lang", "label": "html lang"})
    missing_alt = [i for i in obs.get("imgs", []) if i.get("alt") is None]
    if missing_alt:
        out.append({**base, "type": "img_alt", "label": "images", "data": {"count": len(missing_alt)}})

    ph = [e for e in obs["elements"] if e.get("is_field") and e.get("name_source") == "placeholder"]
    if ph:
        out.append({**base, "type": "placeholder_label", "label": "fields",
                    "data": {"count": len(ph), "labels": ", ".join(f"“{e['placeholder']}”" for e in ph[:4]) + ("…" if len(ph) > 4 else "")}})

    for e in obs["elements"]:
        if not e["native"] and not e["focusable"] and (e["onclick"] or e["role"] == "generic") and e["name"]:
            out.append({**base, "type": "mouse_only", "label": e["name"][:60], "selector": e["selector"], "data": {"tag": e["tag"]}})
        b = e["bbox"]
        if e.get("is_field") and e["type"] in ("checkbox", "radio"):
            small = min(b["w"], b["h"]) < 16
        elif e.get("is_field"):
            small = False
        else:
            small = b["h"] < 24 and (e["tag"] != "a" or e["font_size"] < 13 or not e["native"])
        if small and e["name"]:
            out.append({**base, "type": "small_target", "label": e["name"][:60], "selector": e["selector"],
                        "data": {"w": b["w"], "h": b["h"]}})

    for v in run_axe(page):
        nodes = v.get("nodes", [])
        what = v.get("description", "")
        if v["id"] == "color-contrast" and nodes and nodes[0].get("data"):
            d = nodes[0]["data"]
            what += f" Worst example: {d.get('contrastRatio')}:1 ({d.get('fgColor')} on {d.get('bgColor')}), expected {d.get('expectedContrastRatio')}."
        what += f" Found on {v.get('count', len(nodes))} element(s)."
        out.append({**base, "type": "axe", "source": "axe-core", "label": v["help"], "data": {
            "impact": v.get("impact") or "moderate", "help": v["help"], "wcag": _wcag(v.get("tags", [])),
            "what": what, "fix": AXE_FIX.get(v["id"], v["help"] + "."), "rule": v["id"], "help_url": v.get("helpUrl"),
            "nodes": [{"target": n["target"], "html": n["html"], "summary": n["summary"]} for n in nodes],
        }})
    return out
