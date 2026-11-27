"""Structured, single-line logging for the server and agents."""
from __future__ import annotations

import logging
import sys

from .config import LOG_LEVEL

_configured = False


def setup() -> None:
    global _configured
    if _configured:
        return
    h = logging.StreamHandler(sys.stdout)
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)-5s %(name)s %(message)s", "%Y-%m-%dT%H:%M:%S"))
    root = logging.getLogger("personatrace")
    root.setLevel(LOG_LEVEL)
    root.addHandler(h)
    root.propagate = False
    _configured = True


def get(name: str) -> logging.Logger:
    setup()
    return logging.getLogger(f"personatrace.{name}")
