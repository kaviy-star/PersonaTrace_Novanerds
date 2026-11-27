"""Persona agent loop as a LangGraph state machine.

    START -> observe --(goal reached / gave up / timed out)--> END
                |
                v
              think --(persona says done or gives up)--> END
                |
                v
               act ----(abandoned)--> END
                |
                +----> observe  (next turn)

`observe` perceives the page through the persona's limits (contrast, zoom, keyboard-only),
`think` asks the brain (a LangChain chat model in character, or the offline rule engine) what to do,
and `act` drives the real browser. The graph runs inline on the browser worker's thread, which
Playwright requires, so the Session object travels in the run config rather than in graph state.
"""
from __future__ import annotations

from typing import TypedDict

from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, StateGraph

from ..config import MAX_STEPS


class PersonaState(TypedDict, total=False):
    turn: int        # completed observe -> think -> act cycles
    next: str        # node to run next, or "end"


def _session(config):
    return config["configurable"]["session"]


def observe(state: PersonaState, config) -> PersonaState:
    return {"next": "end" if _session(config).step_observe() else "think"}


def think(state: PersonaState, config) -> PersonaState:
    return {"next": "end" if _session(config).step_think() else "act"}


def act(state: PersonaState, config) -> PersonaState:
    ended = _session(config).step_act()
    return {"next": "end" if ended else "observe", "turn": state.get("turn", 0) + 1}


def _route(state: PersonaState) -> str:
    return END if state.get("next") == "end" else state["next"]


def build():
    g = StateGraph(PersonaState)
    g.add_node("observe", observe)
    g.add_node("think", think)
    g.add_node("act", act)
    g.add_edge(START, "observe")
    g.add_conditional_edges("observe", _route, ["think", END])
    g.add_conditional_edges("think", _route, ["act", END])
    g.add_conditional_edges("act", _route, ["observe", END])
    return g.compile(name="persona_agent")


GRAPH = build()
# Each turn is three supersteps; blocked actions can repeat a turn without advancing the step count.
RECURSION_LIMIT = MAX_STEPS * 3 * 3 + 10


def run(sess) -> dict:
    """Run one persona session to completion and return its summary."""
    sess.begin()
    try:
        GRAPH.invoke({"turn": 0, "next": "observe"},
                     config={"configurable": {"session": sess}, "recursion_limit": RECURSION_LIMIT,
                             "run_name": f"persona:{sess.persona['id']}"})
    except GraphRecursionError:
        sess.abandon(sess.observe(), f"Gave up after {MAX_STEPS} steps")
    if sess.outcome is None:  # defensive: the graph always ends through a step that sets an outcome
        sess.abandon(sess.observe(), "Couldn't find a way forward")
    return sess.summary()
