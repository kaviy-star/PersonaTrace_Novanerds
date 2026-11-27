from app.engine import findings as F


def test_priority_rises_with_abandonment():
    base, _ = F.priority("high", 2, 6, 0)
    worse, label = F.priority("high", 2, 6, 2)
    assert worse > base and label in ("P0", "P1")


def test_norm_path_matches_pages_across_versions():
    # v1 and v2 of the same page must be comparable; numeric ids collapse
    assert F.norm_path("/demo/larder/v1/basket") == F.norm_path("/demo/larder/v2/basket") == "/basket"
    assert F.norm_path("/orders/1234/edit") == "/orders/:id/edit"


def test_health_score_bounds():
    sessions = [{"status": "completed"}] * 3
    assert F.health_score([], sessions) == 100
    bad = [{"severity": "critical", "status": "open"}] * 10
    assert F.health_score(bad, [{"status": "abandoned"}] * 3) == 0
    # rejected findings don't count against the score
    assert F.health_score([{"severity": "critical", "status": "rejected"}], sessions) == 100


def test_build_dedupes_same_root_cause():
    run = {"id": "r1", "personas": ["a", "b"]}
    personas = {"a": {"name": "Ann A"}, "b": {"name": "Bob B"}}
    ev = {"type": "vague_error", "label": "Error 422", "path": "/checkout", "journey": "j", "data": {"text": "Error 422"}}
    out = F.build(run, [], [{**ev, "persona": "a", "session_id": "s1"}, {**ev, "persona": "b", "session_id": "s2"}], [], personas)
    assert len(out) == 1 and out[0]["personas"] == ["a", "b"]


def test_persona_reports_merge_into_detector_findings():
    run = {"id": "r2", "personas": ["a", "b"]}
    personas = {"a": {"name": "Ann A"}, "b": {"name": "Bob B"}}
    report = {"type": "llm_observation", "label": "Low contrast button", "path": "/product", "persona": "a", "session_id": "s1",
              "data": {"kind": "contrast", "target": "Add to basket", "detail": "I can barely see the button", "severity_override": "critical",
                       "why": "w", "fix_text": "f"}}
    detected = {"type": "low_contrast_blocked", "label": "Add to basket", "path": "/product", "persona": "b", "session_id": "s2",
                "data": {"contrast": 1.6}}
    other = {**report, "label": "Unfamiliar terminology", "data": {**report["data"], "kind": "jargon", "target": ""}}
    jargon = {"type": "jargon", "label": "Proceed to fulfilment", "path": "/product", "persona": "b", "session_id": "s2", "data": {"terms": "fulfilment"}}
    out = F.build(run, [], [report, detected, other, jargon], [], personas)
    assert len(out) == 2
    contrast = next(f for f in out if f["type"] == "low_contrast_blocked")
    assert contrast["personas"] == ["a", "b"] and "Add to basket" in contrast["title"]
    assert any(q["text"] == "I can barely see the button" for q in contrast["quotes"])
