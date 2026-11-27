"""Bundled demo apps and the journeys personas attempt on them."""
from __future__ import annotations

import re
from copy import deepcopy

DEMO_APPS: dict[str, dict] = {
    "larder": {
        "id": "larder",
        "name": "Larder & Co.",
        "kind": "Online homeware store",
        "description": "A small e-commerce shop. Browse, add to basket and check out as a guest.",
        "journeys": ["checkout"],
        "accent": "#3D5A40",
        "planted": [
            "Add to basket button in pale grey on white (1.6:1 contrast)",
            "Basket button is a clickable <div> with jargon: “Proceed to fulfilment”",
            "Account wall before checkout; the guest link is tiny and faint",
            "11-field shipping form, placeholder-only labels",
            "Phone format rejected with “Error 422: invalid input”",
            "Service fee appears only on the final step",
            "Order button reads “Consummate order” and responds after 3.5s with no feedback",
        ],
    },
    "fernbank": {
        "id": "fernbank",
        "name": "Fernbank",
        "kind": "Digital bank sign-up",
        "description": "A neobank onboarding flow. Open a current account in one form.",
        "journeys": ["signup"],
        "accent": "#1F4E79",
        "planted": [
            "Page has no language attribute; hero image has no alt text",
            "Field labels in light grey (2.5:1 contrast)",
            "Password rules hidden until you fail them",
            "Date of birth with a placeholder-only label and a strict format",
            "Vague error at the top of the form, not tied to any field",
            "Focus outline removed site-wide",
            "Legalese on the terms checkbox, which is 12px",
        ],
    },
    "citycare": {
        "id": "citycare",
        "name": "CityCare",
        "kind": "Clinic appointment booking",
        "description": "A healthcare provider's three-step booking form.",
        "journeys": ["book"],
        "accent": "#9A3B3B",
        "planted": [
            "Booking entry point is a tiny abbreviated link: “Appt.”",
            "No step indicator across a three-page form",
            "Clinical jargon: “Select modality”, “Telehealth encounter”",
            "Time slots are mouse-only <div>s, 22px tall",
            "Validation error clears every field",
            "Confirmation shows “Ref: undefined”",
        ],
    },
}

VERSIONS = {
    "v1": {"label": "v1 (current)", "note": "Ships with planted UX issues"},
    "v2": {"label": "v2 (redesign)", "note": "Same flow with the issues fixed"},
}

# Shared test identity. {first}/{name} are filled per persona.
BASE_DATA = {
    "full_name": "{name}",
    "first_name": "{first}",
    "last_name": "{last}",
    "email": "{first_l}@example.com",
    "phone": "(555) 201-3344",
    "address": "14 Orchard Lane",
    "city": "Bristol",
    "postcode": "BS1 4DJ",
    "country": "United Kingdom",
    "card_number": "4242 4242 4242 4242",
    "expiry": "12/28",
    "cvc": "123",
    "password": "sunflower22",
    "dob": "1951-03-14",
}

JOURNEYS: dict[str, dict] = {
    "checkout": {
        "id": "checkout",
        "app": "larder",
        "name": "Buy a product as a guest",
        "goal": "buy the stoneware pour-over set and check out as a guest",
        "start": "/",
        "ideal_steps": 6,
        "keywords": [
            "pour-over", "pour over", "add to basket", "add to cart", "basket", "checkout",
            "check out", "fulfilment", "guest", "continue to payment", "continue", "pay",
            "place order", "consummate", "order",
        ],
        "avoid": ["create account", "sign in", "log in", "newsletter", "remove", "empty", "subscribe", "back to"],
        "choices": {},
        "success": {"text_any": ["order confirmed", "thank you for your order"], "url_contains": "/confirmation"},
        "stages": [
            {"id": "browse", "name": "Browse", "match": r"/$"},
            {"id": "product", "name": "Product", "match": r"/product/"},
            {"id": "basket", "name": "Basket", "match": r"/basket"},
            {"id": "account", "name": "Account wall", "match": r"/account"},
            {"id": "details", "name": "Delivery details", "match": r"/checkout"},
            {"id": "payment", "name": "Payment", "match": r"/payment"},
            {"id": "done", "name": "Confirmation", "match": r"/confirmation"},
        ],
    },
    "signup": {
        "id": "signup",
        "app": "fernbank",
        "name": "Open an account",
        "goal": "open a new personal current account",
        "start": "/",
        "ideal_steps": 3,
        "keywords": ["open an account", "open account", "get started", "sign up", "create account", "create my account", "submit", "continue"],
        "avoid": ["log in", "sign in", "business", "learn more", "cookie settings"],
        "choices": {"agree": True},
        "success": {"text_any": ["your account is ready", "welcome to fernbank"], "url_contains": "/welcome"},
        "stages": [
            {"id": "landing", "name": "Landing", "match": r"/$"},
            {"id": "form", "name": "Sign-up form", "match": r"/signup"},
            {"id": "done", "name": "Account ready", "match": r"/welcome"},
        ],
    },
    "book": {
        "id": "book",
        "app": "citycare",
        "name": "Book a GP appointment",
        "goal": "book an in-person GP appointment for next week",
        "start": "/",
        "ideal_steps": 5,
        "keywords": ["book an appointment", "book appointment", "appt", "book", "continue", "next", "confirm booking", "confirm"],
        "avoid": ["cancel", "log in", "sign in", "emergency", "back"],
        "choices": {"radio": ["gp", "in-person", "in person", "northside", "9:30", "09:30"]},
        "success": {"text_any": ["you're booked", "request received"], "url_contains": "/book/done"},
        "stages": [
            {"id": "home", "name": "Home", "match": r"/$"},
            {"id": "service", "name": "Service", "match": r"/book/service"},
            {"id": "time", "name": "Date & time", "match": r"/book/time"},
            {"id": "details", "name": "Your details", "match": r"/book/details"},
            {"id": "done", "name": "Confirmation", "match": r"/book/done"},
        ],
    },
}

GENERIC_KEYWORDS = [
    "continue", "next", "submit", "sign up", "get started", "checkout", "check out",
    "add to cart", "add to basket", "buy", "pay", "place order", "confirm", "register",
    "create account", "book", "send", "save", "start",
]
GENERIC_AVOID = ["log out", "sign out", "delete", "remove", "cancel", "unsubscribe", "privacy", "terms", "cookie"]


def custom_journey(url: str, goal: str, success_text: str = "") -> dict:
    words = [w for w in re.findall(r"[a-z][a-z\-]{2,}", goal.lower()) if w not in {"the", "and", "for", "with", "then", "into", "from", "new", "your", "a", "an"}]
    return {
        "id": "custom",
        "app": None,
        "name": goal[:1].upper() + goal[1:],
        "goal": goal,
        "start": url,
        "ideal_steps": 6,
        "keywords": words + GENERIC_KEYWORDS,
        "avoid": GENERIC_AVOID,
        "choices": {"agree": True},
        "success": {
            "text_any": [s.strip().lower() for s in success_text.split(",") if s.strip()]
            or ["thank you", "confirmed", "success", "welcome", "order placed", "you're booked", "account created", "we've received"],
            "url_contains": None,
        },
        "stages": [],
    }


def get_journey(jid: str) -> dict | None:
    j = JOURNEYS.get(jid)
    return deepcopy(j) if j else None


def persona_data(persona: dict) -> dict:
    parts = persona["name"].split()
    first, last = parts[0], parts[-1] if len(parts) > 1 else ""
    first_ascii = re.sub(r"[^a-z]", "", first.lower().replace("á", "a"))
    out = {}
    for k, v in BASE_DATA.items():
        out[k] = v.format(name=persona["name"], first=first, last=last, first_l=first_ascii or "user")
    return out


def stage_for(journey: dict, path: str) -> str | None:
    for st in journey.get("stages", []):
        if re.search(st["match"], path):
            return st["id"]
    return None
