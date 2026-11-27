"""Findings export: Jira CSV (importer-compatible), Jira REST push, JSON and Markdown."""
from __future__ import annotations

import csv
import io
import json

import httpx

from . import db
from .config import PRODUCT_NAME

JIRA_PRIORITY = {"P0": "Highest", "P1": "High", "P2": "Medium", "P3": "Low"}


def _who(f: dict, pmap: dict) -> str:
    return ", ".join(pmap[p]["name"] for p in f.get("personas", []) if p in pmap) or "Automated audit"


def description(f: dict, pmap: dict, run: dict) -> str:
    lines = [
        f"*What happened*\n{f['what']}",
        f"*Why it matters*\n{f['why']}",
        f"*Suggested fix*\n{f['fix']}",
        f"*Affected personas:* {_who(f, pmap)}",
        f"*Pages:* {', '.join(f.get('pages', [])) or 'n/a'}",
    ]
    if f.get("wcag"):
        lines.append(f"*WCAG:* {f['wcag']}")
    if f.get("selector"):
        lines.append(f"*Element:* {{{{{f['selector']}}}}}")
    for q in f.get("quotes", [])[:2]:
        name = pmap.get(q["persona"], {}).get("name", q["persona"])
        lines.append(f"bq. {q['text']} — {name}")
    if f.get("reviewer_note"):
        lines.append(f"*UX lead note:* {f['reviewer_note']}")
    lines.append(f"_Found by {PRODUCT_NAME} in run {run['id']} ({run.get('target_label')})._")
    return "\n\n".join(lines)


def selected(run_id: str, scope: str) -> list[dict]:
    fs = db.list_findings(run_id)
    if scope == "accepted":
        return [f for f in fs if f.get("status") == "accepted"]
    return [f for f in fs if f.get("status") != "rejected"]


def jira_csv(run: dict, findings: list[dict], pmap: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Summary", "Issue Type", "Priority", "Labels", "Labels", "Labels", "Description"])
    for f in findings:
        w.writerow([
            f"[{f['priority']}] {f['title']}", "Bug", JIRA_PRIORITY.get(f["priority"], "Medium"),
            "ux-finding", f["category"].lower(), f"sev-{f['severity']}", description(f, pmap, run),
        ])
    return buf.getvalue()


def as_json(run: dict, findings: list[dict], pmap: dict) -> str:
    return json.dumps({
        "run": {k: run.get(k) for k in ("id", "target_label", "mode", "created_at", "summary", "review")},
        "findings": [{**{k: f.get(k) for k in ("id", "priority", "priority_score", "severity", "category", "title", "what", "why", "fix",
                                               "wcag", "effort", "pages", "selector", "status", "reviewer_note", "occurrences")},
                      "personas": [pmap.get(p, {}).get("name", p) for p in f.get("personas", [])],
                      "abandoned": [pmap.get(p, {}).get("name", p) for p in f.get("abandoned", [])]} for f in findings],
    }, indent=2)


def markdown(run: dict, findings: list[dict], pmap: dict, sessions: list[dict]) -> str:
    s = run.get("summary") or {}
    out = [f"# UX findings: {run.get('target_label')}", "", s.get("text", ""), "",
           f"Health score: **{s.get('health', '?')}/100**. Completed: {s.get('completed', 0)} of {s.get('total', 0)} sessions.", "",
           "## Sessions", "", "| Persona | Journey | Outcome | Steps | Est. time |", "|---|---|---|---|---|"]
    for x in sessions:
        out.append(f"| {pmap.get(x['persona_id'], {}).get('name', x['persona_id'])} | {x['journey_id']} | {x.get('status')}: {x.get('reason', '')} | {x.get('steps', '')} | {x.get('est_seconds', '')}s |")
    out += ["", "## Findings", ""]
    for f in findings:
        out += [f"### {f['priority']} · {f['title']}", "",
                f"**Severity:** {f['severity']} · **Category:** {f['category']}" + (f" · **WCAG:** {f['wcag']}" if f.get("wcag") else "") + f" · **Status:** {f.get('status')}", "",
                f"**What happened.** {f['what']}", "", f"**Why it matters.** {f['why']}", "", f"**Suggested fix.** {f['fix']}", ""]
        for q in f.get("quotes", [])[:2]:
            out.append(f"> “{q['text']}” — {pmap.get(q['persona'], {}).get('name', q['persona'])}")
        out.append("")
    return "\n".join(out)


def push_jira(run: dict, findings: list[dict], pmap: dict) -> dict:
    base = (db.get_setting("jira_base_url") or "").rstrip("/")
    email, token, project = db.get_setting("jira_email"), db.get_secret("jira_token"), db.get_setting("jira_project")
    if not all([base, email, token, project]):
        return {"ok": False, "error": "Add your Jira site, email, API token and project key in Settings first."}
    created, errors = [], []
    with httpx.Client(timeout=20, auth=(email, token)) as c:
        for f in findings:
            body = {"fields": {
                "project": {"key": project}, "summary": f"[{f['priority']}] {f['title']}"[:250], "issuetype": {"name": "Bug"},
                "labels": ["ux-finding", f["category"].lower()],
                "description": {"type": "doc", "version": 1, "content": [
                    {"type": "paragraph", "content": [{"type": "text", "text": para.replace("*", "")}]}
                    for para in description(f, pmap, run).split("\n\n")]},
            }}
            try:
                r = c.post(f"{base}/rest/api/3/issue", json=body)
                if r.status_code in (200, 201):
                    key = r.json().get("key")
                    created.append(key)
                    db.update_finding(f["id"], jira_key=key, jira_url=f"{base}/browse/{key}")
                else:
                    errors.append(f"{f['title'][:40]}: HTTP {r.status_code} {r.text[:120]}")
            except Exception as exc:  # noqa: BLE001
                errors.append(str(exc)[:120])
    return {"ok": not errors, "created": created, "errors": errors}
