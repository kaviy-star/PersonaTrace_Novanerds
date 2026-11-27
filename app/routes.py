"""UI pages, JSON API, live stream and exports."""
from __future__ import annotations

import asyncio
import json
import re
import shutil
import time

from fastapi import Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response, StreamingResponse
from fastapi.templating import Jinja2Templates

from . import db, exporters, views
from .config import MAX_PERSONAS_PER_RUN, PERSONA_WORKERS, PRODUCT_NAME, PRODUCT_TAGLINE, PROVIDERS, ROOT, RUNS_DIR, VERSION
from .engine import runner
from .engine.findings import SEV_ORDER, priority
from .journeys import DEMO_APPS, JOURNEYS, VERSIONS
from .personas import BUILTIN, all_personas, get_persona
from .server import app

templates = Jinja2Templates(directory=str(ROOT / "app" / "templates"))
templates.env.globals.update(
    PRODUCT_NAME=PRODUCT_NAME, PRODUCT_TAGLINE=PRODUCT_TAGLINE, VERSION=VERSION, ago=views.ago, fmt_secs=views.fmt_secs,
    sparkline=views.sparkline, STATUS_LABEL=views.STATUS_LABEL, DEMO_APPS=DEMO_APPS, JOURNEYS=JOURNEYS,
)
templates.env.filters["tojson_attr"] = lambda v: json.dumps(v).replace("'", "&#39;")


def render(request: Request, name: str, **ctx) -> HTMLResponse:
    ctx.setdefault("nav", "")
    ctx["ai_ready"] = bool(runner.llm_key())
    ctx["ai_provider"] = PROVIDERS[runner.llm_provider()]["name"]
    ctx["pmap"] = views.persona_map()
    return templates.TemplateResponse(request, name, ctx)


# ------------------------------------------------------------------ pages
@app.get("/", response_class=HTMLResponse)
def overview(request: Request):
    if not db.get_setting("onboarded"):
        return RedirectResponse("/welcome", status_code=303)
    runs = db.list_runs(30)
    latest = next((r for r in runs if r.get("status") == "completed"), None)
    matrix = None
    if latest:
        sessions = db.list_sessions(latest["id"])
        steps = {s["id"]: db.list_steps(s["id"]) for s in sessions}
        matrix = views.journey_matrix(latest, sessions, steps)
    return render(request, "overview.html", nav="overview", runs=[views.run_card(r) for r in runs], latest=latest, matrix=matrix)


@app.get("/welcome", response_class=HTMLResponse)
def welcome(request: Request, step: int = 0):
    return render(request, "welcome.html", nav="welcome", personas=all_personas()[:6], step=max(0, min(step, 4)),
                  workers=PERSONA_WORKERS)


@app.post("/welcome/done")
def welcome_done(next: str = Form("/"), api_key: str = Form(""), provider: str = Form("")):
    db.set_setting("onboarded", "1")
    if api_key.strip() and provider in PROVIDERS:
        db.set_secret(PROVIDERS[provider]["secret"], api_key.strip())
        db.set_setting("llm_provider", provider)
    return RedirectResponse(next if next.startswith("/") and not next.startswith("//") else "/", status_code=303)


@app.get("/architecture", response_class=HTMLResponse)
def architecture(request: Request):
    from .agents import orchestrator, run_graph

    return render(request, "architecture.html", nav="architecture", stats=orchestrator.stats(), jobs=db.job_counts(),
                  workers=PERSONA_WORKERS, graph=run_graph.describe(), node_agent=run_graph.NODE_AGENT)


@app.get("/healthz")
def healthz():
    from .agents import orchestrator

    try:
        db.conn().execute("SELECT 1").fetchone()
        ok_db = True
    except Exception:  # noqa: BLE001
        ok_db = False
    st = orchestrator.stats()
    return JSONResponse({"status": "ok" if ok_db else "degraded", "version": VERSION, "db": ok_db, "agents": st, "jobs": db.job_counts()},
                        status_code=200 if ok_db else 503)


@app.get("/new", response_class=HTMLResponse)
def new_run(request: Request, app_id: str = "larder", v: str = "v1", url: str = "", error: str = ""):
    return render(request, "new.html", nav="new", personas=all_personas(), versions=VERSIONS, sel_app=app_id, sel_v=v, url=url,
                  error=error, max_personas=MAX_PERSONAS_PER_RUN)


@app.get("/runs", response_class=HTMLResponse)
def runs_page(request: Request):
    return render(request, "runs.html", nav="runs", runs=[views.run_card(r) for r in db.list_runs(200)])


@app.get("/runs/{run_id}", response_class=HTMLResponse)
def run_page(request: Request, run_id: str):
    run = db.get_run(run_id)
    if not run:
        raise HTTPException(404)
    sessions = db.list_sessions(run_id)
    steps = {s["id"]: db.list_steps(s["id"]) for s in sessions}
    findings = db.list_findings(run_id)
    matrix = views.journey_matrix(run, sessions, steps)
    last_shot = {sid: (st[-1]["screenshot"] if st else None) for sid, st in steps.items()}
    counts = {k: sum(1 for f in findings if f["priority"] == k) for k in ("P0", "P1", "P2", "P3")}
    reviewed = sum(1 for f in findings if f.get("status") != "open")
    cats = sorted({f["category"] for f in findings})
    others = [r for r in db.list_runs(60) if r["id"] != run_id and r.get("status") == "completed"]
    return render(request, "run.html", nav="runs", run=run, sessions=sessions, steps=steps, findings=findings, matrix=matrix,
                  last_shot=last_shot, counts=counts, reviewed=reviewed, cats=cats, others=others, sev_order=SEV_ORDER,
                  traces=db.list_traces(run_id), pipeline=views.pipeline(run, sessions, db.list_traces(run_id)))


@app.get("/runs/{run_id}/sessions/{sid}", response_class=HTMLResponse)
def replay(request: Request, run_id: str, sid: str, step: int = 0):
    run, sess = db.get_run(run_id), db.get_session(sid)
    if not run or not sess:
        raise HTTPException(404)
    steps = db.list_steps(sid)
    sessions = db.list_sessions(run_id)
    persona = get_persona(sess["persona_id"])
    journey = next((j for j in run["journey_defs"] if j["id"] == sess["journey_id"]), {})
    findings = [f for f in db.list_findings(run_id) if any(e.get("session_id") == sid for e in f.get("evidence", []))]
    return render(request, "replay.html", nav="runs", run=run, sess=sess, steps=steps, persona=persona, journey=journey,
                  sessions=sessions, start_step=step, findings=findings)


@app.get("/runs/{run_id}/report", response_class=HTMLResponse)
def report(request: Request, run_id: str, scope: str = "all"):
    run = db.get_run(run_id)
    if not run:
        raise HTTPException(404)
    sessions = db.list_sessions(run_id)
    steps = {s["id"]: db.list_steps(s["id"]) for s in sessions}
    findings = [f for f in db.list_findings(run_id) if f.get("status") != "rejected"]
    if scope == "accepted":
        findings = [f for f in findings if f.get("status") == "accepted"]
    return render(request, "report.html", run=run, sessions=sessions, findings=findings, scope=scope,
                  matrix=views.journey_matrix(run, sessions, steps))


@app.get("/compare", response_class=HTMLResponse)
def compare(request: Request, a: str = "", b: str = ""):
    runs = [r for r in db.list_runs(200) if r.get("status") == "completed"]
    ctx = {"runs": runs, "a": None, "b": None, "cmp": None}
    if not a and not b:
        # Suggest the most recent v1/v2 pair of the same demo app.
        for r in runs:
            if r.get("version") == "v2":
                pair = next((x for x in runs if x.get("app") == r.get("app") and x.get("version") == "v1"), None)
                if pair:
                    a, b = pair["id"], r["id"]
                    break
    ra, rb = db.get_run(a) if a else None, db.get_run(b) if b else None
    if ra and rb:
        ctx.update(a=ra, b=rb, cmp=views.compare_runs(ra, rb))
        sa, sb = db.list_sessions(ra["id"]), db.list_sessions(rb["id"])
        ctx["ma"] = views.journey_matrix(ra, sa, {s["id"]: db.list_steps(s["id"]) for s in sa})
        ctx["mb"] = views.journey_matrix(rb, sb, {s["id"]: db.list_steps(s["id"]) for s in sb})
    return render(request, "compare.html", nav="compare", **ctx)


@app.get("/personas", response_class=HTMLResponse)
def personas_page(request: Request):
    return render(request, "personas.html", nav="personas", personas=all_personas())


@app.get("/apps", response_class=HTMLResponse)
def apps_page(request: Request):
    return render(request, "apps.html", nav="apps", versions=VERSIONS)


@app.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request, saved: str = ""):
    providers = []
    for pid, p in PROVIDERS.items():
        key = runner.provider_key(pid) or ""
        providers.append({"id": pid, **p, "model": runner.llm_model(pid), "key_hint": (key[:6] + "…" + key[-4:]) if key else "",
                          "key_source": "settings" if db.get_secret(p["secret"]) else ("environment" if key else "")})
    return render(request, "settings.html", nav="settings", saved=saved, providers=providers, current=runner.llm_provider(),
                  jira={k: db.get_setting(f"jira_{k}") or "" for k in ("base_url", "email", "project")},
                  jira_token=bool(db.get_secret("jira_token")))


# ------------------------------------------------------------------ actions
@app.post("/runs")
async def create_run(request: Request):
    form = await request.form()
    kind = form.get("target_kind", "demo")
    personas = [str(p) for p in form.getlist("personas")]
    mode = str(form.get("mode", "heuristic"))
    url = str(form.get("url", "")).strip()
    app_id = str(form.get("app", "larder"))
    try:
        if kind == "url":
            run = runner.create_run(target_kind="url", app=None, version=None, url=url,
                                    goal=str(form.get("goal", "")).strip()[:300] or "complete the main task",
                                    success_text=str(form.get("success_text", ""))[:300], journeys=[], personas=personas, mode=mode)
        else:
            version = "v2" if form.get("version") == "v2" else "v1"
            run = runner.create_run(target_kind="demo", app=app_id, version=version, url=None, goal=None, success_text=None,
                                    journeys=DEMO_APPS.get(app_id, {}).get("journeys", []), personas=personas, mode=mode)
    except runner.RunError as exc:
        from urllib.parse import urlencode

        q = {"error": str(exc), "app_id": app_id, "url": url}
        if kind == "url":
            q["target"] = "url"
        return RedirectResponse("/new?" + urlencode(q), status_code=303)
    return RedirectResponse(f"/runs/{run['id']}", status_code=303)


@app.post("/runs/{run_id}/delete")
def delete_run(run_id: str):
    db.delete_run(run_id)
    shutil.rmtree(RUNS_DIR / run_id, ignore_errors=True)
    return RedirectResponse("/runs", status_code=303)


@app.post("/runs/{run_id}/rerun")
def rerun(run_id: str, version: str = Form("")):
    r = db.get_run(run_id)
    if not r:
        raise HTTPException(404)
    if version not in ("", "v1", "v2"):
        raise HTTPException(400)
    if r["target_kind"] == "demo":
        new = runner.create_run(target_kind="demo", app=r["app"], version=version or r["version"], url=None, goal=None, success_text=None,
                                journeys=r["journeys"], personas=r["personas"], mode=r["mode"])
    else:
        new = runner.create_run(target_kind="url", app=None, version=None, url=r["url"], goal=r["goal"],
                                success_text=",".join(r["journey_defs"][0]["success"]["text_any"]), journeys=[], personas=r["personas"], mode=r["mode"])
    return RedirectResponse(f"/runs/{new['id']}", status_code=303)


@app.get("/api/runs/{run_id}/stream")
async def stream(run_id: str, since: int = 0):
    async def gen():
        seq = since
        idle = 0
        while True:
            evs = runner.events_since(run_id, seq)
            for e in evs:
                seq = e["seq"]
                yield f"data: {json.dumps(e)}\n\n"
                if e["kind"] == "run_finished":
                    return
            if not evs:
                idle += 1
                run = db.get_run(run_id)
                if run and run.get("status") in ("completed", "error") and not runner.events_since(run_id, seq):
                    yield f"data: {json.dumps({'kind': 'run_finished', 'status': run['status']})}\n\n"
                    return
                if idle % 30 == 0:
                    yield ": keep-alive\n\n"
            await asyncio.sleep(0.35)

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.get("/api/runs/{run_id}")
def run_json(run_id: str):
    run = db.get_run(run_id)
    if not run:
        raise HTTPException(404)
    return {"run": run, "sessions": db.list_sessions(run_id), "jobs": db.list_jobs(run_id)}


@app.get("/api/runs/{run_id}/traces")
def run_traces(run_id: str):
    if not db.get_run(run_id):
        raise HTTPException(404)
    return {"traces": db.list_traces(run_id)}


@app.post("/api/findings/{fid}")
async def review_finding(fid: str, request: Request):
    body = await request.json()
    f = db.get_finding(fid)
    if not f:
        raise HTTPException(404)
    upd = {}
    if body.get("status") in ("open", "accepted", "rejected", "needs_info"):
        upd["status"] = body["status"]
        upd["reviewed_at"] = time.time() if body["status"] != "open" else None
        upd["reviewed_by"] = (body.get("reviewer") or db.get_setting("reviewer_name") or "UX lead")
    if "note" in body:
        upd["reviewer_note"] = str(body["note"])[:2000]
    if body.get("severity") in SEV_ORDER:
        upd["severity"] = body["severity"]
        run = db.get_run(f["run_id"])
        score, label = priority(body["severity"], len(f["personas"]), max(1, len(run.get("personas", []))), len(f["abandoned"]))
        upd["priority_score"], upd["priority"] = score, label
    f = db.update_finding(fid, **upd)
    runner.recompute_summary(f["run_id"])
    return f


@app.post("/api/runs/{run_id}/bulk")
async def bulk(run_id: str, request: Request):
    body = await request.json()
    action = body.get("action")
    n = 0
    for f in db.list_findings(run_id):
        if f.get("status") != "open":
            continue
        if action == "accept_urgent" and f["priority"] in ("P0", "P1"):
            db.update_finding(f["id"], status="accepted", reviewed_at=time.time(), reviewed_by=body.get("reviewer") or "UX lead")
            n += 1
    runner.recompute_summary(run_id)
    return {"updated": n}


@app.post("/api/runs/{run_id}/signoff")
async def signoff(run_id: str, request: Request):
    body = await request.json()
    name = str(body.get("name") or "").strip()[:80]
    if not name:
        return JSONResponse({"error": "Enter your name to sign off."}, status_code=400)
    db.set_setting("reviewer_name", name)
    review = {"signed_off": True, "by": name, "at": time.time(), "note": str(body.get("note", ""))[:1000]}
    db.update_run(run_id, review=review)
    return review


@app.get("/runs/{run_id}/export/{kind}")
def export(run_id: str, kind: str, scope: str = "all"):
    run = db.get_run(run_id)
    if not run:
        raise HTTPException(404)
    pmap = views.persona_map()
    fs = exporters.selected(run_id, scope)
    slug = re.sub(r"[^a-z0-9]+", "-", (run.get("target_label") or "run").lower()).strip("-")
    if kind == "jira.csv":
        return Response(exporters.jira_csv(run, fs, pmap), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{slug}-jira.csv"'})
    if kind == "findings.json":
        return Response(exporters.as_json(run, fs, pmap), media_type="application/json",
                        headers={"Content-Disposition": f'attachment; filename="{slug}-findings.json"'})
    if kind == "report.md":
        return PlainTextResponse(exporters.markdown(run, fs, pmap, db.list_sessions(run_id)),
                                 headers={"Content-Disposition": f'attachment; filename="{slug}-report.md"'})
    raise HTTPException(404)


@app.post("/api/runs/{run_id}/jira")
async def jira_push(run_id: str, request: Request):
    body = await request.json()
    run = db.get_run(run_id)
    return exporters.push_jira(run, exporters.selected(run_id, body.get("scope", "accepted")), views.persona_map())


@app.post("/settings")
async def save_settings(request: Request):
    form = await request.form()
    section = form.get("section")
    if section == "ai":
        provider = str(form.get("provider", ""))
        if provider in PROVIDERS:
            db.set_setting("llm_provider", provider)
        for pid, p in PROVIDERS.items():
            key = str(form.get(f"{pid}_api_key", "")).strip()
            if form.get("clear_key") == pid:
                db.set_secret(p["secret"], None)
            elif key:
                db.set_secret(p["secret"], key)
            model = str(form.get(f"{pid}_model", "")).strip()[:80]
            if model:
                db.set_setting(f"{pid}_model", model)
    elif section == "jira":
        for k in ("base_url", "email", "project"):
            db.set_setting(f"jira_{k}", str(form.get(k, "")).strip() or None)
        tok = str(form.get("token", "")).strip()
        if tok:
            db.set_secret("jira_token", tok)
    return RedirectResponse(f"/settings?saved={section}", status_code=303)


@app.post("/api/settings/test-model")
def test_model():
    if not runner.llm_key():
        return {"ok": False, "message": f"No {PROVIDERS[runner.llm_provider()]['name']} key saved yet."}
    try:
        client = runner.make_client()
        reply = client.chat([{"role": "user", "content": "Reply with the word ready."}], agent="settings", json_mode=False, attempts=1, timeout=40)
        return {"ok": True, "message": f"Connected. {PROVIDERS[client.provider]['name']} {client.model} replied: {reply.strip()[:40]}"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": str(exc)[:240]}


@app.post("/personas")
async def add_persona(request: Request):
    form = await request.form()
    name = str(form.get("name", "")).strip()[:60] or "New persona"
    pid = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:20] or db.new_id("p")
    if get_persona(pid) and pid in {p["id"] for p in BUILTIN}:
        pid += "-" + db.new_id()[:4]
    zoom = float(form.get("zoom", "1") or 1)
    p = {
        "id": pid, "name": name, "age": int(form.get("age") or 35), "archetype": str(form.get("archetype", "Custom persona"))[:60],
        "summary": str(form.get("summary", ""))[:600],
        "goals": [g.strip() for g in str(form.get("goals", "")).split("\n") if g.strip()][:5],
        "frustrations": [g.strip() for g in str(form.get("frustrations", "")).split("\n") if g.strip()][:5],
        "traits": {
            "vision": form.get("vision", "typical"), "input": form.get("input", "mouse"), "dexterity": form.get("dexterity", "typical"),
            "language": form.get("language", "native"), "tech": form.get("tech", "medium"), "patience": int(form.get("patience") or 10),
            "reading_wpm": int(form.get("reading_wpm") or 220), "trust_sensitivity": float(form.get("trust") or 0.5),
            "skims": bool(form.get("skims")),
        },
        "emulation": {"width": 1280, "height": 800, "zoom": zoom},
        "color": str(form.get("color", "#475569"))[:9],
    }
    db.save_custom_persona(p)
    return RedirectResponse("/personas#" + pid, status_code=303)


@app.post("/personas/{pid}/delete")
def delete_persona(pid: str):
    db.delete_custom_persona(pid)
    return RedirectResponse("/personas", status_code=303)


@app.get("/favicon.ico")
def favicon():
    return RedirectResponse("/static/mark.svg")
