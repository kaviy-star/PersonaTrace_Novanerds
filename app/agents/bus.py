"""Messaging and execution infrastructure shared by all agents.

- EventBus: in-process pub/sub for live UI updates (SSE) and agent traces.
- WorkerPool: long-lived worker threads, each owning one Chromium instance, pulling jobs from a queue
  with retry and backoff. Browsers are reused across jobs and runs, so a new run doesn't pay launch cost.

Both are deliberately small interfaces: swapping the queue for Redis/RQ or the bus for Redis pub/sub
lets persona and auditor workers run as separate containers without touching agent code.
"""
from __future__ import annotations

import queue
import random
import threading
import time
import traceback
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from .. import db
from ..logging_setup import get

log = get("bus")


# ---------------------------------------------------------------- event bus
class EventBus:
    def __init__(self, keep: int = 4000):
        self._events: dict[str, list[dict]] = defaultdict(list)
        self._lock = threading.Lock()
        self._keep = keep

    def publish(self, run_id: str, ev: dict) -> dict:
        with self._lock:
            lst = self._events[run_id]
            ev = {**ev, "seq": (lst[-1]["seq"] + 1) if lst else 1, "t": time.time()}
            lst.append(ev)
            if len(lst) > self._keep:
                del lst[: len(lst) - self._keep]
        return ev

    def since(self, run_id: str, seq: int) -> list[dict]:
        with self._lock:
            return [e for e in self._events.get(run_id, []) if e["seq"] > seq]

    def drop(self, run_id: str) -> None:
        with self._lock:
            self._events.pop(run_id, None)


BUS = EventBus()


def trace(run_id: str, agent: str, action: str, detail: str = "", **data: Any) -> None:
    """Record what an agent did (persisted) and stream it to the live view."""
    t = db.add_trace(run_id, agent, action, detail, data)
    BUS.publish(run_id, {"kind": "agent", "agent": agent, "action": action, "detail": detail, "data": data, "ts": t["ts"]})
    log.info("run=%s agent=%s action=%s %s", run_id, agent, action, detail)


# ---------------------------------------------------------------- worker pool
@dataclass
class Job:
    kind: str
    run_id: str
    payload: dict
    id: str = field(default_factory=lambda: db.new_id("j"))
    attempts: int = 0
    max_attempts: int = 2
    on_done: Callable[[Job, Any], None] | None = None
    on_failed: Callable[[Job, BaseException], None] | None = None


class WorkerPool:
    """N threads, each with its own Playwright + Chromium, executing jobs with `handler(job, browser)`."""

    def __init__(self, name: str, size: int, handler: Callable[[Job, Any], Any]):
        self.name, self.size, self.handler = name, max(1, size), handler
        self.q: queue.Queue[Job | None] = queue.Queue()
        self.threads: list[threading.Thread] = []
        self.busy = 0
        self._lock = threading.Lock()
        self._started = False

    def start(self) -> None:
        with self._lock:
            if self._started:
                return
            self._started = True
            for i in range(self.size):
                t = threading.Thread(target=self._loop, name=f"{self.name}-worker-{i}", daemon=True)
                t.start()
                self.threads.append(t)
        log.info("pool=%s started workers=%d", self.name, self.size)

    def submit(self, job: Job) -> Job:
        self.start()
        db.save_job(job.id, job.run_id, job.kind, "queued", job.attempts)
        self.q.put(job)
        return job

    def call(self, kind: str, run_id: str, payload: dict, *, max_attempts: int = 1, timeout: float = 600) -> Any:
        """Submit a job and block until it finishes; used by graph nodes, which run on LangGraph's threads.

        The work itself still runs on a pool worker that owns a browser (Playwright objects are thread-bound).
        Raises the job's last exception after its retries, or TimeoutError.
        """
        done = threading.Event()
        box: dict[str, Any] = {}

        def ok(_job: Job, result: Any) -> None:
            box["result"] = result
            done.set()

        def failed(_job: Job, exc: BaseException) -> None:
            box["error"] = exc
            done.set()

        self.submit(Job(kind, run_id, payload, max_attempts=max_attempts, on_done=ok, on_failed=failed))
        if not done.wait(timeout):
            raise TimeoutError(f"{kind} job didn't finish in {timeout:.0f}s")
        if "error" in box:
            raise box["error"]
        return box.get("result")

    def stats(self) -> dict:
        return {"workers": self.size, "alive": sum(t.is_alive() for t in self.threads), "busy": self.busy, "queued": self.q.qsize()}

    def _loop(self) -> None:
        from playwright.sync_api import sync_playwright

        pw = sync_playwright().start()
        browser = None
        while True:
            job = self.q.get()
            if job is None:
                break
            if browser is None or not browser.is_connected():
                try:
                    browser = pw.chromium.launch(headless=True, args=["--disable-dev-shm-usage"])
                except Exception as exc:  # noqa: BLE001
                    log.error("pool=%s browser launch failed: %s", self.name, exc)
                    self._fail(job, exc)
                    continue
            with self._lock:
                self.busy += 1
            job.attempts += 1
            db.save_job(job.id, job.run_id, job.kind, "running", job.attempts)
            try:
                result = self.handler(job, browser)
                db.save_job(job.id, job.run_id, job.kind, "done", job.attempts)
                if job.on_done:
                    job.on_done(job, result)
            except Exception as exc:  # noqa: BLE001
                log.warning("pool=%s job=%s attempt=%d failed: %s", self.name, job.id, job.attempts, exc)
                traceback.print_exc()
                if job.attempts < job.max_attempts:
                    db.save_job(job.id, job.run_id, job.kind, "retrying", job.attempts, str(exc)[:300])
                    time.sleep(min(8, 1.5 * 2 ** (job.attempts - 1)) + random.random())
                    try:
                        if browser is not None:
                            browser.close()
                    except Exception:
                        pass
                    browser = None  # fresh browser for the retry
                    self.q.put(job)
                else:
                    self._fail(job, exc)
            finally:
                with self._lock:
                    self.busy -= 1

    def _fail(self, job: Job, exc: BaseException) -> None:
        db.save_job(job.id, job.run_id, job.kind, "failed", job.attempts, str(exc)[:300])
        if job.on_failed:
            try:
                job.on_failed(job, exc)
            except Exception:
                traceback.print_exc()
