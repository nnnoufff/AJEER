"""Agent tools. Each tool wraps one client call. The LLM never computes money or decides liability.

Policy answers come from the policy service (Member 2): every confident answer carries clauses; a weak or missing
answer returns found=False and needs_staff=True, so the agent hands over to the office instead of guessing.
"""

import re
from datetime import date, datetime, timedelta, timezone

from ajeer_contracts.common import CarCategory
from ajeer_contracts.decision import DecideRequest, FeeKind, FeeRequest, SearchFilters
from ajeer_contracts.gateway import BookingDraft
from ajeer_contracts.policy import SearchRequest

from app import clients, db
from app.config import settings
from app.search import marketplace_search
from app.terms import for_car
from app.terms import office_terms as terms_of
from app.terms import terms_with_source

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
        "input": {"rental_id": "str", "photo_url": "str"},
        "calls": "clients.vision_inspect + clients.decision_decide (the contract cap)",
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
        "calls": "terms.office_terms (form > uploaded policy > TGA minimum)",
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
        "calls": "the decision stored in the return report (clients.decision_decide at receive and review)",
    },
    {
        "name": "rental_report",
        "description": "The return report explained: damages vision found, why each has its status, rule, clause, fees, total.",
        "input": {"rental_id": "str"},
        "calls": "reports.get_for_rental",
    },
    {
        "name": "office_today",
        "description": "Office: cars leaving and returning today, new requests, reports to review, fleet, this month's payments.",
        "input": {"company_id": "str (from the login)"},
        "calls": "db.dashboard + db.company_income",
    },
    {
        "name": "office_rentals",
        "description": "Office: its rentals, optionally of one status.",
        "input": {"company_id": "str (from the login)", "status": "RentalStatus|None"},
        "calls": "db.company_rentals",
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


def _norm(text: str) -> str:
    """"Mercedes-Benz G63" -> "mercedesbenzg63": names compare without case, spaces or hyphens."""
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


def car_names(company_id: str | None = None) -> list[str]:
    """Every "Make Model" of the catalog (or one office), for the model to pick the exact names the user means."""
    cars = [c for co in db.list_companies() if not company_id or co.company_id == company_id
            for c in db.company_cars(co.company_id)]
    return sorted({f"{c.make} {c.model}" for c in cars})


def _matches(o, names: list[str], min_seats: int | None, min_year: int | None) -> bool:
    full = _norm(f"{o.car.make} {o.car.model}")
    return ((not names or any(_norm(n) and _norm(n) in full for n in names))
            and (not min_seats or o.car.seats >= min_seats)
            and (not min_year or o.car.year >= min_year))


def search_cars(start_at: str, end_at: str | None = None, city: str | None = None, category: str | None = None,
                max_daily_rate_sar: float | None = None, company_id: str | None = None, days: int | None = None,
                cars: list[str] | None = None, min_seats: int | None = None, min_year: int | None = None) -> dict:
    """Available cars across offices (or in one office), cheapest first. Totals come from decision /search.
    cars: makes or "Make Model" names (from car_names); min_seats, min_year: the user's other specs. Only cars that
    meet every spec are offered; when none does, the closest cars are offered as alternatives (no_match says so)."""
    when = _dates(start_at, end_at, days)
    if isinstance(when, dict):
        return when
    try:
        cat = CarCategory(category) if category else None
    except ValueError:
        cat = None  # an unknown category searches all categories
    names = [str(n) for n in (cars or []) if str(n).strip()]
    filters = SearchFilters(start_at=when[0], end_at=when[1], city=city or None, category=cat,
                            max_daily_rate_sar=max_daily_rate_sar or None)
    specs = bool(names or min_seats or min_year)

    def run(f: SearchFilters):
        r = marketplace_search(f)
        p = [o for o in r.offers if not company_id or o.car.company_id == company_id]
        return r, p, ([o for o in p if _matches(o, names, min_seats, min_year)] if specs else p)

    res, pool, matched = run(filters)
    over_budget = False
    if specs and not matched:
        # The named car or spec may be outside the guessed category (in testing: Lexus -> sedan hid the LX 600),
        # then outside the budget: look again without them, and say the car is over budget.
        for drop in ({"category": None}, {"category": None, "max_daily_rate_sar": None}):
            if all(getattr(filters, k) is None for k in drop):
                continue
            _, _, wider = run(filters.model_copy(update=drop))
            if wider:
                matched, over_budget = wider, "max_daily_rate_sar" in drop and filters.max_daily_rate_sar is not None
                if not over_budget:
                    filters = filters.model_copy(update=drop)
                break
    alternatives = res.alternatives or over_budget
    if res.alternatives and matched and specs and not over_budget:
        # The decision's closest cars include the named one: offer only cars that meet the specs.
        matched = [o for o in matched if o.within_budget] or matched
    no_match = None
    if specs and not matched:
        # Nothing meets the specs: the closest cars of the same search, said so (never shown as a match).
        no_match = {"cars": names, "min_seats": min_seats, "min_year": min_year}
        alternatives = True
        matched = pool
    offers = matched[:MAX_OFFERS]
    if over_budget:
        # Found by searching without the budget: they are over it, and the cards must say so.
        offers = [o.model_copy(update={"within_budget": o.car.daily_rate_sar <= filters.max_daily_rate_sar}) for o in offers]
    return {
        "found": bool(offers),
        "alternatives": alternatives,  # nothing matched the specs, category or budget: these are the closest cars
        "no_match": no_match,  # nothing has the specs the user gave: say so, these are other cars
        "over_budget": over_budget,  # the cars with the specs cost more than the budget
        "matching_count": 0 if no_match else len(matched),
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
    """The office's own policy first; when it has none, or no clause answers, the TGA regulation (every office's floor)."""
    res = _search(company_id, question)
    if res["found"]:
        return res
    tga = search_tga_rules(question)
    if tga["found"]:
        return {**tga, "note": "No clause in the office's own policy: this is the TGA regulation, which applies to every office."}
    return res


def get_policy_terms(company_id: str) -> dict:
    try:
        terms, source = terms_with_source(company_id)
        # source "tga": the office gave no terms of its own; these are the TGA regulation's minimum, cite its articles.
        return {"found": True, "source": source, **terms.model_dump(mode="json")}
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
    (re.compile(r"وقود|بنزين|البانزين|fuel"), "كمية الوقود في السيارة عند التسليم لا تقل عن الربع"),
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


# ---------- Return report, damages and liability (explained, never decided by the LLM) ----------

_TYPE_AR = {"scratch": "خدش", "dent": "صدمة", "crack": "شرخ", "broken_glass": "زجاج مكسور", "broken_lamp": "مصباح مكسور",
            "paint_damage": "ضرر في الطلاء"}
_SEVERITY_AR = {"minor": "بسيط", "medium": "متوسط", "severe": "شديد"}
_VIEW_AR = {"front": "الأمام", "front_left": "أمام يسار", "left": "اليسار", "rear_left": "خلف يسار", "rear": "الخلف",
            "rear_right": "خلف يمين", "right": "اليمين", "front_right": "أمام يمين"}
_PART_AR = {"front_bumper": "الصدام الأمامي", "rear_bumper": "الصدام الخلفي", "front_fender": "الرفرف الأمامي",
            "rear_quarter_panel": "الرفرف الخلفي", "front_door": "الباب الأمامي", "rear_door": "الباب الخلفي",
            "front_wheel": "العجلة الأمامية", "rear_wheel": "العجلة الخلفية", "rocker_panel": "العتبة الجانبية",
            "front_window": "النافذة الأمامية", "rear_window": "الزجاج الخلفي", "windshield": "الزجاج الأمامي",
            "headlight": "المصباح الأمامي", "taillight": "المصباح الخلفي", "hood": "الكبوت", "trunk": "الشنطة"}
_REPORT_STATUS_AR = {"awaiting_office_review": "بانتظار مراجعة المكتب", "awaiting_renter": "بانتظار موافقة العميل ودفعه",
                     "disputed": "معترض عليه", "closed": "مغلق"}
_RULE_WHY = {
    "R1_pre_existing": "الضرر موجود في صور الاستلام، فهو على المكتب وما ينحسب على العميل",
    "R2_normal_wear": "استهلاك عادي، على المكتب",
    "R3_contract_breach": "مخالفة للعقد (مثل سائق غير مسجل): العميل يتحمل تكلفة الإصلاح كاملة",
    "R4_comprehensive_deductible": "تأمين شامل: العميل يدفع الأقل بين تكلفة الإصلاح ومبلغ التحمّل، والباقي على التأمين",
    "R5_third_party_full": "تأمين ضد الغير ما يغطي السيارة المؤجرة: العميل يتحمل تكلفة الإصلاح كاملة",
}
_FEE_AR = {"late_return": "تأخير التسليم", "fuel": "نقص الوقود", "extra_km": "كيلومترات زائدة", "extend": "تمديد",
           "early_return": "إرجاع مبكر"}


def part_label(part: str) -> str:
    """'rear_door_left' -> 'الباب الخلفي يسار' (same names as the inspection pages)."""
    m = re.match(r"^(.*)_(left|right)$", part or "")
    base, side = (m.group(1), m.group(2)) if m else (part, None)
    name = "النافذة الخلفية" if base == "rear_window" and side else _PART_AR.get(base)
    if not name:
        return (part or "").replace("_", " ")
    return f"{name} {'يسار' if side == 'left' else 'يمين'}" if side else name


def _why_status(item) -> str:
    """Why vision's finding has this status, in words the renter and the office can check."""
    from app.lifecycle import CONFIDENCE_THRESHOLD

    d, pct, limit = item.damage, round(item.damage.confidence * 100), round(CONFIDENCE_THRESHOLD * 100)
    if item.photo_status.value == "tampered":
        return "صورة الإرجاع ما طابقت بصمتها المحفوظة وقت التصوير، فاستبعدناها من الحساب"
    return {
        "new": f"نظام الفحص لقى الضرر في صورة الإرجاع وما كان في صورة الاستلام لنفس الزاوية، بثقة {pct}% (الحد {limit}%)",
        "pre_existing": "نفس الضرر موجود في صورة الاستلام، فهو سابق وما ينحسب على العميل",
        "needs_confirmation": (f"ثقة نظام الفحص {pct}% أقل من الحد {limit}%" if d.is_new is not None
                               else "ما قدر نظام الفحص يقارنه بصورة الاستلام لنفس الزاوية")
                              + "، فيحتاج تأكيد موظف المكتب وما ينحسب قبل التأكيد",
        "confirmed": "أكّده موظف المكتب، وتكلفة الإصلاح من فاتورة أو عرض سعر الورشة",
        "rejected": "موظف المكتب استبعد هذا الضرر بعد المراجعة، فما ينحسب على العميل",
    }[item.status.value]


def _damage_info(item) -> dict:
    d = item.damage
    out = {
        "damage_id": d.damage_id, "part": part_label(d.part), "view": _VIEW_AR.get(d.view.value, d.view.value),
        "type": _TYPE_AR.get(d.type.value, d.type.value), "severity": _SEVERITY_AR.get(d.severity.value, d.severity.value),
        "confidence_pct": round(d.confidence * 100), "status": item.status.value, "why_status": _why_status(item),
        "charged": item.decision is not None and item.status.value in ("new", "confirmed") and item.photo_status.value == "verified",
        "repair_cost_sar": item.repair_cost_sar,
    }
    if item.decision:
        dec = item.decision
        out.update({
            "payer": dec.payer.value, "rule": dec.rule_id, "why_rule": _RULE_WHY.get(dec.rule_id, dec.rule_id),
            "renter_cap_sar": dec.renter_cap_sar, "renter_amount_sar": dec.renter_amount_sar,
            "clause": dec.clause.model_dump(mode="json") if dec.clause else None,
        })
        if dec.renter_amount_sar is None:
            out["amount_note"] = "المكتب ما أدخل تكلفة الإصلاح للحين: هذا أقصى مبلغ حسب العقد، مو المبلغ النهائي"
    return out


def _clauses(*items: dict) -> list[dict]:
    seen, out = set(), []
    for c in (i.get("clause") for i in items):
        if c and c["ref"] not in seen:
            seen.add(c["ref"])
            out.append(c)
    return out


def rental_report(rental_id: str) -> dict:
    """The return report of a rental, explained: each damage vision found (part, type, confidence), why it has its
    status, the liability rule and clause the decision service applied, the fees and the total. Amounts are AJEER's."""
    from app import reports

    rental = db.get_rental(rental_id)
    try:
        rep = reports.get_for_rental(rental_id)
    except db.NotFound:
        return {"found": False, "reason": "no_report_yet", "rental_status": rental.status.value,
                "note": "The report is built when the office receives the car."}
    damages = [_damage_info(i) for i in rep.damages]
    fees = [{"kind": _FEE_AR.get(f.kind.value, f.kind.value), "amount_sar": f.amount_sar, "breakdown": f.breakdown,
             "clause": f.clause.model_dump(mode="json") if f.clause else None} for f in rep.fees]
    return {
        "found": True, "report_id": rep.report_id, "status": rep.status.value,
        "status_ar": _REPORT_STATUS_AR.get(rep.status.value, rep.status.value), "damages": damages, "fees": fees,
        "renter_total_sar": rep.renter_total_sar, "dispute_reason": rep.dispute_reason,
        "dispute_ar": ("العميل اعترض على التقرير، والاعتراض للحين عند المكتب يراجعه: ما انرفض ولا انقبل. إذا ما اتفقوا، "
                       "يقيّم الضرر مقيّم معتمد من الهيئة السعودية للمقيمين المعتمدين (تقييم)، ويتحمل تكلفة التقرير "
                       "الطرف المخطئ (لائحة تأجير السيارات الخاصة، المادة 56)") if rep.status.value == "disputed" else None,
        "clauses": _clauses(*damages, *fees),
        "note": "AJEER never estimates a repair cost: the office enters it from the workshop invoice or quote. "
                "A dispute goes to an appraiser accredited by تقييم (TGA regulation 4801, Art. 56).",
    }


def decide_liability(rental_id: str, damage_id: str) -> dict:
    """Who pays for one damage of the return report, and why: the decision service's result as stored in the report
    (rule, cap, amount, clause). The LLM never decides liability."""
    rep = rental_report(rental_id)
    if not rep["found"]:
        return rep
    match = [d for d in rep["damages"] if d["damage_id"] == damage_id]
    if not match:
        return {"found": False, "reason": "damage_not_in_report", "damage_ids": [d["damage_id"] for d in rep["damages"]]}
    d = match[0]
    return {"found": True, **d, "clauses": _clauses(d)}


def inspect_damage(rental_id: str, photo_url: str) -> dict:
    """A scratch photo the renter sent in the chat during the rental (stage incident): vision finds the damage and the
    decision service gives the most the renter could pay under the contract. Information only: no report, no status."""
    from app import reports, storage
    from ajeer_contracts.gateway import PhotoStage, PhotoStatus

    photo = storage.photo_by_url(rental_id, photo_url, PhotoStage.incident)
    if photo is None:
        return {"found": False, "reason": "photo_not_found"}
    if storage.verify_photo(photo.photo_id) is PhotoStatus.tampered:
        return {"found": False, "reason": "photo_tampered"}
    rental = db.get_rental(rental_id)
    seen = clients.vision_inspect(rental_id, photo.view, storage.local_file(photo.url).read_bytes())
    if not seen.damages:
        return {"found": True, "damages": [], "note": "No clear damage in the photo. The office checks the car at return."}
    terms = reports._terms(rental)
    out = []
    for d in seen.damages:
        # As if it were new at return: the most the contract lets the office charge for it (no repair cost yet).
        dec = clients.decision_decide(DecideRequest(rental_id=rental_id, damage=d.model_copy(update={"is_new": True}),
                                                    terms=terms))
        out.append({"part": part_label(d.part), "type": _TYPE_AR.get(d.type.value, d.type.value),
                    "severity": _SEVERITY_AR.get(d.severity.value, d.severity.value),
                    "confidence_pct": round(d.confidence * 100), "rule": dec.rule_id,
                    "why_rule": _RULE_WHY.get(dec.rule_id, dec.rule_id), "renter_cap_sar": dec.renter_cap_sar,
                    "clause": dec.clause.model_dump(mode="json") if dec.clause else None})
    return {"found": True, "damages": out, "clauses": _clauses(*out),
            "note": "Information only: nothing is charged now. If the damage was already there at pickup it is the "
                    "office's. The office decides at return, with the workshop's cost."}


# ---------- Office assistant (the office's own company, from the login) ----------

def _rental_line(r) -> dict:
    return {"rental_id": r.rental_id, "car": f"{r.car_make} {r.car_model} {r.car_year}", "plate": r.plate,
            "renter": r.renter_name, "start": r.start_at.astimezone(RIYADH).strftime("%Y-%m-%d %H:%M"),
            "end": r.end_at.astimezone(RIYADH).strftime("%Y-%m-%d %H:%M"), "total_sar": r.total_sar}


def month_start() -> datetime:
    """The first moment of this month in Riyadh: "دخل الشهر" on the dashboard and in the agent."""
    return datetime.now(RIYADH).replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def office_today(company_id: str) -> dict:
    """The office's day: cars leaving and coming back today, new requests, reports waiting, fleet counts, and the
    payments of this month. Counted and summed by the database, never by the LLM."""
    now = datetime.now(RIYADH)
    d = db.dashboard(company_id, now)
    return {
        "found": True, "date": now.strftime("%Y-%m-%d"),
        "pickups_today": {"count": len(d.pickups_today), "rentals": [_rental_line(r) for r in d.pickups_today]},
        "returns_today": {"count": len(d.returns_today), "rentals": [_rental_line(r) for r in d.returns_today]},
        "new_requests": {"count": len(d.requests), "rentals": [_rental_line(r) for r in d.requests]},
        "reports_to_review": {"count": len(d.awaiting_review), "rentals": [_rental_line(r) for r in d.awaiting_review]},
        "extension_requests": {"count": len(d.extensions), "requests": [
            {"rental_id": e.rental_id, "days": e.days, "amount_sar": e.amount_sar,
             "new_end": e.new_end_at.astimezone(RIYADH).strftime("%Y-%m-%d %H:%M")} for e in d.extensions]},
        "fleet": d.fleet.model_dump(), "fleet_total": sum(d.fleet.model_dump().values()),
        "this_month_payments": db.company_income(company_id, month_start()),
        "note": ("Payments are test payments (no real money). this_month_payments.total_paid_sar is «دخل الشهر», the "
                 "same figure as the dashboard: say that number. Refunded payments are already left out of it "
                 "(refunded_sar is only what was given back); never add or subtract them yourself."),
    }


def office_rentals(company_id: str, status: str | None = None) -> dict:
    """The office's rentals, optionally of one status (requested, contracted, active, returned, closed, ...)."""
    from ajeer_contracts.gateway import RentalStatus

    try:
        st = RentalStatus(status) if status else None
    except ValueError:
        return {"found": False, "error": "unknown_status", "statuses": [s.value for s in RentalStatus]}
    rows = db.company_rentals(company_id, st)
    return {"found": True, "status": status, "count": len(rows), "rentals": [_rental_line(r) | {"status": r.status.value}
                                                                              for r in rows[-20:]]}


def calc_fees(rental_id: str, kind: str, days: int = 0, hours: int = 0) -> dict:
    """A fee for the renter's own rental, computed by decision /fees from the office's terms (never by the LLM).
    extend: also says if the car is free for the extra days (the agent does not extend: the office does)."""
    try:
        fee_kind = FeeKind(kind)
    except ValueError:
        return {"found": False, "error": "unknown_kind", "kinds": [k.value for k in FeeKind]}
    rental = db.get_rental(rental_id)
    if fee_kind is FeeKind.early_return and not days:
        # "لو رجعتها بدري": the unused days are the whole days left of the booking from now.
        days = max(0, (rental.end_at - datetime.now(timezone.utc)).days)
    terms = for_car(terms_of(rental.company_id), rental.car_id)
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
        # Words for the model: in testing it read car_free_for_extension as "the car is free of charge".
        out["availability_ar"] = ("السيارة متاحة للأيام الإضافية" if out["car_free_for_extension"]
                                  else "السيارة محجوزة لعميل ثاني بعد حجزك، فما يمديك تمدد هالمدة")
        out["approval_ar"] = "التمديد يحتاج موافقة المكتب قبل نهاية العقد (لائحة تأجير السيارات الخاصة، المادة 34)"
    return out
