"""End-to-end: the agent pipeline on bundled demo apps with planted issues."""
import time

import pytest

from app import db
from app.engine import runner
from app.journeys import DEMO_APPS

PERSONAS = ["maya", "harold", "priya", "tomas", "jordan", "sam"]


def run_demo(app, version, personas=PERSONAS):
    r = runner.create_run(target_kind="demo", app=app, version=version, url=None, goal=None, success_text=None,
                          journeys=DEMO_APPS[app]["journeys"], personas=personas, mode="heuristic")
    end = time.time() + 240
    while db.get_run(r["id"])["status"] not in ("completed", "error"):
        assert time.time() < end, "run timed out"
        time.sleep(0.5)
    return db.get_run(r["id"])


@pytest.mark.e2e
def test_larder_v1_planted_issues_found(live_server):
    run = run_demo("larder", "v1")
    assert run["status"] == "completed"
    outcome = {s["persona_id"]: s for s in db.list_sessions(run["id"])}
    assert outcome["maya"]["status"] == "completed"
    assert "contrast" in outcome["priya"]["reason"]
    assert "keyboard" in outcome["sam"]["reason"]
    titles = " ".join(f["title"] for f in db.list_findings(run["id"]))
    assert "account wall" in titles.lower() and "fee" in titles.lower()
    agents = {t["agent"].split(":")[0] for t in db.list_traces(run["id"])}
    assert agents == {"orchestrator", "persona", "auditor", "analyst", "reporter"}


@pytest.mark.e2e
def test_larder_v2_fixes_everything(live_server):
    run = run_demo("larder", "v2")
    assert run["summary"]["completed"] == 6 and run["summary"]["health"] == 100


def test_run_validation():
    with pytest.raises(runner.RunError):
        runner.create_run(target_kind="demo", app="larder", version="v1", url=None, goal=None, success_text=None,
                          journeys=[], personas=[], mode="heuristic")
    with pytest.raises(runner.RunError):
        runner.create_run(target_kind="url", app=None, version=None, url="http://169.254.169.254/", goal="x", success_text="",
                          journeys=[], personas=["maya"], mode="heuristic")


def test_healthz_and_pages(live_server):
    import httpx

    h = httpx.get(live_server + "/healthz").json()
    assert h["status"] == "ok" and h["db"]
    r = httpx.get(live_server + "/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/welcome"
    assert httpx.get(live_server + "/welcome").status_code == 200
    assert httpx.get(live_server + "/architecture").status_code == 200
    assert r.headers.get("x-content-type-options") == "nosniff"
