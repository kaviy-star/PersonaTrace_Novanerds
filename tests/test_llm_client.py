import time

from app import db
from app.agents import llm_client as L
from app.engine import runner


class FakeExc(Exception):
    pass


def named(name, msg=""):
    return type(name, (FakeExc,), {})(msg)


def test_fatal_errors_are_recognised():
    assert "no credits" in L.fatal_reason(named("RateLimitError", "insufficient_quota: You have no credits remaining"))
    assert "rejected the API key" in L.fatal_reason(named("AuthenticationError"))
    assert L.fatal_reason(named("NotFoundError", "model not found"))
    # a plain rate limit is transient, not fatal
    assert L.fatal_reason(named("RateLimitError", "Error code: 429")) is None


def test_limiter_cooldown_blocks_all_callers():
    lim = L.RateLimiter(100)
    lim.blocked_until = time.time() + 0.3
    waited = lim.acquire()
    assert waited >= 0.25


def test_limiter_respects_rpm():
    lim = L.RateLimiter(2)
    lim.acquire()
    lim.acquire()
    lim.calls[0] -= 59.8  # oldest call leaves the window in ~0.2s
    assert lim.acquire() >= 0.1


def test_provider_follows_saved_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    db.set_setting("llm_provider", None)
    db.set_secret("openai_api_key", None)
    db.set_secret("gemini_api_key", "test-gemini-key")
    try:
        assert runner.llm_provider() == "gemini"
        assert runner.llm_key() == "test-gemini-key"
        assert runner.llm_model().startswith("gemini")
        assert db.get_setting("gemini_api_key").startswith("enc:")
    finally:
        db.set_secret("gemini_api_key", None)
