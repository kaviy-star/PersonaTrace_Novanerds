from app.engine import perception as P


def test_low_vision_cannot_see_faint_button(persona):
    assert P.see(persona(vision="low"), {"contrast": 1.6})[0] == "blind"
    assert P.see(persona(vision="typical"), {"contrast": 1.6})[0] == "strain"
    assert P.see(persona(vision="low"), {"contrast": 7.0})[0] == "ok"


def test_large_text_uses_3_to_1_threshold(persona):
    p = persona(vision="low")
    assert P.see(p, {"contrast": 3.4, "large_text": True})[0] == "ok"
    assert P.see(p, {"contrast": 3.4, "large_text": False})[0] == "strain"


def test_jargon_and_unknown_acronyms():
    terms = P.jargon_terms("Proceed to fulfilment (ETA via API)")
    assert "fulfilment" in terms and "ETA" in terms and "API" in terms
    assert P.jargon_terms("Pay with VAT included, OK") == []


def test_understanding_depends_on_language_and_tech(persona):
    assert P.understand(persona(language="intermediate"), "Consummate order")[1] > P.understand(persona(tech="low"), "Consummate order")[1]
    assert P.understand(persona(tech="high"), "Consummate order") == ([], 0.0)


def test_small_targets_missed_only_with_reduced_dexterity(persona):
    small = {"bbox": {"w": 16, "h": 16}}
    assert P.miss_target(persona(dexterity="reduced"), small)
    assert not P.miss_target(persona(), small)
    # the clickable label counts toward the target size
    assert not P.miss_target(persona(dexterity="reduced"), {**small, "label_bbox": {"w": 180, "h": 40}})
