"""Agent tools. Each tool wraps one client call. The LLM never computes money or decides liability.

Policy answers come from the policy service (Member 2): every confident answer carries clauses; a weak or missing
answer returns found=False and needs_staff=True, so the agent hands over to the office instead of guessing.
"""

import re
from datetime import date, datetime, timedelta, timezone

from ajeer_contracts.common import CarCategory
from ajeer_contracts.decision import FeeKind, FeeRequest, SearchFilters
from ajeer_contracts.gateway import BookingDraft
from ajeer_contracts.policy import SearchRequest

from app import clients, db
from app.config import settings
from app.search import marketplace_search

# Saudi Arabia has one time zone and no daylight saving.
RIYADH = timezone(timedelta(hours=3), "Asia/Riyadh")
PICKUP_HOUR = 10  # a date without a time means 10:00 Riyadh time (same default as the pages)
MAX_OFFERS = 5

# Below this the policy service itself says "no clear clause" (backend/policy: answers under 0.5 have no evidence).
MIN_CONFIDENCE = 0.5

TOOL_SPECS = [
    {
        "name": "search_cars",
        "description": "Find available cars across offices for dates, with an optional daily budget and category. "
        "Returns offers cheapest first; when nothing fits the budget, the closest alternatives.",
        "input": {"start_at": "datetime", "end_at": "datetime", "city": "str|None", "category": "CarCategory|None", "max_daily_rate_sar": "float|None"},
        "calls": "db.search_inputs + clients.decision_search",
    },
    {
        "name": "prepare_booking",
        "description": "Build a booking draft (car, dates, total) for the renter to confirm. Never books.",
        "input": {"car_id": "str", "start_at": "datetime", "end_at": "datetime"},
        "calls": "returns gateway.BookingDraft",
    },
    {
        "name": "inspect_damage",
        "description": "Detect damage in a photo the renter sent. Returns part, type, severity, confidence. Informational: never opens a report.",
        "input": {"rental_id": "str", "view": "View", "photo_url": "str"},
        "calls": "clients.vision_inspect",
    },
    {
        "name": "search_policy",
        "description": "Answer a question from an office's policy with cited clauses.",
        "input": {"company_id": "str", "question": "str"},
        "calls": "clients.policy_search",
    },
    {
        "name": "get_policy_terms",
        "description": "The office's extracted terms: insurance type, deductible, daily rate, driver age, late fee, exclusions.",
        "input": {"company_id": "str"},
        "calls": "clients.policy_terms",
    },
    {
        "name": "search_regulations",
        "description": "Search the TGA violation tables (rental regulation). Fines there are unverified: say so.",
        "input": {"question": "str"},
        "calls": "clients.policy_search on settings.tga_scopes",
    },
    {
        "name": "decide_liability",
        "description": "Who pays for a damage and the most the renter can pay under the contract (no repair cost estimate).",
        "input": {"rental_id": "str", "damage_id": "str"},
        "calls": "clients.decision_decide",
    },
    {
        "name": "calc_fees",
        "description": "Fee for extending, returning early or late, missing fuel or extra km, from the office's policy.",
        "input": {"rental_id": "str", "kind": "FeeKind", "days": "int", "hours": "int"},
        "calls": "clients.decision_fees",
    },
]


def parse_when(value: str) -> datetime:
    """"2026-12-10" or "2026-12-10T14:00" (Riyadh time unless it carries a zone) -> aware datetime."""
    value = str(value).strip()
    if len(value) == 10:
        d = date.fromisoformat(value)
        return datetime(d.year, d.month, d.day, PICKUP_HOUR, tzinfo=RIYADH)
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=RIYADH)


def _dates(start_at: str, end_at: str | None, days: int | None = None) -> tuple[datetime, datetime] | dict:
    """Pickup and return; "من بكرة يومين" is easier for the model as start + days than as two dates."""
    try:
        start = parse_when(start_at)
        end = parse_when(end_at) if end_at else start + timedelta(days=int(days or 0))
    except (TypeError, ValueError):
        return {"found": False, "error": "invalid_dates", "hint": "Use YYYY-MM-DD, and end_at or days."}
    if end <= start:
        return {"found": False, "error": "invalid_dates", "hint": "The return date must be after the pickup date."}
    if start.date() < datetime.now(RIYADH).date():
        return {"found": False, "error": "past_dates", "hint": "The pickup date is in the past: ask the user for new dates."}
    return start, end


def search_cars(start_at: str, end_at: str | None = None, city: str | None = None, category: str | None = None,
                max_daily_rate_sar: float | None = None, company_id: str | None = None, days: int | None = None) -> dict:
    """Available cars across offices (or in one office), cheapest first. Totals come from decision /search."""
    when = _dates(start_at, end_at, days)
    if isinstance(when, dict):
        return when
    try:
        cat = CarCategory(category) if category else None
    except ValueError:
        cat = None  # an unknown category searches all categories
    filters = SearchFilters(start_at=when[0], end_at=when[1], city=city or None, category=cat,
                            max_daily_rate_sar=max_daily_rate_sar or None)
    res = marketplace_search(filters)
    offers = [o for o in res.offers if not company_id or o.car.company_id == company_id][:MAX_OFFERS]
    return {
        "found": bool(offers),
        "alternatives": res.alternatives,  # nothing matched the category/budget: these are the closest cars
        "start_at": when[0].isoformat(),
        "end_at": when[1].isoformat(),
        "filters": filters.model_dump(mode="json"),
        "offers": [o.model_dump(mode="json") for o in offers],
    }


def prepare_booking(car_id: str, start_at: str, end_at: str) -> dict:
    """A booking draft for the renter to confirm in the UI. Never books. Total = days x the car's daily rate."""
    when = _dates(start_at, end_at)
    if isinstance(when, dict):
        return when
    try:
        car = db.get_car(car_id)
    except db.NotFound:
        return {"found": False, "error": "car_not_found"}
    if not db.car_available(car_id, *when):
        return {"found": False, "error": "car_unavailable", "hint": "The car is booked for these dates: search again."}
    company = next((c for c in db.list_companies() if c.company_id == car.company_id), None)
    draft = BookingDraft(car_id=car.car_id, company_name=company.name if company else car.company_id,
                         start_at=when[0], end_at=when[1], total_sar=car.daily_rate_sar * db.rental_days(*when))
    return {"found": True, "booking_draft": draft.model_dump(mode="json"), "note": "Not booked: the renter confirms in the app."}


def inspect_damage(rental_id: str, view: str, photo_url: str) -> dict:
    raise NotImplementedError


def _search(scope: str, question: str, top_k: int = 3) -> dict:
    try:
        res = clients.policy_search(SearchRequest(company_id=scope, question=question, top_k=top_k))
    except clients.ServiceError as e:
        if e.code in ("policy_not_found", "invalid_company_id"):
            return {"found": False, "needs_staff": True, "reason": "no_policy_uploaded", "scope": scope, "clauses": []}
        return {"found": False, "needs_staff": True, "reason": f"policy_service_error:{e.code}", "scope": scope, "clauses": []}
    found = res.confidence >= MIN_CONFIDENCE and bool(res.clauses)
    return {
        "found": found,
        "needs_staff": not found,
        "scope": scope,
        # A weak match's text names "closest clauses": not an answer, so the model never repeats it.
        "answer": res.answer if found else None,
        "confidence": round(res.confidence, 2),
        # Weak matches are not evidence: they are never shown as the clause behind an answer.
        "clauses": [c.model_dump() for c in res.clauses] if found else [],
    }


def search_policy(company_id: str, question: str) -> dict:
    return _search(company_id, question)


def get_policy_terms(company_id: str) -> dict:
    try:
        return {"found": True, **clients.policy_terms(company_id).model_dump(mode="json")}
    except clients.ServiceError as e:
        return {"found": False, "needs_staff": True, "reason": e.code, "company_id": company_id}


def office_terms() -> dict:
    """Every office's extracted terms, for a policy question with no office selected (marketplace): each office has
    its own policy, so there is no single answer. Clause refs carry the office name so the answer can cite them."""
    offices = []
    for co in db.list_companies():
        t = get_policy_terms(co.company_id)
        if not t["found"]:
            offices.append({"company_id": co.company_id, "office": co.name, "found": False, "reason": "terms_not_in_contract"})
            continue
        clauses = [{"ref": f"{co.name} — {c['ref']}", "text": c["text"]} for c in t.get("clauses", [])]
        offices.append({**t, "office": co.name, "clauses": clauses})
    return {"found": any(o["found"] for o in offices), "offices": offices}


def _best(scopes: list[str], question: str) -> dict:
    results = [_search(scope, question) for scope in scopes]
    results.sort(key=lambda r: (r["found"], r.get("confidence", 0)), reverse=True)
    return results[0] if results else {"found": False, "needs_staff": True, "clauses": []}


# Renters ask in their words ("رسوم التأخير"); the regulation says "تكلفة ساعات التأخير". The regulation's own wording
# is added to the query for the core topics so its article is found (retrieval only: the answer still quotes the article).
_TGA_WORDING = [
    (re.compile(r"تأخ|تاخ|متأخر|late"), "تحتسب قيمة ساعات التأخير عن الموعد المحدد لإعادة السيارة"),
    (re.compile(r"تمديد|امدد|أمدد|يمدد|extend"), "يمدد العقد بطلب من المستفيد بعد موافقة مقدم الخدمة"),
    (re.compile(r"تحمل|التحمل|deductible"), "نسبة التحمل في العقد حسب وثيقة التأمين"),
    (re.compile(r"قبل (?:نهاية|انتهاء)|بدري|early"), "سياسة إعادة السيارة قبل انتهاء مدة العقد"),
    (re.compile(r"عطل|تعطل|سحب|breakdown"), "نقل السيارة المتعطلة واستبدال السيارة عند الخلل الفني"),
    (re.compile(r"ضرر|أضرار|اضرار|تقدير|damage"), "تقدير الضرر الواقع على السيارة عن طريق جهة التقييم المعتمدة"),
]


def tga_query(question: str) -> str:
    extra = [w for rx, w in _TGA_WORDING if rx.search(question)]
    return " ".join([question, *extra])


def search_tga_rules(question: str) -> dict:
    """The TGA private-car rental regulation (articles: contract, extension, late return, insurance...): the rule for every office."""
    return {**_best(settings.tga_rule_scopes, tga_query(question)), "source": "TGA rental regulation"}


def search_regulations(question: str) -> dict:
    """Both TGA tables (private car, apps); the best confident result first."""
    results = [_search(scope, question) for scope in settings.tga_scopes]
    results.sort(key=lambda r: (r["found"], r.get("confidence", 0)), reverse=True)
    best = results[0] if results else {"found": False, "needs_staff": True, "clauses": []}
    return {**best, "unverified": True, "note": "TGA fines come from a table not checked against the official text."}


def decide_liability(rental_id: str, damage_id: str) -> dict:
    raise NotImplementedError


def calc_fees(rental_id: str, kind: str, days: int = 0, hours: int = 0) -> dict:
    """A fee for the renter's own rental, computed by decision /fees from the office's terms (never by the LLM).
    extend: also says if the car is free for the extra days (the agent does not extend: the office does)."""
    try:
        fee_kind = FeeKind(kind)
    except ValueError:
        return {"found": False, "error": "unknown_kind", "kinds": [k.value for k in FeeKind]}
    rental = db.get_rental(rental_id)
    terms = clients.policy_terms(rental.company_id)
    try:
        fee = clients.decision_fees(FeeRequest(rental_id=rental_id, terms=terms, kind=fee_kind, days=max(0, int(days or 0)),
                                               hours=max(0, int(hours or 0))))
    except clients.ServiceError as e:
        if e.status == 422:  # the office's policy does not give the value this fee needs
            return {"found": False, "reason": "not_in_contract", "kind": kind}
        raise
    out = {"found": True, **fee.model_dump(mode="json")}
    if fee_kind is FeeKind.extend and days:
        new_end = rental.end_at + timedelta(days=int(days))
        out["booking_ends_now"] = rental.end_at.astimezone(RIYADH).isoformat()
        out["end_after_extension"] = new_end.astimezone(RIYADH).isoformat()
        out["car_free_for_extension"] = db.car_available(rental.car_id, rental.end_at, new_end)
        out["extension_notice_hours"] = terms.extension_notice_hours
    return out
