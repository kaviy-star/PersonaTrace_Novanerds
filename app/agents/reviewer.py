"""Reviewer agent: checks the UX analyst's model-written explanations against the evidence before they ship.

It is the critic in a reflect-and-retry loop in the run graph:
    explain -> review --(problems, first round)--> explain (only the flagged findings, with notes) -> review
                     \\--(clean, or second round)--> report
Checks are deterministic, so reviewing costs no model calls:
  - grounding: a finding's explanation may only name personas who were actually affected by it
  - actionability: the fix must be specific enough to build (not a one-liner like "Improve it.")
  - coverage: every top finding sent to the model must come back explained
After the last round, anything still failing reverts to the rule-based text, which is always grounded.
"""
from __future__ import annotations

import re

from ..config import ANALYST_MAX_FINDINGS
from ..personas import all_personas
from .bus import trace

MAX_ROUNDS = 2
MIN_FIX_CHARS = 30


class Reviewer:
    def __init__(self, ctx):
        self.ctx = ctx
        self.run_id = ctx.run_id
        self.pmap = {p["id"]: p for p in all_personas()}

    def _first(self, pid: str) -> str:
        return self.pmap.get(pid, {}).get("name", pid).split()[0]

    def check(self, found: list[dict]) -> dict[str, list[str]]:
        """Problems by finding id."""
        names = {self._first(pid) for pid in self.pmap}
        problems: dict[str, list[str]] = {}
        for f in found[:ANALYST_MAX_FINDINGS]:
            if not f.get("ai_explained"):
                problems.setdefault(f["id"], []).append("No model explanation came back for this finding.")
                continue
            affected = {self._first(p) for p in f["personas"]}
            text = f"{f.get('why', '')} {f.get('fix', '')}"
            stray = sorted(n for n in names - affected if re.search(rf"\b{re.escape(n)}\b", text))
            if stray:
                problems.setdefault(f["id"], []).append(
                    f"Mentions {', '.join(stray)}, who {'was' if len(stray) == 1 else 'were'} not affected by this finding.")
            if len((f.get("fix") or "").strip()) < MIN_FIX_CHARS:
                problems.setdefault(f["id"], []).append("The fix is too vague to build; name the element and the change.")
        return problems

    def review(self, found: list[dict], round_no: int) -> tuple[str, dict[str, list[str]]]:
        """Returns ("retry" | "accept", problems)."""
        problems = self.check(found)
        checked = min(len(found), ANALYST_MAX_FINDINGS)
        if problems and round_no < MAX_ROUNDS:
            trace(self.run_id, "reviewer", "sent back",
                  f"{len(problems)} of {checked} explanations need another pass: {first_problem(problems)}", findings=list(problems))
            return "retry", problems
        if problems:
            reverted = revert(found, problems)
            trace(self.run_id, "reviewer", "approved",
                  f"{checked - len(problems)} of {checked} model explanations approved; {reverted} kept the rule-based text")
        else:
            trace(self.run_id, "reviewer", "approved", f"All {checked} explanations are grounded in what the personas experienced")
        return "accept", problems


def first_problem(problems: dict[str, list[str]]) -> str:
    msg = next(iter(problems.values()))[0]
    return msg[0].lower() + msg[1:]


def revert(found: list[dict], problems: dict[str, list[str]]) -> int:
    """Fall back to rule-based text for findings that still fail review."""
    n = 0
    for f in found:
        if f["id"] not in problems or not f.get("ai_explained"):
            continue
        if "why_rule" in f:
            f["why"] = f.pop("why_rule")
        if "fix_rule" in f:
            f["fix"] = f.pop("fix_rule")
        f["ai_explained"] = False
        n += 1
    return n
