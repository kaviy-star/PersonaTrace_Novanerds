"""Tiny SQLite persistence layer. Rows hold JSON blobs so the schema stays flexible."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from typing import Any

from .config import DB_PATH

_local = threading.local()
_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    created_at REAL,
    status TEXT,
    data TEXT
);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    run_id TEXT,
    status TEXT,
    data TEXT
);
CREATE INDEX IF NOT EXISTS idx_sessions_run ON sessions(run_id);
CREATE TABLE IF NOT EXISTS steps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT,
    idx INTEGER,
    data TEXT
);
CREATE INDEX IF NOT EXISTS idx_steps_session ON steps(session_id);
CREATE TABLE IF NOT EXISTS findings (
    id TEXT PRIMARY KEY,
    run_id TEXT,
    priority REAL,
    data TEXT
);
CREATE INDEX IF NOT EXISTS idx_findings_run ON findings(run_id);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
);
CREATE TABLE IF NOT EXISTS personas (
    id TEXT PRIMARY KEY,
    data TEXT
);
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    run_id TEXT,
    kind TEXT,
    status TEXT,
    attempts INTEGER DEFAULT 0,
    error TEXT,
    created_at REAL,
    updated_at REAL
);
CREATE INDEX IF NOT EXISTS idx_jobs_run ON jobs(run_id);
CREATE TABLE IF NOT EXISTS traces (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT,
    ts REAL,
    agent TEXT,
    action TEXT,
    detail TEXT,
    data TEXT
);
CREATE INDEX IF NOT EXISTS idx_traces_run ON traces(run_id);
"""


def conn() -> sqlite3.Connection:
    c = getattr(_local, "conn", None)
    if c is None:
        c = sqlite3.connect(DB_PATH, timeout=30, check_same_thread=False)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA synchronous=NORMAL")
        c.execute("PRAGMA busy_timeout=30000")
        c.executescript(SCHEMA)
        _local.conn = c
    return c


def new_id(prefix: str = "") -> str:
    return prefix + uuid.uuid4().hex[:10]


def _write(sql: str, args: tuple) -> None:
    with _lock:
        c = conn()
        c.execute(sql, args)
        c.commit()


# ---------- runs ----------
def save_run(run: dict) -> None:
    _write(
        "INSERT INTO runs (id, created_at, status, data) VALUES (?,?,?,?) "
        "ON CONFLICT(id) DO UPDATE SET status=excluded.status, data=excluded.data",
        (run["id"], run.get("created_at", time.time()), run.get("status", "queued"), json.dumps(run)),
    )


def get_run(run_id: str) -> dict | None:
    r = conn().execute("SELECT data FROM runs WHERE id=?", (run_id,)).fetchone()
    return json.loads(r["data"]) if r else None


def list_runs(limit: int = 100) -> list[dict]:
    rows = conn().execute("SELECT data FROM runs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [json.loads(r["data"]) for r in rows]


def update_run(run_id: str, **fields: Any) -> dict | None:
    with _lock:
        c = conn()
        r = c.execute("SELECT data FROM runs WHERE id=?", (run_id,)).fetchone()
        if not r:
            return None
        run = json.loads(r["data"])
        run.update(fields)
        c.execute("UPDATE runs SET status=?, data=? WHERE id=?", (run.get("status"), json.dumps(run), run_id))
        c.commit()
        return run


def delete_run(run_id: str) -> None:
    with _lock:
        c = conn()
        sids = [r["id"] for r in c.execute("SELECT id FROM sessions WHERE run_id=?", (run_id,))]
        for sid in sids:
            c.execute("DELETE FROM steps WHERE session_id=?", (sid,))
        c.execute("DELETE FROM sessions WHERE run_id=?", (run_id,))
        c.execute("DELETE FROM findings WHERE run_id=?", (run_id,))
        c.execute("DELETE FROM jobs WHERE run_id=?", (run_id,))
        c.execute("DELETE FROM traces WHERE run_id=?", (run_id,))
        c.execute("DELETE FROM runs WHERE id=?", (run_id,))
        c.commit()


# ---------- sessions ----------
def save_session(s: dict) -> None:
    _write(
        "INSERT INTO sessions (id, run_id, status, data) VALUES (?,?,?,?) "
        "ON CONFLICT(id) DO UPDATE SET status=excluded.status, data=excluded.data",
        (s["id"], s["run_id"], s.get("status", "queued"), json.dumps(s)),
    )


def get_session(sid: str) -> dict | None:
    r = conn().execute("SELECT data FROM sessions WHERE id=?", (sid,)).fetchone()
    return json.loads(r["data"]) if r else None


def list_sessions(run_id: str) -> list[dict]:
    rows = conn().execute("SELECT data FROM sessions WHERE run_id=? ORDER BY rowid", (run_id,)).fetchall()
    out = [json.loads(r["data"]) for r in rows]
    return sorted(out, key=lambda s: s.get("ord", 0))


# ---------- steps ----------
def add_step(session_id: str, idx: int, data: dict) -> None:
    _write("INSERT INTO steps (session_id, idx, data) VALUES (?,?,?)", (session_id, idx, json.dumps(data)))


def clear_steps(session_id: str) -> None:
    _write("DELETE FROM steps WHERE session_id=?", (session_id,))


def list_steps(session_id: str) -> list[dict]:
    rows = conn().execute("SELECT data FROM steps WHERE session_id=? ORDER BY idx, id", (session_id,)).fetchall()
    return [json.loads(r["data"]) for r in rows]


# ---------- findings ----------
def replace_findings(run_id: str, findings: list[dict]) -> None:
    with _lock:
        c = conn()
        c.execute("DELETE FROM findings WHERE run_id=?", (run_id,))
        for f in findings:
            c.execute(
                "INSERT INTO findings (id, run_id, priority, data) VALUES (?,?,?,?)",
                (f["id"], run_id, f.get("priority_score", 0), json.dumps(f)),
            )
        c.commit()


def list_findings(run_id: str) -> list[dict]:
    rows = conn().execute(
        "SELECT data FROM findings WHERE run_id=? ORDER BY priority DESC", (run_id,)
    ).fetchall()
    return [json.loads(r["data"]) for r in rows]


def get_finding(fid: str) -> dict | None:
    r = conn().execute("SELECT data FROM findings WHERE id=?", (fid,)).fetchone()
    return json.loads(r["data"]) if r else None


def update_finding(fid: str, **fields: Any) -> dict | None:
    with _lock:
        c = conn()
        r = c.execute("SELECT data FROM findings WHERE id=?", (fid,)).fetchone()
        if not r:
            return None
        f = json.loads(r["data"])
        f.update(fields)
        c.execute("UPDATE findings SET data=?, priority=? WHERE id=?", (json.dumps(f), f.get("priority_score", 0), fid))
        c.commit()
        return f


# ---------- settings ----------
def get_setting(key: str, default: str | None = None) -> str | None:
    r = conn().execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return r["value"] if r else default


def set_setting(key: str, value: str | None) -> None:
    if value is None:
        _write("DELETE FROM settings WHERE key=?", (key,))
    else:
        _write("INSERT OR REPLACE INTO settings (key, value) VALUES (?,?)", (key, value))


# ---------- custom personas ----------
def list_custom_personas() -> list[dict]:
    return [json.loads(r["data"]) for r in conn().execute("SELECT data FROM personas ORDER BY rowid")]


def save_custom_persona(p: dict) -> None:
    _write("INSERT OR REPLACE INTO personas (id, data) VALUES (?,?)", (p["id"], json.dumps(p)))


def delete_custom_persona(pid: str) -> None:
    _write("DELETE FROM personas WHERE id=?", (pid,))


# ---------- secrets (encrypted at rest) ----------
SECRET_KEYS = {"openai_api_key", "gemini_api_key", "jira_token"}


def get_secret(key: str) -> str | None:
    from .security import decrypt

    return decrypt(get_setting(key))


def set_secret(key: str, value: str | None) -> None:
    from .security import encrypt

    set_setting(key, encrypt(value) if value else None)


# ---------- jobs ----------
def save_job(job_id: str, run_id: str, kind: str, status: str, attempts: int = 0, error: str | None = None) -> None:
    now = time.time()
    _write(
        "INSERT INTO jobs (id, run_id, kind, status, attempts, error, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?) "
        "ON CONFLICT(id) DO UPDATE SET status=excluded.status, attempts=excluded.attempts, error=excluded.error, updated_at=excluded.updated_at",
        (job_id, run_id, kind, status, attempts, error, now, now),
    )


def list_jobs(run_id: str) -> list[dict]:
    return [dict(r) for r in conn().execute("SELECT * FROM jobs WHERE run_id=? ORDER BY created_at", (run_id,))]


def job_counts() -> dict[str, int]:
    return {r["status"]: r["n"] for r in conn().execute("SELECT status, COUNT(*) n FROM jobs GROUP BY status")}


# ---------- agent traces ----------
def add_trace(run_id: str, agent: str, action: str, detail: str = "", data: dict | None = None) -> dict:
    t = {"run_id": run_id, "ts": time.time(), "agent": agent, "action": action, "detail": detail, "data": data or {}}
    _write("INSERT INTO traces (run_id, ts, agent, action, detail, data) VALUES (?,?,?,?,?,?)",
           (run_id, t["ts"], agent, action, detail, json.dumps(data or {})))
    return t


def list_traces(run_id: str) -> list[dict]:
    rows = conn().execute("SELECT * FROM traces WHERE run_id=? ORDER BY id", (run_id,)).fetchall()
    return [{**dict(r), "data": json.loads(r["data"] or "{}")} for r in rows]


# ---------- recovery ----------
def recover_interrupted() -> int:
    """Runs left 'running' by a crash or restart can't resume their browsers; mark them clearly."""
    n = 0
    for r in conn().execute("SELECT id FROM runs WHERE status IN ('queued','running','analyzing')").fetchall():
        update_run(r["id"], status="error", error="Interrupted by a server restart. Run it again.")
        n += 1
    with _lock:
        c = conn()
        c.execute("UPDATE jobs SET status='failed', error='interrupted' WHERE status IN ('queued','running')")
        c.commit()
    return n
