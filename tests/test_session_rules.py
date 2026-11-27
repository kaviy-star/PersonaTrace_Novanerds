from app.engine.session import semantic


def el(**kw):
    base = {"tag": "input", "type": "text", "name": "", "label": "", "placeholder": "", "autocomplete": "", "id_attr": "", "name_attr": ""}
    return {**base, **kw}


def test_date_of_birth_beats_card_expiry():
    assert semantic(el(placeholder="DD/MM/YYYY", name="Date of birth")) == "dob"


def test_common_fields():
    assert semantic(el(type="email", name="Email")) == "email"
    assert semantic(el(name="Postcode")) == "postcode"
