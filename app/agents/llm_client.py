"""One LangChain chat model per run: rate-limited, retried with backoff, and metered for token usage.

Calls go through `langchain_openai.ChatOpenAI`, which speaks the OpenAI Chat Completions protocol
to OpenAI itself or to Gemini's OpenAI-compatible endpoint. On top of LangChain we add what a
multi-agent run needs: a limiter shared by every agent on the same provider, a shared cooldown
when the provider says 429, and a fail-fast switch for errors retrying can't fix.
"""
from __future__ import annotations

import random
import threading
import time
from collections import deque

from langchain_core.exceptions import OutputParserException
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.output_parsers import JsonOutputParser

from ..config import LLM_MAX_ATTEMPTS, LLM_RPM, LLM_TIMEOUT
from ..logging_setup import get

log = get("llm")


class RateLimiter:
    """Sliding-window limiter shared by every agent using the same provider, with a shared cooldown.

    When the provider answers 429, `cooldown()` pauses every caller at once, so parallel persona
    agents back off together instead of each hammering the API with its own retries.
    """

    def __init__(self, rpm: int):
        self.rpm = max(1, rpm)
        self.calls: deque[float] = deque()
        self.lock = threading.Lock()
        self.blocked_until = 0.0
        self.strikes = 0

    def acquire(self) -> float:
        """Blocks until a call is allowed; returns seconds waited."""
        start = time.time()
        while True:
            with self.lock:
                now = time.time()
                while self.calls and now - self.calls[0] > 60:
                    self.calls.popleft()
                if now >= self.blocked_until and len(self.calls) < self.rpm:
                    self.calls.append(now)
                    return now - start
                wait = max(self.blocked_until - now, (60 - (now - self.calls[0]) + 0.05) if len(self.calls) >= self.rpm else 0)
            time.sleep(min(max(wait, 0.05), 2.0))

    def cooldown(self) -> float:
        with self.lock:
            self.strikes += 1
            pause = min(60.0, 8.0 * 2 ** (self.strikes - 1)) + random.random() * 2
            self.blocked_until = max(self.blocked_until, time.time() + pause)
            return pause

    def ok(self) -> None:
        with self.lock:
            self.strikes = 0


_limiters: dict[str, RateLimiter] = {}
_limiters_lock = threading.Lock()


def limiter_for(provider: str) -> RateLimiter:
    from ..config import PROVIDERS

    with _limiters_lock:
        if provider not in _limiters:
            _limiters[provider] = RateLimiter(PROVIDERS.get(provider, {}).get("rpm", LLM_RPM))
        return _limiters[provider]


class LLMError(RuntimeError):
    pass


def fatal_reason(exc: Exception) -> str | None:
    """Errors that retries can't fix, in words a user can act on."""
    name, msg = type(exc).__name__, str(exc).lower()
    if "insufficient_quota" in msg or "no credits" in msg or "exceeded your current quota" in msg:
        return "The OpenAI account has no credits left. Add credits at platform.openai.com/settings/organization/billing."
    if name in ("AuthenticationError", "PermissionDeniedError"):
        return "The model provider rejected the API key. Check it in Settings."
    if name == "NotFoundError":
        return "This key can't use the selected model. Choose another model in Settings."
    return None


def to_messages(messages: list[dict]) -> list:
    """OpenAI-style dicts (text or text+image parts) to LangChain message objects."""
    kinds = {"system": SystemMessage, "user": HumanMessage, "assistant": AIMessage}
    return [kinds[m["role"]](content=m["content"]) for m in messages]


class LLMClient:
    def __init__(self, api_key: str, model: str, base_url: str | None = None, provider: str = "openai"):
        self.api_key, self.base_url = api_key, base_url
        self._models: dict[float, object] = {}
        self.parser = JsonOutputParser()
        self.model = model
        self.provider = provider
        self.limiter = limiter_for(provider)
        self.usage = {"calls": 0, "failures": 0, "prompt_tokens": 0, "completion_tokens": 0, "by_agent": {}}
        self._lock = threading.Lock()
        self.disabled: str | None = None  # set on errors retrying can't fix (no credits, bad key)

    def chat_model(self, timeout: float | None = None):
        """A ChatOpenAI per timeout value (latency-sensitive personas use a shorter one)."""
        from langchain_openai import ChatOpenAI

        t = float(timeout or LLM_TIMEOUT)
        with self._lock:
            if t not in self._models:
                self._models[t] = ChatOpenAI(model=self.model, api_key=self.api_key, base_url=self.base_url,
                                             timeout=t, max_retries=0, temperature=0.4)
            return self._models[t]

    def _record(self, agent: str, resp, ok: bool) -> None:
        u = getattr(resp, "usage_metadata", None) or {} if resp is not None else {}
        pt = u.get("input_tokens", 0) or 0
        ct = u.get("output_tokens", 0) or 0
        with self._lock:
            self.usage["calls"] += 1
            if not ok:
                self.usage["failures"] += 1
            self.usage["prompt_tokens"] += pt
            self.usage["completion_tokens"] += ct
            a = self.usage["by_agent"].setdefault(agent, {"calls": 0, "tokens": 0})
            a["calls"] += 1
            a["tokens"] += pt + ct

    def chat(self, messages: list[dict], *, agent: str, json_mode: bool = True, attempts: int | None = None,
             timeout: float | None = None) -> str:
        """attempts/timeout let latency-sensitive callers (a persona mid-journey) fail fast and fall back."""
        retryable = ("RateLimitError", "APITimeoutError", "APIConnectionError", "InternalServerError", "ServiceUnavailableError")
        if self.disabled:
            raise LLMError(self.disabled)
        last: Exception | None = None
        attempts = attempts or LLM_MAX_ATTEMPTS
        model = self.chat_model(timeout)
        if json_mode:
            model = model.bind(response_format={"type": "json_object"})
        lc_messages = to_messages(messages)
        failures, rate_limited = 0, 0
        while True:
            self.limiter.acquire()
            try:
                resp = model.invoke(lc_messages, config={"run_name": agent, "tags": [agent.split(":")[0]]})
                self._record(agent, resp, True)
                self.limiter.ok()
                return resp.content if isinstance(resp.content, str) else "".join(
                    p.get("text", "") if isinstance(p, dict) else str(p) for p in resp.content)
            except Exception as exc:  # noqa: BLE001
                self._record(agent, None, False)
                last = exc
                fatal = fatal_reason(exc)
                if fatal:
                    # Every later call would fail the same way: stop calling, let agents fall back.
                    self.disabled = fatal
                    log.error("agent=%s model disabled for this run: %s", agent, fatal)
                    raise LLMError(fatal) from exc
                name = type(exc).__name__
                if name == "RateLimitError":
                    # Being told to slow down isn't a failure of this call: pause everyone and try again.
                    rate_limited += 1
                    if rate_limited > 6:
                        break
                    pause = self.limiter.cooldown()
                    log.warning("agent=%s rate limited by %s, all agents pausing %.0fs", agent, self.provider, pause)
                    continue
                failures += 1
                if name not in retryable or failures >= attempts:
                    break
                delay = min(20.0, 1.2 * 2 ** (failures - 1)) + random.random()
                log.warning("agent=%s llm retry %d in %.1fs: %s", agent, failures, delay, name)
                time.sleep(delay)
        raise LLMError(f"{type(last).__name__}: {str(last)[:200]}")

    def chat_json(self, messages: list[dict], *, agent: str, **kw) -> dict:
        """LangChain's JsonOutputParser tolerates code fences and stray prose around the object."""
        raw = self.chat(messages, agent=agent, json_mode=True, **kw)
        try:
            out = self.parser.parse(raw)
        except OutputParserException:
            raise LLMError("Model returned invalid JSON") from None
        if not isinstance(out, dict):
            raise LLMError("Model returned JSON that isn't an object")
        return out
