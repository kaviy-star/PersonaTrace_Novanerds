"""Run a suite from the CLI and print a compact report.  python scripts/try_run.py larder v1 [--trace] [-v]"""
import json
import sys
import time

sys.path.insert(0, ".")
from app import db  # noqa: E402
from app.engine import runner  # noqa: E402
from app.journeys import DEMO_APPS  # noqa: E402

args = [a for a in sys.argv[1:] if not a.startswith("-")]
app, v = args[0], args[1]
personas = args[2].split(",") if len(args) > 2 else ["maya", "harold", "priya", "tomas", "jordan", "sam"]
run = runner.create_run(target_kind="demo", app=app, version=v, url=None, goal=None, success_text=None,
                        journeys=DEMO_APPS[app]["journeys"], personas=personas, mode="heuristic")
t0 = time.time()
while db.get_run(run["id"])["status"] not in ("completed", "error"):
    time.sleep(1)
r = db.get_run(run["id"])
print("RUN", r["id"], r["status"], f"{time.time()-t0:.0f}s", r.get("error", ""))
for s in db.list_sessions(r["id"]):
    print(f"  {s['persona_id']:7} {s['status']:10} steps={s.get('steps')} t={s.get('est_seconds')}s patience={s.get('patience_left')} reason={s.get('reason')} stages={s.get('stages_reached')}")
    if "-v" in sys.argv:
        for st in db.list_steps(s["id"]):
            print(f"      {st['idx']:2} {st['path'][-28:]:28} {st['action'].get('op'):8} {str(st['action'].get('label'))[:34]:34} {st['outcome']:9} {[e['type'] for e in st['events']]}")
if "--trace" in sys.argv:  # what each agent (graph node) did, in order
    t0 = None
    for t in db.list_traces(r["id"]):
        t0 = t0 or t["ts"]
        print(f"  {t['ts'] - t0:5.1f}s {t['agent']:15} {t['action']:14} {t['detail'][:90]}")
print("SUMMARY", json.dumps(r["summary"], indent=1)[:900])
for f in db.list_findings(r["id"]):
    print(f"  {f['priority']} {f['priority_score']:5} {f['severity']:8} {f['category']:13} {f['title'][:70]:70} personas={f['personas']} ab={f['abandoned']}")
