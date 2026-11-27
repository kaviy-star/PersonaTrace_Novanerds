"""Three small demo web apps, each in a v1 (planted UX issues) and v2 (fixed) flavour.

Mounted under /demo/{app}/{v}/ on the main server so the agent can test them offline.
"""
from __future__ import annotations

import asyncio
import json
import random
import re
from pathlib import Path
from urllib.parse import quote, unquote

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

PRODUCTS = [
    {"slug": "pour-over", "name": "Stoneware pour-over set", "price": 48.00, "tone": "#C9A27E", "shape": "cone",
     "blurb": "Hand-thrown dripper and carafe in a speckled oat glaze. Makes two cups."},
    {"slug": "linen-throw", "name": "Washed linen throw", "price": 72.00, "tone": "#9FB3A2", "shape": "fold",
     "blurb": "Heavyweight Lithuanian linen, pre-washed for softness. 130 × 170 cm."},
    {"slug": "oak-board", "name": "Oak serving board", "price": 36.00, "tone": "#B07D4F", "shape": "board",
     "blurb": "A single piece of FSC oak, oiled by hand. Long enough for a loaf."},
    {"slug": "tumblers", "name": "Recycled glass tumblers", "price": 24.00, "tone": "#8FB8C4", "shape": "glass",
     "blurb": "Set of four, blown from recycled bottle glass with a faint green tint."},
    {"slug": "candle", "name": "Beeswax pillar candle", "price": 18.00, "tone": "#E2C275", "shape": "pillar",
     "blurb": "Pure Somerset beeswax. Burns clean for around 60 hours."},
    {"slug": "enamel-pot", "name": "Enamel storage pot", "price": 29.00, "tone": "#D98C7A", "shape": "pot",
     "blurb": "Airtight lid, steel body, soft terracotta enamel."},
]
PMAP = {p["slug"]: p for p in PRODUCTS}
SERVICE_FEE = {"v1": 4.99, "v2": 2.50}


def _v(v: str) -> str:
    return "v2" if v == "v2" else "v1"


def _ctx(request: Request, app: str, v: str, **kw):
    base = f"/demo/{app}/{v}"
    return {"request": request, "v": v, "fixed": v == "v2", "base": base, **kw}


def _basket(request: Request) -> list[dict]:
    raw = request.cookies.get("larder_basket", "")
    items = [s for s in unquote(raw).split(",") if s in PMAP]
    return [PMAP[s] for s in items]


def _money(x: float) -> str:
    return f"£{x:,.2f}"


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s or "")


# ------------------------------------------------------------------ Larder & Co.
@router.get("/larder/{v}/", response_class=HTMLResponse)
def larder_home(request: Request, v: str):
    v = _v(v)
    return templates.TemplateResponse(request, "larder/home.html", _ctx(request, "larder", v, products=PRODUCTS, basket=_basket(request), money=_money))


@router.get("/larder/{v}/product/{slug}", response_class=HTMLResponse)
def larder_product(request: Request, v: str, slug: str):
    v = _v(v)
    p = PMAP.get(slug) or PRODUCTS[0]
    return templates.TemplateResponse(request, "larder/product.html", _ctx(request, "larder", v, p=p, basket=_basket(request), money=_money))


@router.post("/larder/{v}/basket/add")
async def larder_add(request: Request, v: str):
    v = _v(v)
    form = await request.form()
    slug = str(form.get("slug", ""))
    items = [p["slug"] for p in _basket(request)]
    if slug in PMAP:
        items.append(slug)
    resp = RedirectResponse(f"/demo/larder/{v}/basket", status_code=303)
    resp.set_cookie("larder_basket", quote(",".join(items)), path="/demo/larder")
    return resp


def _totals(request: Request, v: str) -> dict:
    items = _basket(request)
    sub = sum(p["price"] for p in items)
    fee = SERVICE_FEE[v] if items else 0
    return {"items": items, "subtotal": sub, "fee": fee, "total": sub + fee}


@router.get("/larder/{v}/basket", response_class=HTMLResponse)
def larder_basket(request: Request, v: str):
    v = _v(v)
    return templates.TemplateResponse(request, "larder/basket.html", _ctx(request, "larder", v, t=_totals(request, v), basket=_basket(request), money=_money))


@router.get("/larder/{v}/account", response_class=HTMLResponse)
def larder_account(request: Request, v: str):
    v = _v(v)
    if v == "v2":
        return RedirectResponse(f"/demo/larder/{v}/checkout", status_code=303)
    return templates.TemplateResponse(request, "larder/account.html", _ctx(request, "larder", v, basket=_basket(request)))


@router.get("/larder/{v}/checkout", response_class=HTMLResponse)
def larder_checkout(request: Request, v: str):
    v = _v(v)
    return templates.TemplateResponse(request, "larder/checkout.html", _ctx(request, "larder", v, values={}, errors={}, error=None, basket=_basket(request), t=_totals(request, v), money=_money))


@router.post("/larder/{v}/checkout")
async def larder_checkout_post(request: Request, v: str):
    v = _v(v)
    form = {k: str(val) for k, val in (await request.form()).items()}
    required = ["name", "email", "address", "city", "postcode"] + (["phone", "heard"] if v == "v1" else [])
    errors: dict[str, str] = {}
    labels = {"name": "full name", "email": "email address", "address": "address", "city": "town or city", "postcode": "postcode", "phone": "phone number", "heard": "how you heard about us"}
    for k in required:
        if not form.get(k, "").strip():
            errors[k] = f"Enter your {labels[k]}"
    if form.get("email") and "@" not in form["email"]:
        errors["email"] = "Enter an email address like name@example.com"
    phone = form.get("phone", "")
    if v == "v1" and phone and not re.fullmatch(r"\d{10,11}", phone):
        errors["phone"] = "bad"
    if v == "v2" and phone and len(_digits(phone)) < 10:
        errors["phone"] = "Enter a phone number with at least 10 digits"
    if errors:
        error = "Error 422: invalid input." if v == "v1" else "Check the highlighted fields"
        return templates.TemplateResponse(
            request, "larder/checkout.html",
            _ctx(request, "larder", v, values=form, errors=errors if v == "v2" else {}, error=error, basket=_basket(request), t=_totals(request, v), money=_money),
            status_code=422 if v == "v1" else 200,
        )
    resp = RedirectResponse(f"/demo/larder/{v}/payment", status_code=303)
    resp.set_cookie("larder_ship", quote(json.dumps({"name": form.get("name"), "city": form.get("city")})), path="/demo/larder")
    return resp


@router.get("/larder/{v}/payment", response_class=HTMLResponse)
def larder_payment(request: Request, v: str):
    v = _v(v)
    return templates.TemplateResponse(request, "larder/payment.html", _ctx(request, "larder", v, t=_totals(request, v), basket=_basket(request), money=_money, error=None, values={}))


@router.post("/larder/{v}/payment")
async def larder_payment_post(request: Request, v: str):
    v = _v(v)
    form = {k: str(val) for k, val in (await request.form()).items()}
    await asyncio.sleep(3.5 if v == "v1" else 0.3)
    if len(_digits(form.get("card", ""))) < 15 or not form.get("cvc"):
        return templates.TemplateResponse(
            request, "larder/payment.html",
            _ctx(request, "larder", v, t=_totals(request, v), basket=_basket(request), money=_money,
                 error="Transaction declined." if v == "v1" else "Check your card number and the 3-digit security code on the back of your card", values=form),
        )
    resp = RedirectResponse(f"/demo/larder/{v}/confirmation", status_code=303)
    return resp


@router.get("/larder/{v}/confirmation", response_class=HTMLResponse)
def larder_confirmation(request: Request, v: str):
    v = _v(v)
    t = _totals(request, v)
    resp = templates.TemplateResponse(request, "larder/confirmation.html", _ctx(request, "larder", v, t=t, money=_money, order_no=f"LC-{random.randint(10000, 99999)}", basket=[]))
    resp.delete_cookie("larder_basket", path="/demo/larder")
    return resp


# ------------------------------------------------------------------ Fernbank
@router.get("/fernbank/{v}/", response_class=HTMLResponse)
def fern_home(request: Request, v: str):
    v = _v(v)
    return templates.TemplateResponse(request, "fernbank/landing.html", _ctx(request, "fernbank", v))


@router.get("/fernbank/{v}/signup", response_class=HTMLResponse)
def fern_signup(request: Request, v: str):
    v = _v(v)
    return templates.TemplateResponse(request, "fernbank/signup.html", _ctx(request, "fernbank", v, values={}, errors={}, error=None))


def _password_ok(p: str) -> bool:
    return len(p) >= 12 and bool(re.search(r"\d", p)) and bool(re.search(r"[^A-Za-z0-9]", p))


@router.post("/fernbank/{v}/signup")
async def fern_signup_post(request: Request, v: str):
    v = _v(v)
    form = {k: str(val) for k, val in (await request.form()).items()}
    errors: dict[str, str] = {}
    error = None
    for k, lab in [("name", "your full name"), ("email", "your email address"), ("password", "a password"), ("dob", "your date of birth")]:
        if not form.get(k, "").strip():
            errors[k] = f"Enter {lab}"
    pw = form.get("password", "")
    if pw and not _password_ok(pw):
        errors["password"] = "Use at least 12 characters, including a number and a symbol"
    if pw and form.get("confirm") != pw:
        errors["confirm"] = "The passwords don't match"
    dob = form.get("dob", "")
    if v == "v1" and dob and not re.fullmatch(r"\d{2}/\d{2}/\d{4}", dob):
        errors["dob"] = "bad"
    if not form.get("agree"):
        errors["agree"] = "Tick the box to agree to the terms"
    if errors:
        if v == "v1":
            error = "Password does not meet policy requirements." if "password" in errors else "Invalid input. Please try again."
        else:
            error = "There's a problem with " + ("1 field" if len(errors) == 1 else f"{len(errors)} fields")
        keep = {k: val for k, val in form.items() if k not in ("password", "confirm")} if v == "v1" else form
        return templates.TemplateResponse(request, "fernbank/signup.html", _ctx(request, "fernbank", v, values=keep, errors=errors if v == "v2" else {}, error=error))
    resp = RedirectResponse(f"/demo/fernbank/{v}/welcome", status_code=303)
    resp.set_cookie("fern_name", quote(form.get("name", "").split(" ")[0]), path="/demo/fernbank")
    return resp


@router.get("/fernbank/{v}/welcome", response_class=HTMLResponse)
def fern_welcome(request: Request, v: str):
    v = _v(v)
    return templates.TemplateResponse(request, "fernbank/welcome.html", _ctx(request, "fernbank", v, first=unquote(request.cookies.get("fern_name", "there"))))


# ------------------------------------------------------------------ CityCare
def _booking(request: Request) -> dict:
    try:
        return json.loads(unquote(request.cookies.get("cc_booking", "{}")))
    except Exception:
        return {}


def _with_booking(resp, b: dict):
    resp.set_cookie("cc_booking", quote(json.dumps(b)), path="/demo/citycare")
    return resp


SLOTS = ["08:10", "09:30", "10:50", "13:20", "14:40", "16:00"]


@router.get("/citycare/{v}/", response_class=HTMLResponse)
def cc_home(request: Request, v: str):
    v = _v(v)
    return templates.TemplateResponse(request, "citycare/home.html", _ctx(request, "citycare", v))


@router.get("/citycare/{v}/book/service", response_class=HTMLResponse)
def cc_service(request: Request, v: str):
    v = _v(v)
    return templates.TemplateResponse(request, "citycare/service.html", _ctx(request, "citycare", v, b=_booking(request), error=None))


@router.post("/citycare/{v}/book/service")
async def cc_service_post(request: Request, v: str):
    v = _v(v)
    form = {k: str(val) for k, val in (await request.form()).items()}
    if not form.get("service") or not form.get("mode"):
        return templates.TemplateResponse(request, "citycare/service.html", _ctx(request, "citycare", v, b=form,
                                          error="Required." if v == "v1" else "Choose a service and how you'd like to be seen"))
    b = _booking(request)
    b.update(form)
    return _with_booking(RedirectResponse(f"/demo/citycare/{v}/book/time", status_code=303), b)


@router.get("/citycare/{v}/book/time", response_class=HTMLResponse)
def cc_time(request: Request, v: str):
    v = _v(v)
    return templates.TemplateResponse(request, "citycare/time.html", _ctx(request, "citycare", v, slots=SLOTS, b=_booking(request), error=None))


@router.post("/citycare/{v}/book/time")
async def cc_time_post(request: Request, v: str):
    v = _v(v)
    form = {k: str(val) for k, val in (await request.form()).items()}
    if form.get("slot") not in SLOTS:
        return templates.TemplateResponse(request, "citycare/time.html", _ctx(request, "citycare", v, slots=SLOTS, b=_booking(request),
                                          error="Required." if v == "v1" else "Choose a time for your appointment"))
    b = _booking(request)
    b["slot"] = form["slot"]
    return _with_booking(RedirectResponse(f"/demo/citycare/{v}/book/details", status_code=303), b)


@router.get("/citycare/{v}/book/details", response_class=HTMLResponse)
def cc_details(request: Request, v: str):
    v = _v(v)
    return templates.TemplateResponse(request, "citycare/details.html", _ctx(request, "citycare", v, values={}, errors={}, error=None, b=_booking(request)))


@router.post("/citycare/{v}/book/details")
async def cc_details_post(request: Request, v: str):
    v = _v(v)
    form = {k: str(val) for k, val in (await request.form()).items()}
    errors = {}
    for k, lab in [("name", "your full name"), ("dob", "your date of birth"), ("phone", "a phone number")]:
        if not form.get(k, "").strip():
            errors[k] = f"Enter {lab}"
    phone = form.get("phone", "")
    if v == "v1" and phone and not re.fullmatch(r"\d{10,11}", phone):
        errors["phone"] = "bad"
    if v == "v2" and phone and len(_digits(phone)) < 10:
        errors["phone"] = "Enter a phone number with at least 10 digits, like 07700 900123"
    if errors:
        if v == "v1":  # planted: wipes the form and shows a vague message
            return templates.TemplateResponse(request, "citycare/details.html", _ctx(request, "citycare", v, values={}, errors={}, error="Form invalid.", b=_booking(request)))
        return templates.TemplateResponse(request, "citycare/details.html", _ctx(request, "citycare", v, values=form, errors=errors, error="Check the highlighted fields", b=_booking(request)))
    b = _booking(request)
    b.update({"name": form.get("name")})
    return _with_booking(RedirectResponse(f"/demo/citycare/{v}/book/done", status_code=303), b)


@router.get("/citycare/{v}/book/done", response_class=HTMLResponse)
def cc_done(request: Request, v: str):
    v = _v(v)
    return templates.TemplateResponse(request, "citycare/done.html", _ctx(request, "citycare", v, b=_booking(request), ref=f"CC-{random.randint(10000, 99999)}"))


@router.get("/", response_class=HTMLResponse)
def demo_index(request: Request):
    return RedirectResponse("/apps")
