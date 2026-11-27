# PersonaTrace: persona-based UX testing agents

Functional QA tells you a feature works. It doesn't tell you that a 74-year-old at 150% zoom
couldn't find a pale "Add to basket" button, or that a keyboard-only user hit a clickable `<div>`
and had nowhere to go. PersonaTrace sends simulated people through real journeys in a real browser,
records where and why each one struggles, audits accessibility, and gives a UX lead a prioritised,
reviewable findings report.

## What it does

| Capability | Where |
|---|---|
| Persona library with goals, frustrations, abilities and behaviours (6 built in, add your own) | **Personas** |
| Real browser journeys with Playwright: sign-up, checkout, multi-step booking form | **New test** |
| Perception limits enforced per persona: zoom, contrast thresholds, keyboard-only Tab navigation, tremor (missed small targets), jargon comprehension, patience budget | `app/engine/perception.py` |
| Friction detection: dead ends, vague errors, form wipes, forced account walls, hidden fees, slow responses, too many fields, missing progress, broken confirmation text | `app/engine/session.py` |
| Accessibility checks: axe-core (WCAG 2.2 A/AA) plus checks axe can't make (placeholder-only labels, mouse-only widgets, focus visibility, target size) | `app/engine/audit.py` |
| Step-by-step replay: screenshot per step, highlighted target, think-aloud transcript, patience and confidence gauges | Run, then **Watch replay** |
| Prioritised findings with severity, WCAG reference, evidence, persona quotes and a suggested fix | Run page, **Findings** |
| UX lead review: accept, reject or ask for more info, change severity, add notes, sign off | Run page |
| Journey abandonment heatmap ("journey tracks") | Overview, run page, report |
| Before/after comparison of two versions | **Compare** |
| Export: printable/PDF report, Jira CSV, direct Jira issue creation, JSON, Markdown | Run page, **Export** |
| Test any URL, not just the demo apps | **New test**, then **Your URL** |

## Quick start

```bash
uv venv .venv && source .venv/bin/activate      # or: python -m venv .venv
uv pip install -r requirements.txt              # or: pip install -r requirements.txt
playwright install chromium
python run.py
```

Open http://127.0.0.1:8765. The first visit opens a short introduction to the agents and personas.

With Docker: `cp .env.example .env && docker compose up --build`.

**AI mode (optional).** Add an OpenAI or Google Gemini key in **Settings**, or set `OPENAI_API_KEY`
/ `GEMINI_API_KEY` in `.env` (copy `.env.example`). Both go through the same OpenAI-compatible client;
Gemini uses `gemini-3.5-flash-lite` by default. Each provider has its own request rate (`OPENAI_RPM`,
`GEMINI_RPM`), and a 429 pauses every agent together rather than each retrying on its own. Personas then see a screenshot plus an annotated element list each step,
decide in character, think aloud in their own voice and report friction. Without a key, the
offline rule engine runs. It's deterministic, so it's ideal for a live demo.

## Demo script (about 4 minutes)

1. **New test**: choose Larder & Co., **v1**, all six personas, then **Start test run**. Watch the
   live grid as each persona's browser moves through the store at its own zoom level.
2. **Journey tracks**: one of six finishes. Priya (low vision) can't see the 1.6:1 "Add to basket"
   button. Sam (keyboard) can't reach the `<div>` checkout button. Jordan walks out at the forced
   account wall. Harold gives up at "Error 422: invalid input". Tomás leaves at a surprise fee.
3. Select Harold's red stop to open the **replay** at that moment. Step through with the arrow keys.
4. **Findings**: expand the P0, read what happened, why it matters and the fix. Accept it, add a
   note, then **Sign off findings**.
5. **Export**: open the report (print to PDF) or download Jira CSV.
6. **Compare**: **Run the same test on v2**, then compare. Health goes from 9 to 100, 6 of 6
   complete, and every finding moves to Resolved.

## Demo apps

Three small apps are served offline under `/demo/{app}/{v1|v2}/`. v1 has planted problems; v2 is
the same flow with them fixed.

- **Larder & Co.**: e-commerce checkout. Faint button, `<div>` CTA, jargon, account wall,
  11-field form, vague error, hidden fee, slow submit.
- **Fernbank**: bank sign-up. No `lang`, low-contrast labels, hidden password rules, strict date
  format, vague errors, focus outline removed, legalese on a 12px checkbox.
- **CityCare**: three-step clinic booking. "Appt." link, no step indicator, clinical jargon,
  mouse-only time slots, form wiped on error, "Ref: undefined".

## Architecture

A run is a multi-agent system orchestrated with **LangGraph** (see **How it works** in the app for the diagram).
Each run is a compiled `StateGraph` with typed state; model calls go through **LangChain** (`ChatOpenAI`,
which also speaks to Gemini's OpenAI-compatible endpoint).

```
START -> plan ==Send x N==> persona -> collect ==Send x M==> audit -> analyze -+-> explain -> review -+-> report -> END
                                         \____(no pages)_______________/        \__(no model)_________|
                                                                                   explain <-(retry)-- review
```

| Agent | Graph node(s) | Job | Code |
|---|---|---|---|
| Orchestrator | `plan`, `collect` | Plans persona sessions, fans out one branch per persona with the `Send` API, joins them | `app/agents/run_graph.py`, `orchestrator.py` |
| Persona agents | `persona` | One branch per session. Each runs its own LangGraph loop, `observe -> think -> act`, in an isolated browser from a warm worker pool | `app/agents/persona_graph.py`, `persona_agent.py` |
| Accessibility auditor | `audit` | One branch per unique page reached; re-renders the snapshot and runs axe-core plus custom checks | `app/agents/auditor.py` |
| UX analyst | `analyze`, `explain` | Groups by root cause and scores P0 to P3 (rules); with a model, rewrites explanations, themes and an executive summary | `app/agents/analyst.py` |
| Reviewer | `review` | Grounding check on the model's explanations (only affected personas may be named, fixes must be buildable, nothing skipped). Sends failures back to `explain` once with notes, then falls back to rule text | `app/agents/reviewer.py` |
| Reporter | `report` | Summary, health score, model usage, evidence archive | `app/agents/reporter.py` |

Parallel branches write to list channels with an `operator.add` reducer, so persona events and audit
issues merge without locks. Routing is conditional: with no model connected, `analyze` goes straight to
`report`. Shared infrastructure lives in `app/agents/bus.py` (event bus, browser worker pools with retry
and backoff; graph nodes hand work to a pool with `pool.call(...)` because Playwright objects are
thread-bound) and `app/agents/llm_client.py` (LangChain chat model, shared rate limit and 429 cooldown,
token metering per agent). Every agent decision is stored as a trace and streamed to the run page's
**Agent activity** feed.

**Scaling.** `PERSONA_WORKERS` and `AUDIT_WORKERS` set the browser pools. Agents only call
`submit(job)` and `publish(event)`, so moving the queue and bus to Redis and running workers as
separate containers doesn't change agent code.

**Safety.** Custom URLs are checked (http/https only, metadata and link-local always blocked,
private networks optionally with `BLOCK_PRIVATE_URLS=1`). Model and Jira keys are encrypted at
rest. Set `APP_PASSWORD` to require sign-in. `/healthz` reports database, workers and jobs.

## How a persona works

Each session runs in its own browser context with the persona's viewport, zoom
(`device_scale_factor`), locale and motion settings. The loop is a LangGraph (`observe -> think -> act`). Every step:

1. **Observe**: `observe.js` extracts interactive elements with accessible names, computed contrast,
   focusability, bounding boxes, errors and totals.
2. **Perceive**: the persona filter decides whether each control is visible (contrast thresholds by
   vision type), understandable (jargon and abbreviations by language level and tech confidence),
   and operable (keyboard reachability, target size with zoom).
3. **Decide**: the rule engine (goal keywords, prominence, avoid lists) or the model persona brain (LangChain).
   Elements a persona can't perceive are marked `CANNOT SEE` / `CANNOT REACH` for the model and
   refused by the executor, so the model can't cheat.
4. **Act**: fill, select, check, then click, or Tab until focused and press Enter for keyboard users.
   A screenshot is captured with the target highlighted.
5. **React**: friction events cost patience and confidence. When patience runs out, or the path is
   blocked, the persona abandons, and the event that tipped it over is flagged as the cause.

Findings are deduplicated across personas and pages, then scored by severity, reach (share of
personas affected) and whether they caused abandonment. That gives P0 to P3.

## Layout

```
app/
  server.py (middleware, startup), routes.py, views.py, exporters.py, db.py (SQLite), config.py, security.py
  agents/  run_graph.py (LangGraph run), persona_graph.py (LangGraph persona loop), orchestrator.py,
           persona_agent.py, auditor.py, analyst.py, reviewer.py, reporter.py, bus.py, llm_client.py
  engine/  observe.js, perception.py, session.py (+ rule brain), llm.py, audit.py, findings.py, runner.py
  personas.py, journeys.py
  templates/, static/ (CSS, JS, fonts, axe-core)
demo_apps/  router.py + templates for the three apps
tests/      unit tests and end-to-end runs against the demo apps
scripts/    try_run.py (CLI run), shoot.py (screenshots)
data/       SQLite DB and screenshots (git-ignored)
```

Tests: `pip install -r requirements-dev.txt && pytest` (starts its own server; about 20 seconds).
CLI run: `python scripts/try_run.py larder v1 -v` (the server must be running).
