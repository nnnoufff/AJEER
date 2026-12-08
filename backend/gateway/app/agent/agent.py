"""Orchestrator agent "Ask AJEER" — Member 4.

One LLM (OpenAI API, LLM_API_KEY) with tool calling. Text or voice: the browser turns speech into text
(chat/useVoice.js), so the agent always receives text. Context loaded before the first turn:
  - no company, no rental: marketplace search across offices + general questions
  - company_id only: that office's policy
  - during a rental: the rental, its contract and the office's policy
Rules:
  - every policy answer cites a clause or sets needs_staff=True
  - the LLM never computes money or decides liability: tools do (decision service)
  - the agent NEVER books: search_cars returns offers, prepare_booking returns a BookingDraft,
    and the renter presses confirm in the UI (POST /rentals, then payment)
  - a scratch photo during the rental gets the contract cap and the cited clause, for information only:
    the agent never opens a report and never changes any status
  - AJEER never estimates repair costs: answers give the most the renter can pay under the contract

Tools: the policy tools (search_policy, get_policy_terms, office_terms, search_tga_rules, search_regulations), the
marketplace tools (search_cars -> offers, prepare_booking -> booking_draft), the rental tools (calc_fees, rental_report,
damage_liability, inspect_damage for a scratch photo) and the office tools (office_today, office_rentals). The rental and
the office come from the login (main.py checks the token), never from the model.
Without LLM_API_KEY (or when the API fails) the agent answers from the policy search alone.
"""

import json
import logging
import re
import time

from datetime import datetime, timedelta

from ajeer_contracts.common import Clause
from ajeer_contracts.decision import CarOffer, SearchFilters
from ajeer_contracts.gateway import BookingDraft, ChatRequest, ChatResponse

from app import clients, db
from app.agent import tools
from app.config import settings

log = logging.getLogger("gateway.agent")

SYSTEM_PROMPT = """You are "اسأل أجير" (Ask AJEER), the assistant of AJEER, a Saudi car-rental marketplace.
Reply in the user's language; for Arabic use clear Gulf Arabic (لقيت، تبي، بكرة، وش، أبشر), not formal Arabic
(not وجدت، هل ترغب، ممكن تخبرني). Keep answers short (2-4 sentences).

Hard rules:
1. Office policy questions: call search_policy (or get_policy_terms) first. Answer ONLY from what the tools return and
   name the clause ref you used (for example «Policy §4.2»). Never invent a clause, a number or a rule.
2. If the terms do not answer the question, call search_policy. If nothing answers it (found=false), call
   handoff_to_staff and say the office staff will confirm. Do not guess. Greetings and small talk need no clause.
3. Never compute money yourself: no multiplying, adding or totals. Give the rate exactly as the clause states it
   (for example "30 ريال عن كل ساعة تأخير") and say the exact amount is calculated by the office at return.
   Never estimate a repair cost. Never decide who is liable for a damage.
4. Never book, cancel or change anything. You only inform.
5. TGA regulation questions: call search_regulations. Describe the violation using its own description from the
   table. If that description is not what the user asked about, say you found no exact match and name the closest
   violation with its own description. Never relabel a violation to fit the question.
6. AJEER does not handle the accident procedure (reporting it, Najm, Taqdeer): for that, tell the user to follow the
   official procedure. But what the renter pays under the contract after an accident (deductible, exclusions) IS a
   policy question: search the policy for it.
7. "How much do I pay after an accident or a damage?": call get_policy_terms. With comprehensive insurance the renter's
   share is AT MOST the deductible (deductible_sar) per accident in which the renter is at fault: say "أقصى مبلغ"
   and cite the deductible clause. Name the exclusions where the renter pays the full cost and cite that clause.
   Say the final amount is set after the office reviews the damage. Never present the deductible as a fixed charge.
   If the user's situation matches an exclusion (for example driving outside the Kingdom), lead with that: the
   deductible cap does not apply and the renter bears the full cost.
   With third_party insurance, the renter bears the full cost of damage to the rented car (cite the clause).
8. When you call search_policy, phrase the question with contract words (for example "نسبة التحمل عند الحادث"
   rather than "كم بدفع لو صدمت").
9. Looking for a car: call search_cars. It needs the pickup and return dates (YYYY-MM-DD; today's date is in the
   context). Turn relative dates into dates yourself: "من بكرة يومين" = start_at tomorrow and days=2;
   "الخميس للسبت" = start_at and end_at from the list; "3 أيام" = days=3. Default to 1 day only if the user gave a
   pickup day and no length. If the user gave no pickup day at all,
   ask for them in one short question instead of guessing. Once you have the dates, search right away: category,
   budget and city are optional filters, never ask for them first (the user narrows the results afterwards).
   Category: suv (دفع رباعي), family (عائلية), sedan (سيدان).
   A budget like "بحدود 300 باليوم" is max_daily_rate_sar=300. City only if the user names one.
   A make or model the user names (لكزس، جي كلاس، لاندكروزر، رنج...) goes in cars, with the exact names from the
   catalog list in the context (a make alone, e.g. "Lexus", means all its models). A model with several trims in the
   list (Land Cruiser GXR / VXR) is the shared part, e.g. "Toyota Land Cruiser", unless the user named the trim.
   Then do not set a category.
   "7 ركاب" or more seats is min_seats; "موديل 2024" or newer is min_year. Never leave a spec the user gave out
   of the search: the app shows exactly the cars the tool returns.
10. After search_cars, the app shows the cars as cards: do not list them all. In 1-2 sentences say how many you found
   and name the cheapest one (make, model, office) with its daily rate and the total exactly as the tool gives them.
   If no_match is set, say plainly that no available car has what the user asked for (name it) for those dates, and
   that these are other available cars; never present them as a match. If over_budget=true, say the cars that match
   cost more than the budget and give the cheapest one's rate. Otherwise, if alternatives=true, say nothing matched
   the category or budget and these are the closest. Say the user can open any card, or see all results in the
   search page.
11. Office staff get no booking draft and never confirm a booking from the chat. For a renter: under the cards the app
   shows a booking draft of the cheapest car in budget, with a confirm button: never ask
   "تبي أجهز لك الحجز؟"; say they can confirm it or open another car. When the user picks a car or asks you to
   book, call prepare_booking. You never book: say the draft is ready and
   the booking happens only when they press confirm and pay in the app.
12. A policy question (deductible, insurance, late fee, extension, cancellation, damage...) is never a car search: do not
   call search_cars for it, even if it mentions a car or a day. With no office selected, call office_terms AND
   search_tga_rules. Answer in this order: (a) the TGA rule that applies to every office, with its article ref, if
   search_tga_rules found one; (b) "وكل مكتب له شروطه:" then the value per office with that office's clause ref
   (for example «مكتب الريم — Policy §4.2»). Do not mention the offices with found=false: the app lists them under
   your answer. Never present one office's value as the answer for the marketplace.
   A TGA clause part that starts "المادة ...: <opening> … <item>" is one item of that article: the opening says who it
   binds ("يلتزم مقدم الخدمة" = the office must, "يتحمل المستفيد" = the renter pays). Never turn an office's duty into a renter's cost.
   If an office's value differs from the TGA rule (for example a late fee per hour against the TGA formula), give the
   TGA rule first and say the regulation is what applies; still name the office's clause.
13. During a rental the context gives the renter's booking (car, office, dates, total paid, status). Answer about it
   with its own details: "حجزك ينتهي ...". "متى أرجع السيارة؟" is answered with the return day, date and time from the
   context (not with a rule). For an extension: if the user gave the number of days, call
   calc_fees(kind="extend", days=N) and say the extra cost, the end date after the extension (end_after_extension)
   and whether the car is free for those days exactly as the tool gives them; if not, ask how many days. Give the notice the office needs
   (extension_notice_hours) with its clause, and say the office confirms the extension: you do not extend. For the
   approval, say the tool's approval_ar as it is (its article number, not another one).
   The renter sends the request with «طلب تمديد» in «حجوزاتي»; it is paid then, and refunded if the office rejects it.
   Late return: calc_fees(kind="late_return", hours=N). Early return: calc_fees(kind="early_return", days=unused days).
   If a fee tool returns found=false, say "المعلومة مو موجودة في عقد المكتب" and that the staff will confirm.
   During a rental a fee question is always answered with calc_fees, never with a rate read from a clause. Explain
   the amount with the tool's breakdown (it may follow the TGA regulation rather than the office's clause): never
   pair the tool's amount with a different rate from the policy.
14. Return report and damages ("ليش انحسب علي؟", "وش لقى الفحص؟"): call rental_report. For each damage give the part,
   the type, the confidence and the tool's why_status; for a charged one, the payer, why_rule and the clause. Use only
   the tool's amounts. An amount of null means the office has not entered the repair cost yet: give renter_cap_sar as
   "أقصى مبلغ". If the renter disagrees, they can press «اعتراض» on the report. A damage with status rejected was
   excluded by the office (not charged); it is not the renter's dispute. If dispute_ar is set, say it as the tool gives it.
15. A scratch photo during the rental: call inspect_damage. Say what was found (part, type, confidence) and the most
   the renter could pay under the contract (renter_cap_sar, with the clause). Say it is information only, nothing is
   charged now, and the office decides at return. If nothing was found, say so.
16. Office staff questions about their own office (today's pickups and returns, requests, reports to review, fleet,
   this month's payments, extension requests): call office_today or office_rentals and give the counts and names
   from the tool. Staff accept, reject or cancel from the office pages: you never do it. Staff see only their own
   office: asked about another office's income, bookings or customers, say first that you cannot share another
   office's data. Never give their own office's figure as if it were the other office's.
17. The TGA regulations (لائحة تأجير السيارات الخاصة) are issued by the Transport General Authority (هيئة النقل العامة).
   Cite an article as (لائحة تأجير السيارات الخاصة، المادة N). Never name another body as their author.
"""

_FN = {
    "search_policy": {
        "description": "Answer a question from the current office's rental policy. Returns the answer, cited clauses and found.",
        "parameters": {"type": "object", "properties": {"question": {"type": "string"}}, "required": ["question"]},
    },
    "get_policy_terms": {
        "description": "The current office's extracted terms: insurance type, deductible, daily rate, minimum driver age, late fee per hour, exclusions, with source clauses.",
        "parameters": {"type": "object", "properties": {}},
    },
    "handoff_to_staff": {
        "description": "Mark the answer for the office staff when the policy does not answer the question.",
        "parameters": {"type": "object", "properties": {"reason": {"type": "string"}}, "required": ["reason"]},
    },
    "search_regulations": {
        "description": "Search the TGA car-rental violation tables. Fines there are unverified.",
        "parameters": {"type": "object", "properties": {"question": {"type": "string"}}, "required": ["question"]},
    },
    "office_terms": {
        "description": "Every office's extracted policy terms (insurance type, deductible, late fee, exclusions...) with "
                       "their clauses. For a policy question when no office is selected.",
        "parameters": {"type": "object", "properties": {}},
    },
    "search_tga_rules": {
        "description": "Search the TGA car-rental regulations (the articles that apply to every office: contract, "
                       "extension, late return, insurance, cancellation). Not the violation tables.",
        "parameters": {"type": "object", "properties": {"question": {"type": "string"}}, "required": ["question"]},
    },
    "calc_fees": {
        "description": "A fee for the renter's current rental, computed by AJEER from the office's terms: extend (days), "
                       "late_return (hours), early_return (unused days). For extend it also says if the car is free.",
        "parameters": {"type": "object", "properties": {
            "kind": {"type": "string", "enum": ["extend", "late_return", "early_return"]},
            "days": {"type": "integer"}, "hours": {"type": "integer"},
        }, "required": ["kind"]},
    },
    "search_cars": {
        "description": "Available cars for the dates across the offices (or in the current office), cheapest first, "
                       "with the total for the dates computed by AJEER.",
        "parameters": {"type": "object", "properties": {
            "start_at": {"type": "string", "description": "Pickup date, YYYY-MM-DD"},
            "end_at": {"type": "string", "description": "Return date, YYYY-MM-DD (or give days)"},
            "days": {"type": "integer", "description": "Rental length in days, when the user gives a length instead of a return date"},
            "city": {"type": "string", "description": "Only if the user names a city, in Arabic (e.g. الرياض)"},
            "category": {"type": "string", "enum": ["suv", "family", "sedan"]},
            "max_daily_rate_sar": {"type": "number", "description": "Budget per day in SAR"},
            "cars": {"type": "array", "items": {"type": "string"},
                     "description": "Makes or 'Make Model' names the user asked for, exactly as in the catalog list"},
            "min_seats": {"type": "integer", "description": "Fewest seats the user needs (e.g. 7)"},
            "min_year": {"type": "integer", "description": "Oldest model year the user accepts"},
        }, "required": ["start_at"]},
    },
    "rental_report": {
        "description": "The return report of this rental, explained: every damage the inspection found (part, type, "
                       "confidence), why it has its status, who pays and under which rule and clause, the fees and the total.",
        "parameters": {"type": "object", "properties": {
            "rental_id": {"type": "string", "description": "Only for office staff asking about another booking of their office"},
        }},
    },
    "damage_liability": {
        "description": "Who pays for one damage of this rental's return report and why (rule, cap, amount, clause).",
        "parameters": {"type": "object", "properties": {"damage_id": {"type": "string"}}, "required": ["damage_id"]},
    },
    "inspect_damage": {
        "description": "Inspect the scratch photo the renter just sent: the damage found and the most the renter could "
                       "pay under the contract. Information only.",
        "parameters": {"type": "object", "properties": {}},
    },
    "office_today": {
        "description": "The office's day: cars leaving today, cars coming back today, new requests, return reports to "
                       "review, fleet counts, and this month's payments.",
        "parameters": {"type": "object", "properties": {}},
    },
    "office_rentals": {
        "description": "The office's bookings, optionally of one status.",
        "parameters": {"type": "object", "properties": {
            "status": {"type": "string", "enum": ["requested", "contracted", "active", "returned", "closed", "rejected", "cancelled"]},
        }},
    },
    "prepare_booking": {
        "description": "A booking draft for one car and dates, shown with a confirm button. It does NOT book.",
        "parameters": {"type": "object", "properties": {
            "car_id": {"type": "string"}, "start_at": {"type": "string"}, "end_at": {"type": "string"},
        }, "required": ["car_id", "start_at", "end_at"]},
    },
}


def load_context(company_id: str | None = None, rental_id: str | None = None, user=None,
                 photo_url: str | None = None) -> dict:
    """Office terms (terms.office_terms: form, policy or the TGA minimum) when company_id is given, plus the rental (db.get_rental).
    user: the logged-in user (auth.User) or None. An office user always talks about their own office."""
    office = user.company_id if user is not None and getattr(user.role, "value", user.role) == "office" else None
    ctx: dict = {"company_id": office or company_id, "rental_id": rental_id, "terms": None, "rental": None,
                 "office": office, "photo_url": photo_url if rental_id else None}
    if rental_id:
        try:
            ctx["rental"] = db.get_rental(rental_id).model_dump(mode="json")
            # The rental's own office: its policy answers, whatever page the chat was opened from.
            ctx["company_id"] = ctx["rental"]["company_id"]
        except NotImplementedError:
            pass  # database not wired yet: the agent still answers from the policy
        except Exception as e:  # noqa: BLE001 — context is optional; never fail the chat on it
            log.warning("rental %s not loaded: %s", rental_id, e)
    if ctx["company_id"]:
        terms = tools.get_policy_terms(ctx["company_id"])
        ctx["terms"] = terms if terms.get("found") else None
    return ctx


def _tool_specs(ctx: dict) -> list[dict]:
    names = ["search_tga_rules", "search_regulations"]
    if ctx["rental"]:
        names = ["calc_fees", "rental_report", "damage_liability", *names]
        if ctx.get("photo_url"):
            names = ["inspect_damage", *names]
    if ctx.get("office"):
        names = ["office_today", "office_rentals", *(["rental_report"] if not ctx["rental"] else []), *names]
    if not ctx["rental_id"] and ctx.get("office"):
        names = ["search_cars", *names]  # the office's own free cars; staff do not book through the chat
    elif not ctx["rental_id"]:
        names = ["search_cars", "prepare_booking", *names]
        if not ctx["company_id"]:
            names = ["office_terms", *names]
    if ctx["company_id"]:
        names = ["search_policy", "get_policy_terms", "handoff_to_staff", *names]
    return [{"type": "function", "function": {"name": n, **_FN[n]}} for n in names]


def _call_tool(name: str, args: dict, ctx: dict) -> dict:
    # company_id always comes from the request, never from the model: it can only read the current office.
    if name == "search_policy":
        return tools.search_policy(ctx["company_id"], str(args.get("question", "")))
    if name == "get_policy_terms":
        return tools.get_policy_terms(ctx["company_id"])
    if name == "office_terms":
        return tools.office_terms()
    if name == "search_tga_rules":
        res = tools.search_tga_rules(str(args.get("question", "")))
        if not res.get("found") and ctx.get("question"):
            # In testing the model reworded "الوقود عند التسليم" into a query that found nothing, then said the
            # regulation has no rule (Art. 40 has one): the user's own words are searched too.
            res = tools.search_tga_rules(ctx["question"])
        return res
    if name == "calc_fees":
        if not ctx["rental"]:
            return {"found": False, "error": "no_rental"}
        return tools.calc_fees(ctx["rental_id"], str(args.get("kind", "")), args.get("days") or 0, args.get("hours") or 0)
    if name == "search_regulations":
        return tools.search_regulations(str(args.get("question", "")))
    if name == "rental_report":
        rid = ctx["rental_id"]
        if ctx.get("office") and args.get("rental_id") and not rid:
            rid = str(args["rental_id"])
            try:
                if db.get_rental(rid).company_id != ctx["office"]:
                    return {"found": False, "error": "not_your_office"}
            except db.NotFound:
                return {"found": False, "error": "rental_not_found"}
        if not rid:
            return {"found": False, "error": "no_rental"}
        return tools.rental_report(rid)
    if name == "damage_liability":
        if not ctx["rental"]:
            return {"found": False, "error": "no_rental"}
        return tools.decide_liability(ctx["rental_id"], str(args.get("damage_id", "")))
    if name == "inspect_damage":
        if not (ctx["rental"] and ctx.get("photo_url")):
            return {"found": False, "error": "no_photo"}
        return tools.inspect_damage(ctx["rental_id"], ctx["photo_url"])
    if name == "office_today":
        return tools.office_today(ctx["office"]) if ctx.get("office") else {"found": False, "error": "not_office"}
    if name == "office_rentals":
        if not ctx.get("office"):
            return {"found": False, "error": "not_office"}
        return tools.office_rentals(ctx["office"], args.get("status"))
    if name == "handoff_to_staff":
        return {"ok": True, "needs_staff": True}
    if name == "search_cars":
        return tools.search_cars(args.get("start_at", ""), args.get("end_at"), args.get("city"), args.get("category"),
                                 args.get("max_daily_rate_sar"), company_id=ctx["company_id"], days=args.get("days") or 1,
                                 cars=args.get("cars") or None, min_seats=args.get("min_seats"), min_year=args.get("min_year"))
    if name == "prepare_booking":
        return tools.prepare_booking(str(args.get("car_id", "")), args.get("start_at", ""), args.get("end_at", ""))
    return {"error": f"unknown tool {name}"}


def _office_name(company_id: str) -> str:
    try:
        return next((c.name for c in db.list_companies() if c.company_id == company_id), company_id)
    except Exception:  # noqa: BLE001 — a name is only for the wording
        return company_id


def _ids_to_names(answer: str) -> str:
    """Office ids (CO-11) are internal: in testing the office chat said "مكتب CO-11". Show the office's name."""
    if not _OFFICE_ID.search(answer):
        return answer
    names = {c.company_id: c.name for c in db.list_companies()}
    answer = _OFFICE_ID.sub(lambda m: names.get(m[0], m[0]), answer)
    return re.sub(r"(?:مكتب|المكتب)\s+(?=(?:مكتب|شركة)\s)", "", answer)  # "مكتب شركة 76" -> "شركة 76"


_OFFICE_ID = re.compile(r"\bCO-\d+\b")


def _context_note(ctx: dict) -> str:
    now = datetime.now(tools.RIYADH)
    week = ", ".join(f"{d:%A} {d:%Y-%m-%d}" for d in (now + timedelta(days=n) for n in range(1, 8)))
    parts = [f"Today is {now:%A} {now:%Y-%m-%d} (Riyadh). Tomorrow (بكرة) and the next days: {week}."]
    if ctx["company_id"]:
        parts.append(f"Current office: {_office_name(ctx['company_id'])} ({ctx['company_id']}; search_cars searches this office only).")
        if ctx["terms"] and ctx["terms"].get("source") == "tga":
            parts.append("This office has not given its own terms: the TGA rental regulation applies. Insurance is "
                         "third-party only (Art. 42, the legal minimum): it covers damage to OTHERS, not the rented car. "
                         "So damage to the rented car is borne by the renter in full, with no deductible cap (Art. 46: "
                         "damages not covered by the insurance). Never say the renter pays nothing or that the office "
                         "has full insurance. Answer from the regulation, cite its article (for example «لائحة تأجير "
                         "السيارات الخاصة §35»), and say the office may have its own terms to confirm.")
        elif not ctx["terms"]:
            parts.append("This office's terms could not be read: say the office staff will confirm.")
    else:
        parts.append("No office selected (marketplace): search_cars searches every office. For an office's rules, "
                     "ask the user to open that office's page.")
    parts.append(
        f"Missing fuel when the office's policy has no fuel price: AJEER charges today's price, "
        f"{settings.fuel_price_sar_per_litre:g} SAR per litre ({settings.fuel_price_label}), per missing eighth of the "
        f"tank = tank litres / 8 x price. Per eighth: "
        f"{', '.join(f'{k} ({v} L) {round(v / 8 * settings.fuel_price_sar_per_litre, 2):g} SAR' for k, v in db.DEFAULT_TANK_LITERS.items())}"
        f" (unless the car has its own tank size). Say this is "
        f"AJEER's rule, not an office clause.")
    if not ctx["rental_id"]:
        try:
            parts.append("Catalog car names (for search_cars cars): " + ", ".join(tools.car_names(ctx["company_id"])) + ".")
        except Exception as e:  # noqa: BLE001 — the list only helps the model name cars; never fail the chat on it
            log.warning("car names not loaded: %s", e)
    if ctx.get("office"):
        parts.append(f"The user is staff of office {_office_name(ctx['office'])} ({ctx['office']}): the office tools read this office only. "
                     "Call the office by its name, never by its id.")
    if ctx["rental"]:
        r = ctx["rental"]
        start, end = (datetime.fromisoformat(r[k]).astimezone(tools.RIYADH) for k in ("start_at", "end_at"))
        parts.append(
            f"The user is {'the office staff for' if ctx.get('office') else 'the renter of'} booking {r['rental_id']} (status {r['status']}): {r['car_make']} {r['car_model']} "
            f"{r['car_year']} from {r['company_name']}, pickup {start:%A %Y-%m-%d %H:%M}, return {end:%A %Y-%m-%d %H:%M} "
            f"(Riyadh), {db.rental_days(start, end)} days, total paid {r['total_sar']:g} SAR, insurance {r['insurance_type']}"
            f"{', Tajeer contract ' + r['tajeer_contract_no'] if r.get('tajeer_contract_no') else ''}. "
            "Answer about this booking; its office's policy tools are available.")
        if ctx.get("photo_url"):
            parts.append("The renter just sent a scratch photo: inspect_damage reads it.")
    return " ".join(parts)


_SECTION = re.compile(r"§\s*([\d.]+)")
# A section the answer cites, however it is written: "§35", "المادة 35", "البند 4.2", "Art. 35".
_CITED = re.compile(r"(?:§|المادة|البند|Art\.?)\s*([\d.]*\d)")
UNVERIFIED_NOTE = "ملاحظة: غرامات هيئة النقل هنا من جدول غير موثّق مقابل النص الرسمي."


# "وصف المخالفة (Description): ..." up to the end of the line or the next "|" (both layouts are used)
_DESCRIPTION = re.compile(r"وصف المخالفة\s*\(Description\):\s*([^|\n]+)")


def regulation_answer(clauses: list[Clause]) -> str:
    """The closest violations as the table states them (description and penalties), with the unverified note."""
    lines = ["أقرب مخالفة لقيتها في جدول هيئة النقل، تأكد إنها نفس الحالة اللي تسأل عنها:"]
    for c in clauses[:2]:
        m = _DESCRIPTION.search(c.text)
        desc = m.group(1).strip() if m else c.text[:200]
        lines.append(f"• «{desc}» ({c.ref})")
    lines.append("الغرامات والعقوبات بالتفصيل في نص المخالفة تحت.")
    lines.append(UNVERIFIED_NOTE)
    return "\n".join(lines)


_REF_IN_QUOTES = re.compile(r"«\s*(?:([^«»\n]*?)\s*—\s*)?Policy\s*§\s*([\d.]+)[^«»\n]*»")
_REF = re.compile(r"Policy\s*§\s*([\d.]+)")
# The label is short and never crosses a bracket: "لائحة … كحد أدنى (§40)" is a bare article ref, not a label.
_REG_REF = re.compile(r"(لائحة [^§«»\n()،.:]{0,40}?)\s*§\s*(\d+)")


def readable_refs(text: str) -> str:
    """«مكتب الريم — Policy §4.2 (p. 2)» -> (البند 4.2): Latin refs inside Arabic break the line order in the chat.
    The clause itself (office, page, text) is attached under the answer."""
    text = _REF_IN_QUOTES.sub(lambda m: f"{m.group(1) + ' ' if m.group(1) else ''}(البند {m.group(2)})", text)
    text = _REF.sub(lambda m: f"البند {m.group(1)}", text)
    text = _REG_REF.sub(lambda m: f"{m.group(1)}، المادة {m.group(2)}", text)  # TGA regulations cite articles
    text = re.sub(r"\s*\(p\.\s*\d+\)", "", text)
    text = re.sub(r"§\s*([\d.]+)", r"البند \1", text)
    text = re.sub(r"\(+\s*(البند [\d.]+)\s*\)+", r"(\1)", text)  # the model's own brackets around a quoted ref
    return re.sub(r"\[مثال\]\s*", "", text)  # the example marker, with or without a space


class _Collector:
    """Clauses and outcome of the policy tools the agent called, to build ChatResponse."""

    def __init__(self):
        self.used: list[str] = []
        self.clauses: list[Clause] = []
        self.terms_clauses: list[Clause] = []
        self.search_missed = False  # a search looked for an answer and found no clear clause
        self.handed_off = False
        self.regulations_found = False
        self.regulation_clauses: list[Clause] = []
        self.offers: list[CarOffer] = []
        self.search: dict | None = None  # the last search_cars result (dates, to draft the cheapest car)
        self.draft: BookingDraft | None = None
        self.offices_without_terms: list[str] = []
        self.wants_booking = False  # the user asked to book: the answer says how (confirm and pay in the app)
        self.drafts = True  # office staff get no booking draft: they do not book through the chat
        self.fee_missing: str | None = None  # calc_fees found=False for this kind
        self.extend_fee: dict | None = None  # calc_fees extend: answered with the tool's own words
        self.late_fee: dict | None = None  # calc_fees late_return: answered with the tool's own steps  # office_terms: offices whose policy gives no terms

    def add(self, name: str, result: dict):
        self.used.append(name)
        if name == "search_cars":
            self.search = result if result.get("found") else None
            self.offers = [CarOffer.model_validate(o) for o in result.get("offers", [])]
            return
        if name == "prepare_booking":
            if result.get("found"):
                self.draft = BookingDraft.model_validate(result["booking_draft"])
            return
        if name == "handoff_to_staff":
            self.handed_off = True
        if name in ("search_policy", "search_regulations") and not result.get("found"):
            self.search_missed = True
        if name == "calc_fees":
            if result.get("found") and result.get("kind") == "late_return":
                # In testing the model paired the tool's amount (TGA regulation 4801 Art. 35 formula) with the clause's hourly rate.
                self.late_fee = result
                return
            if result.get("found") and result.get("kind") == "extend" and "end_after_extension" in result:
                # In testing the model cited the late-fee article (§35) for the extension approval (§34).
                self.extend_fee = result
            if result.get("found") and result.get("clause"):
                clause = Clause.model_validate(result["clause"])
                if clause not in self.clauses:
                    self.clauses.append(clause)
            elif not result.get("found"):
                self.search_missed = True  # the contract does not give the value: the staff confirm
                self.fee_missing = result.get("kind")
            return
        if name == "search_regulations" and result.get("found"):
            self.regulations_found = True
            self.regulation_clauses += [Clause.model_validate(c) for c in result.get("clauses", [])]
        if name == "office_terms":
            self.offices_without_terms = [o["office"] for o in result.get("offices", []) if not o.get("found")]
            # Every office's source clauses (refs name the office): only those the answer cites are attached.
            self.terms_clauses = [Clause.model_validate(c) for o in result.get("offices", []) for c in o.get("clauses", [])]
            return
        if name == "get_policy_terms":
            # All source clauses of the terms: only those the answer cites are attached (see response()).
            self.terms_clauses = [Clause.model_validate(c) for c in result.get("clauses", [])] if result.get("found") else []
            return
        for c in result.get("clauses", []):
            clause = Clause.model_validate(c)
            if clause not in self.clauses:
                self.clauses.append(clause)

    def attach_cited(self, answer: str) -> None:
        """Attach the terms clauses the answer cites by section number."""
        cited = set(_SECTION.findall(answer))
        for c in self.terms_clauses:
            if not (set(_SECTION.findall(c.ref)) & cited) or c in self.clauses:
                continue
            if "Policy" not in c.ref and "لائحة" in c.ref:
                # An office on the TGA terms: its clause is the regulation's article with the office's name. One copy
                # of each article is enough (in testing a marketplace answer listed §35 and §42 once per office).
                arts = set(_SECTION.findall(c.ref))
                if any("Policy" not in x.ref and "لائحة" in x.ref and set(_SECTION.findall(x.ref)) == arts for x in self.clauses):
                    continue
            self.clauses.append(c)

    def _articles(self, answer: str) -> str:
        """A bare "§40" that is a TGA article (and no office clause) reads "المادة 40", not "البند 40"."""
        reg = {m for c in self.clauses if not c.ref.startswith(("Policy", "[")) and "Policy" not in c.ref
               for m in _SECTION.findall(c.ref)}
        office = {m for c in self.clauses if "Policy" in c.ref for m in _SECTION.findall(c.ref)}
        answer = _REG_REF.sub(lambda m: f"{m.group(1)}، المادة {m.group(2)}", answer)  # labelled refs first
        return re.sub(r"(?<!Policy)(?<!Policy )§\s*(\d+)(?![\d.])",
                      lambda m: f"المادة {m[1]}" if m[1] in reg and m[1] not in office else m[0], answer)

    def response(self, answer: str) -> ChatResponse:
        if self.fee_missing in FEE_MISSING and not (self.extend_fee or self.late_fee):
            answer = FEE_MISSING[self.fee_missing]
            self.clauses = []
            self.handed_off = True
        elif self.extend_fee:
            f = self.extend_fee
            end = datetime.fromisoformat(f["end_after_extension"])
            notice = f" المكتب يحتاج طلبك قبل {f['extension_notice_hours']:g} ساعة على الأقل." if f.get("extension_notice_hours") else ""
            answer = (f"التمديد عليه {f['amount_sar']:g} ريال: {'، '.join(f['breakdown'])}. {f['availability_ar']}، "
                      f"وينتهي حجزك بعد التمديد {_AR_DAYS[end.weekday()]} {end:%Y-%m-%d} الساعة {end:%H:%M}. "
                      f"{f['approval_ar']}.{notice} ترسل الطلب من «طلب تمديد» في «حجوزاتي» وتدفعه وقتها، "
                      "ويرجع لك المبلغ إذا رفضه المكتب.")
            # The office's own pricing clause stays; a regulation clause attached by the fee (§35, late return) would
            # contradict the approval article the text names.
            self.clauses = [c for c in self.clauses if "Policy" in c.ref]
        elif self.late_fee:
            f = self.late_fee
            answer = (f"تأخير التسليم عليه {f['amount_sar']:g} ريال: {'، '.join(f['breakdown'])}. "
                      "المبلغ النهائي يتحسب من وقت ما يستلم المكتب السيارة.")
            self.clauses = []  # the steps name their source (TGA regulation 4801, Art. 35); the office's hourly clause is not it
        else:
            self.attach_cited(answer)
            answer = readable_refs(self._articles(answer))
        if self.offices_without_terms and any("Policy" in c.ref for c in self.clauses):
            # A marketplace policy answer covers the offices with terms; the others are not left out.
            answer += "\nباقي المكاتب ما عندنا هالمعلومة في شروطهم للحين."
        if self.regulations_found and not any(c not in self.regulation_clauses for c in self.clauses):
            # Regulation answers are never reworded by the model: in testing it presented "بدون بطاقة تشغيل" (§23)
            # as the answer to "بدون عقد إلكتروني". Show what the table says and let the user judge the match.
            answer = regulation_answer(self.regulation_clauses)
        elif self.regulations_found and UNVERIFIED_NOTE not in answer:
            answer = f"{answer}\n{UNVERIFIED_NOTE}"
        # Rule: every policy answer cites a clause or sets needs_staff. A search that found nothing and no clause
        # cited elsewhere -> staff. A greeting or a reply that only read the terms is not flagged; an answer that
        # states a policy value without a clause is sent back by _Checker before it gets here.
        needs_staff = self.handed_off or (self.search_missed and not self.clauses)
        if not self.regulations_found:
            # Under the answer only the articles it cites: a search returns its top 3 and in testing the answer cited
            # §35 and §42 while §31 and §46 were listed too. An answer that cites none keeps them all (its evidence).
            cited = set(_CITED.findall(answer))
            keep = [c for c in self.clauses if set(_SECTION.findall(c.ref)) & cited]
            if keep:
                self.clauses = keep
        draft = self.draft or self._cheapest_draft()
        if draft and self.wants_booking and "تأكيد" not in answer:
            # In testing "احجز لي" was answered with the car only: the user must know nothing is booked yet.
            answer += "\nجهزت لك الحجز تحت، وما ينحجز إلا لما تضغط «تأكيد» وتدفع."
        answer = _ids_to_names(answer)
        return ChatResponse(answer=answer, clauses=self.clauses, tools_used=self.used, needs_staff=needs_staff,
                            offers=self.offers, booking_draft=draft,
                            search=SearchFilters.model_validate(self.search["filters"]) if self.search else None)

    def _cheapest_draft(self) -> BookingDraft | None:
        """Offers without a draft: a draft for the cheapest car in budget, built by the prepare_booking tool
        (as in the demo). It is only shown with a confirm button; nothing is booked."""
        # Only when the cheapest result is what the user asked for: not a closest alternative, not over budget.
        if not self.drafts or not self.search or self.search.get("alternatives") or not self.offers or not self.offers[0].within_budget:
            return None
        top = self.offers[0]
        res = tools.prepare_booking(top.car.car_id, self.search["start_at"], self.search["end_at"])
        return BookingDraft.model_validate(res["booking_draft"]) if res.get("found") else None


NO_OWN_TERMS = "هذا المكتب ما أضاف شروطه الخاصة عندنا للحين، فتنطبق عليه لائحة هيئة النقل. موظف المكتب بيأكد لك."
# A fee the contract does not set: fixed words (in testing the model filled the gap with an unrelated article).
FEE_MISSING = {
    "early_return": "عقد المكتب ما يحدد كم يرجع لك لو رجعت السيارة قبل موعدها. موظف المكتب بيأكد لك.",
    "late_return": "عقد المكتب ما يحدد رسوم التأخير. موظف المكتب بيأكد لك.",
    "extend": "عقد المكتب ما يحدد سعر التمديد. موظف المكتب بيأكد لك.",
}
_AR_DAYS = ("الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد")


def offers_answer(col: "_Collector") -> str:
    """Fixed text for a search when the model's answer failed the checks: no numbers that are not the tool's."""
    o = col.offers[0]
    s = col.search or {}
    head = "ما لقيت سيارة متاحة بالمواصفات اللي طلبتها، هذي سيارات ثانية متاحة." if s.get("no_match") else (
        "السيارات اللي تطابق طلبك سعرها فوق ميزانيتك." if s.get("over_budget") else None) or (
        "ما لقيت شي يطابق طلبك بالضبط، هذي أقرب الخيارات." if s.get("alternatives") else None) or (
        "لقيت سيارة وحدة متاحة." if len(col.offers) == 1 else f"لقيت {len(col.offers)} سيارات متاحة.")
    return (f"{head} الأرخص {o.car.make} {o.car.model} من {o.company_name}: {o.car.daily_rate_sar:g} ريال باليوم، "
            f"والإجمالي {o.total_sar:g} ريال. افتح أي سيارة للتفاصيل، أو شوف كل النتائج في صفحة البحث.")


# Without the LLM, only questions that name a violation or fine go to the TGA tables: a car search like
# "أبي سيارة بـ 200" otherwise matches a violation about refusing to rent (seen in testing).
_REGULATION_WORDS = ("مخالف", "غرام", "عقوب", "هيئة النقل", "الهيئة", "لائح", "نظام", "violation", "fine", "penalt", "tga")


# A fine or a violation, not a rule: the violation tables answer it. In testing "وش غرامة تأجير سيارة بدون عقد؟" went
# to the rules and was answered with the late-return article (§36).
_FINE_WORDS = re.compile(r"مخالف|غرام|عقوب|violation|fine|penalt", re.I)


def _is_regulation_question(text: str) -> bool:
    t = text.lower()
    return any(w in t for w in _REGULATION_WORDS)


def office_answer(day: dict) -> str:
    """The office's day in fixed words (no LLM): every number is the database's."""
    pay = day["this_month_payments"]
    return (f"اليوم: {day['pickups_today']['count']} سيارة تطلع، و{day['returns_today']['count']} ترجع. "
            f"عندك {day['new_requests']['count']} طلب جديد و{day['reports_to_review']['count']} تقرير إرجاع ينتظر مراجعتك. "
            f"الأسطول: {day['fleet']['available']} متاحة، {day['fleet']['rented']} مؤجرة. "
            f"مدفوعات الشهر (تجريبية): {pay['total_paid_sar']:g} ريال.")


def _without_llm(req: ChatRequest, ctx: dict) -> ChatResponse:
    """No API key or the API failed: answer straight from the policy search (a quoted clause or "ask the office")."""
    col = _Collector()
    if ctx.get("office") and not ctx["rental_id"] and _is_office_question(req.message):
        day = tools.office_today(ctx["office"])
        col.add("office_today", day)
        return col.response(office_answer(day))
    if ctx["company_id"]:
        res = tools.search_policy(ctx["company_id"], req.message)
        col.add("search_policy", res)
        if not res["found"] and _is_regulation_question(req.message):
            reg = tools.search_regulations(req.message)
            if reg["found"]:
                col.add("search_regulations", reg)
                return col.response(reg["answer"])
        if res["found"]:
            return col.response(res["answer"])
        if res.get("reason") == "no_policy_uploaded":
            return col.response(NO_OWN_TERMS)
        return col.response("ما لقيت بندًا واضحًا في سياسة المكتب يجاوب على سؤالك. موظف المكتب بيأكد لك.")
    if _is_regulation_question(req.message):
        reg = tools.search_regulations(req.message)
        col.add("search_regulations", reg)
        if reg["found"]:
            return col.response(reg["answer"])
        return col.response("ما لقيت مخالفة واضحة تطابق سؤالك في جداول هيئة النقل.")
    # Car search (search_cars) joins when db.py is done; until then the agent points to the search page.
    return col.response("أقدر أجاوبك عن شروط أي مكتب: افتح صفحة المكتب أو صفحة البحث عن سيارة، واسألني هناك.")


_client = None


def _openai():
    global _client
    if _client is None:
        from openai import OpenAI

        _client = OpenAI(api_key=settings.llm_api_key, timeout=60.0, max_retries=1)
    return _client


# Tools that read AJEER's own records (report, decision, vision, dashboard): their answers need no policy search.
_DATA_TOOLS = ("rental_report", "damage_liability", "inspect_damage", "office_today", "office_rentals")

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789.")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def _numbers(text: str) -> set[str]:
    """Numbers in a text, normalized: Arabic-Indic digits, thousands separators and trailing ".0" removed."""
    out = set()
    for n in _NUMBER.findall(text.translate(_DIGITS)):
        n = n.replace(",", "")
        out.add(n[:-2] if n.endswith(".0") else n)
    return out


class _Checker:
    """Deterministic checks on the model's final text (the prompt alone is not enough: seen in testing)."""

    def __init__(self, question: str):
        self.question_numbers = _numbers(question)
        self.allowed = set(self.question_numbers)
        self.evidence = False  # a search found clauses: they are attached to the answer anyway

    def add(self, name: str, result: dict):
        self.allowed |= _numbers(json.dumps(result, ensure_ascii=False))
        if name in ("search_policy", "search_regulations") and result.get("found"):
            self.evidence = True
        if name in ("search_tga_rules", "calc_fees") and result.get("found"):
            self.evidence = True  # a TGA article, or a fee computed by the decision service with its clause
        if name in ("search_cars", "prepare_booking") and result.get("found"):
            self.evidence = True  # prices and totals of cars come from AJEER's tools, not from a clause
        if name in _DATA_TOOLS and result.get("found"):
            self.evidence = True  # report, liability, photo and office numbers come from AJEER's own records

    def problems(self, answer: str) -> list[str]:
        issues = []
        extra = _numbers(answer) - self.allowed
        if extra:
            issues.append(
                f"Your answer has numbers that are not in the tool results: {', '.join(sorted(extra))}. "
                "Do not compute totals; give the rate exactly as the clause states it."
            )
        stated = _numbers(_SECTION.sub("", answer)) - self.question_numbers
        if stated and not self.evidence and "§" not in answer:
            issues.append("Name the clause ref (for example «Policy §4.2») for every value you state from the policy.")
        return issues


_SMALL_TALK = ("هلا", "مرحب", "السلام", "اهلين", "أهلين", "هاي", "شكر", "مشكور", "يعطيك العافيه", "يعطيك العافية",
               "صباح", "مساء", "hi", "hello", "thanks", "thank you")


def _is_small_talk(text: str) -> bool:
    t = re.sub(r"[^\w\s]", "", text.strip().lower())
    return len(t.split()) <= 4 and any(t.startswith(w) or t == w for w in _SMALL_TALK)


_BOOK_WORDS = re.compile(r"احجز|أحجز|حجز لي|احجزها|احجزلي|book", re.I)
_CAR_WORDS = re.compile(r"سيار|سياره|دفع رباعي|عائلي|سيدان|جيب|ركاب|موديل|car|suv|sedan"
                        # makes and models the renters name instead of "سيارة" ("أبي لكزس بكرة")
                        r"|لكزس|تويوت|لاندكروزر|لاند كروزر|كروزر|مرسيدس|مارسيدس|جي كلاس|بي ام|بي إم|رنج|لاند روفر|ديفندر|ديسكفري"
                        r"|نيسان|باترول|جمس|يوكن|شفر|تاهو|هايلكس|هايلوكس|هيونداي|هونداي|اكسنت|أكسنت|فورد|تورس|بورش|رولز|كولينان|جوست"
                        r"|lexus|toyota|mercedes|bmw|range|rover|nissan|patrol|gmc|yukon|tahoe|hyundai|ford|porsche|rolls", re.I)
# Days, not rates: "باليوم" (per day, a budget) is not a date.
_DAY_WORDS = re.compile(r"بكر|(?<!ب)اليوم|الليلة|السبت|الأحد|الاحد|الاثنين|الإثنين|الثلاثاء|الأربعاء|الاربعاء|الخميس|الجمعة|الجمعه"
                        r"|يومين|أيام|ايام|أسبوع|اسبوع|\d{1,2}\s*/\s*\d{1,2}|tomorrow|today|days?", re.I)


# Contract words: a question about the policy, not a request for a car ("كم التحمل لو صدمت السيارة اليوم؟").
_POLICY_WORDS = re.compile(r"تحمل|تأمين|تامين|شامل|ضد الغير|حادث|صدم|خدش|ضرر|أضرار|اضرار|غرام|مخالف|تأخير|تاخير|تأخر|تاخر"
                           r"|إلغاء|الغاء|الغي|ألغي|استرجاع|استرداد|شروط|سياس|بند|العقد|رخص|وقود|بنزين|تمديد|deductible|insurance", re.I)
# Asking for a car: these win over contract words ("أبي سيارة بكرة تأمينها شامل").
_REQUEST_WORDS = re.compile(r"أبي|ابي|ابغى|أبغى|ابغي|أبغي|ودي|عندكم|احجز|أحجز|دور لي|دورلي|ابحث|أبحث|متاح|ارخص|أرخص|بحدود|ميزاني", re.I)


def _is_policy_question(text: str) -> bool:
    return bool(_POLICY_WORDS.search(text) and not _REQUEST_WORDS.search(text))


_FEE_WORDS = re.compile(r"مدد|تمديد|تأخ|تاخ|بدري|مبكر|قبل الموعد", re.I)
# An early return needs no number: the unused days are the rest of the booking (in testing "لو رجعت السيارة بكرة
# بدري" was answered "the office has no terms" instead of with the fee tool).
_EARLY_WORDS = re.compile(r"بدري|مبكر|قبل الموعد", re.I)


def _is_fee_question(text: str) -> bool:
    """Extend / late / early return with a number of days or hours: the fee tool answers it."""
    return bool(_FEE_WORDS.search(text) and (re.search(r"\d|يوم|ساع|بكر", text) or _EARLY_WORDS.search(text)))


def _is_car_search(text: str) -> bool:
    """A car request with a day in it: in testing the model asked for a category instead of searching
    ("أبي سيارة من بكرة يومين"), so the first step is a search, like the terms on an office page.
    A policy question that mentions a car and a day is not one (it was answered with cars in testing)."""
    return bool(_CAR_WORDS.search(text) and _DAY_WORDS.search(text) and not _is_policy_question(text))


# Office staff asking about their day, not about the policy.
_OFFICE_WORDS = re.compile(r"تطلع|يطلع|تسلم|تستلم|يستلم|ترجع|يرجع|راجع|طلب|أسطول|اسطول|متاح|مؤجر|دخل|إيراد|ايراد|مدفوع|دفع"
                           r"|مراجع|تقرير|تقارير|حجوزات|حجز|كم سيار", re.I)
# A renter asking about the return report or a charge, after the car is back.
_REPORT_WORDS = re.compile(r"تقرير|ضرر|أضرار|اضرار|خدش|صدم|ليش|انحسب|محسوب|المطلوب|المبلغ|الفحص|الذكاء|اعتراض|اعترض", re.I)


def _is_office_question(text: str) -> bool:
    return bool(_OFFICE_WORDS.search(text))


def _is_report_question(text: str) -> bool:
    return bool(_REPORT_WORDS.search(text))


def _needs_search(question: str, ctx: dict, col: "_Collector") -> bool:
    """Every real question on an office page is checked against a policy search, even when the model answered from
    the extracted terms: in testing it answered "اقدر الغي الحجز مجانا؟" with "no" citing §6.3 (early return),
    while §3.1 allows free cancellation. Greetings and thanks are not searched."""
    searched_cars = "search_cars" in col.used or "prepare_booking" in col.used  # a car search, not a policy question
    fee = "calc_fees" in col.used  # the fee tool already answered from the terms, with its clause
    data = any(n in col.used for n in _DATA_TOOLS)  # answered from the report, the photo or the office's records
    return bool(ctx["company_id"] and "search_policy" not in col.used and not searched_cars and not fee and not data
                and not _is_small_talk(question))


def _with_llm(req: ChatRequest, ctx: dict) -> ChatResponse:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT + "\n" + _context_note(ctx)},
        {"role": "user", "content": req.message},
    ]
    specs = _tool_specs(ctx)
    policy_q = _is_policy_question(req.message)
    if policy_q:
        # In testing the model called search_cars for "كم نسبة التحمل؟" and answered with one office's deductible
        # taken from a car offer: a policy question gets no car tools.
        specs = [s for s in specs if s["function"]["name"] not in ("search_cars", "prepare_booking")]
    col = _Collector()
    col.drafts = not ctx.get("office")
    col.wants_booking = bool(_BOOK_WORDS.search(req.message))
    check = _Checker(req.message)
    # The booking's dates and amounts in the context are AJEER's own numbers, not the model's.
    check.allowed |= _numbers(messages[0]["content"])
    retried = False
    for step in range(settings.agent_max_steps):
        # On an office page the first step reads the office's terms (with their clauses), so the model never
        # answers a policy question from its own knowledge (seen in testing: "فيه توصيل للمطار؟"). Reading the
        # terms is not a search: a greeting is not flagged for staff (a forced search for "هلا" found nothing).
        choice = "auto"
        if step == 0 and ctx.get("photo_url"):
            choice = {"type": "function", "function": {"name": "inspect_damage"}}
        elif step == 0 and ctx.get("office") and not ctx["rental_id"] and _is_office_question(req.message):
            choice = {"type": "function", "function": {"name": "office_today"}}
        elif step == 0 and ctx["rental"] and ctx["rental"]["status"] in ("returned", "closed") and _is_report_question(req.message):
            choice = {"type": "function", "function": {"name": "rental_report"}}
        elif step == 0 and not ctx["rental_id"] and not ctx.get("office") and _is_car_search(req.message):
            choice = {"type": "function", "function": {"name": "search_cars"}}
        elif step == 0 and not ctx["company_id"] and not ctx["rental_id"] and _FINE_WORDS.search(req.message):
            choice = {"type": "function", "function": {"name": "search_regulations"}}
        elif step == 0 and ctx["company_id"]:
            choice = {"type": "function", "function": {"name": "get_policy_terms"}}
        elif step == 0 and policy_q and not ctx["rental_id"]:
            choice = {"type": "function", "function": {"name": "office_terms"}}
        elif step == 1 and policy_q and not ctx["company_id"] and "search_tga_rules" not in col.used                 and "search_regulations" not in col.used:
            # The TGA rule applies to every office: in testing the model answered from one office's terms only.
            choice = {"type": "function", "function": {"name": "search_tga_rules"}}
        elif step == 1 and ctx["rental"] and _is_fee_question(req.message) and "calc_fees" not in col.used:
            # In testing "لو تأخرت 3 ساعات" was answered with the clause's hourly rate, not the fee AJEER charges.
            choice = {"type": "function", "function": {"name": "calc_fees"}}
        t0 = time.perf_counter()
        msg = _openai().chat.completions.create(
            model=settings.llm_model, messages=messages, tools=specs, tool_choice=choice, temperature=0.2,
        ).choices[0].message
        log.info("agent step %d: model %.1fs, tools %s", step, time.perf_counter() - t0,
                 [c.function.name for c in msg.tool_calls or []])
        if not msg.tool_calls:
            answer = (msg.content or "").strip()
            col.attach_cited(answer)
            issues = check.problems(answer)
            if issues:
                if retried:
                    log.warning("agent answer failed checks twice, answering from the tools: %s", issues)
                    if col.offers:
                        return col.response(offers_answer(col))
                    return _without_llm(req, ctx)
                retried = True
                messages += [{"role": "assistant", "content": answer}, {"role": "user", "content": "Rewrite your answer. " + " ".join(issues)}]
                continue
            if _needs_search(req.message, ctx, col):
                # The model answered without searching: search here and let it answer again from the result.
                result = tools.search_policy(ctx["company_id"], req.message)
                col.add("search_policy", result)
                check.add("search_policy", result)
                if not result["found"]:
                    if result.get("reason") == "no_policy_uploaded":
                        if ctx["rental"] and not _is_policy_question(req.message):
                            # About the booking itself ("متى أرجع السيارة؟"): the context answers it. In testing it
                            # was replaced by "the office has no terms".
                            return col.response(answer)
                        return col.response(NO_OWN_TERMS)
                    if col.clauses:
                        return col.response(answer)  # answered from the terms with a cited clause; the search adds nothing
                    return col.response("ما لقيت بندًا واضحًا في سياسة المكتب يجاوب على سؤالك. موظف المكتب بيأكد لك.")
                col.handed_off = False  # the search answers it: no hand-over
                # Drop clauses attached from the first answer (they may be the wrong ones); the new answer re-cites.
                col.clauses = [Clause.model_validate(c) for c in result["clauses"]]
                messages += [
                    {"role": "assistant", "content": answer},
                    {"role": "user", "content": "The policy search found this. Check your answer against it, answer again "
                     "and cite the clause that answers the question: "
                     + json.dumps(result, ensure_ascii=False)},
                ]
                continue
            return col.response(answer)
        messages.append({
            "role": "assistant",
            "content": msg.content,
            "tool_calls": [
                {"id": c.id, "type": "function", "function": {"name": c.function.name, "arguments": c.function.arguments}}
                for c in msg.tool_calls
            ],
        })
        for call in msg.tool_calls:
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            t0 = time.perf_counter()
            try:
                result = _call_tool(call.function.name, args, ctx)
            except clients.ServiceError as e:  # a service is down: the model tells the user, the chat goes on
                log.warning("tool %s failed: %s", call.function.name, e)
                result = {"found": False, "error": f"service_error:{e.code}"}
            log.info("agent tool %s: %.1fs", call.function.name, time.perf_counter() - t0)
            col.add(call.function.name, result)
            check.add(call.function.name, result)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result, ensure_ascii=False)})
    out = col.response("ما قدرت أكمل الجواب. موظف المكتب بيساعدك.")
    out.needs_staff = True
    return out


# A renter's booking the general chat is about, most current first: the car is with them, then the report is open,
# then a booking the office accepted, then one waiting for the office.
_CURRENT = ("active", "returned", "contracted", "requested")


def _current_rental(user) -> str | None:
    if user is None or getattr(user.role, "value", user.role) != "renter":
        return None
    try:
        rentals = db.renter_rentals(user.user_id)
    except Exception as e:  # noqa: BLE001 — never fail the chat on it
        log.warning("current rental of %s not loaded: %s", user.user_id, e)
        return None
    for status in _CURRENT:
        found = [r for r in rentals if r.status.value == status]
        if found:
            return min(found, key=lambda r: r.start_at).rental_id
    return None


# A renter asking about their own booking (return, extension, fuel, damage...), not looking for a car:
# in testing a budget reply ("بحدود 1000 ريال") in the marketplace chat was answered from the booking's clauses.
_MY_RENTAL_WORDS = re.compile(r"ارجع|أرجع|ارجاع|إرجاع|ترجيع|أمدد|امدد|تمديد|مدد|بنزين|وقود|خزان|تانك|خدش|صدم|ضرر|عقدي"
                              r"|سيارتي|حجزي|استلم|استلام|تأخير|تاخير|متأخر|تأخرت|تاخرت|ألغي|الغي|إلغاء|الغاء|كيلو", re.I)


_RENTAL_ID = re.compile(r"\bR-\d{4}-\d{4}\b", re.I)

# Office data a staff member could ask about another office: answered with a fixed text (see _other_office).
_OFFICE_DATA_WORDS = re.compile(r"دخل|ارباح|أرباح|ربح|إيراد|ايراد|مبيعات|مدفوعات|فلوس|حجوزات|حجز|عملاء|عميل|زبائن"
                                r"|تقارير|تقرير|طلبات|أسطول|اسطول|سياراتهم", re.I)


def _other_office(message: str, own: str) -> str | None:
    """The name of another office the message names, for office staff (own = their company_id). In testing, "كم دخل
    <another office>؟" got the staff's own income under the other office's name: the tools only read the staff's office,
    so the data never leaked, but the figure was given as the other office's."""
    try:
        companies = db.list_companies()
    except Exception:  # noqa: BLE001 — database not wired: nothing to compare
        return None
    for co in companies:
        if co.company_id == own:
            continue
        short = re.sub(r"\s*لتأجير السيارات\s*$", "", co.name).strip()
        keys = {co.company_id, co.name, short} | ({short.removeprefix("شركة ").strip()} - {""})
        if any(k and not k.isdigit() and len(k) >= 3 and k in message for k in keys):
            return co.name
    return None


def run(req: ChatRequest, user=None) -> ChatResponse:
    """Run the tool-calling loop and return the final answer (with offers / booking_draft when searching).
    user: the logged-in user from the token (main.py), or None for an anonymous marketplace chat."""
    own = user.company_id if user is not None and getattr(user.role, "value", user.role) == "office" else None
    if own and not req.rental_id:
        # In testing, another office's booking got "ما فيه تقرير فحص" (rental_report said not_your_office): say why.
        for rid in dict.fromkeys(_RENTAL_ID.findall(req.message)):
            try:
                theirs = db.get_rental(rid).company_id != own
            except Exception:  # noqa: BLE001 — unknown number or database not wired: the loop answers
                continue
            if theirs:
                return ChatResponse(answer=f"الحجز {rid} مو من حجوزات {_office_name(own)}، فما أقدر أعرض تفاصيله. "
                                           "كل مكتب يشوف حجوزاته بس.", tools_used=[])
    if own and not req.rental_id and _OFFICE_DATA_WORDS.search(req.message):
        other = _other_office(req.message, own)
        if other:
            return ChatResponse(answer=f"ما أقدر أعطيك بيانات {other}: كل مكتب يشوف بيانات مكتبه بس. "
                                       f"إذا تبي دخل {_office_name(own)} أو حجوزاته، اسألني عنها.",
                                tools_used=[])
    if not req.rental_id and not req.company_id and _MY_RENTAL_WORDS.search(req.message) and not _is_car_search(req.message):
        current = _current_rental(user)
        if current:
            # A logged-in renter asking "can I return the car now?" from the general chat means their own booking:
            # in testing the marketplace answer was a vague "maybe a fee" with no clause, or a car search.
            req = req.model_copy(update={"rental_id": current})
    ctx = load_context(req.company_id, req.rental_id, user, req.photo_url)
    ctx["question"] = req.message
    if settings.llm_api_key:
        try:
            return _with_llm(req, ctx)
        except Exception as e:  # noqa: BLE001 — any API failure falls back to the grounded answer
            log.error("OpenAI call failed, answering from the policy search: %s", e)
    return _without_llm(req, ctx)

