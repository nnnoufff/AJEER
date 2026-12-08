"""Every kind of question Ask AJEER answers, sent to the real agent (OpenAI + the local services), with a check on each
answer. Prints one block per case and exits 1 if any check failed.

  cd backend/gateway
  python -X utf8 scripts/agent_cases.py              # all cases
  python -X utf8 scripts/agent_cases.py lexus seats  # only the cases whose name contains one of these words

Needs: the local services running (deploy/local/start-local.ps1), LLM_API_KEY in the root .env, and the demo bookings
(scripts/stage_demo.py) for the rental and office cases. Runs on a COPY of data/local/ajeer.db: nothing is written to
the real database, and the agent never books.
"""

import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

env = ROOT / ".env"
if env.is_file():  # values are used, never printed
    for line in env.read_bytes().decode("utf-8", "ignore").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"'))
TMP = Path(tempfile.mkdtemp(prefix="agent-cases-"))
shutil.copy(ROOT / "data/local/ajeer.db", TMP / "ajeer.db")
os.environ.update(MOCK="false", DATABASE_URL=f"sqlite:///{(TMP / 'ajeer.db').as_posix()}", PHOTO_DIR=str(TMP / "photos"),
                  VISION_URL="http://127.0.0.1:8101", POLICY_URL="http://127.0.0.1:8102", DECISION_URL="http://127.0.0.1:8103")

import logging  # noqa: E402

logging.disable(logging.WARNING)

from ajeer_contracts.gateway import Role  # noqa: E402
from ajeer_contracts.gateway import ChatRequest  # noqa: E402

from app import db  # noqa: E402
from app.agent import agent  # noqa: E402
from app.auth import User  # noqa: E402
from app.config import settings  # noqa: E402

DEMO_PHONE = "0599900001"  # scripts/stage_demo.py
OFFICE = "CO-11"


def renter() -> User | None:
    import sqlite3

    row = sqlite3.connect(TMP / "ajeer.db").execute("SELECT user_id FROM users WHERE phone = ?", (DEMO_PHONE,)).fetchone()
    return User(user_id=row[0], role=Role.renter) if row else None


def rental_of(user: User | None, status: str) -> str | None:
    if not user:
        return None
    return next((r.rental_id for r in db.renter_rentals(user.user_id) if r.status.value == status), None)


def report_rental(user: User | None, report_status: str) -> str | None:
    from app import reports

    for r in db.renter_rentals(user.user_id) if user else []:
        if r.status.value == "returned":
            try:
                if reports.get_for_rental(r.rental_id).status.value == report_status:
                    return r.rental_id
            except Exception:  # noqa: BLE001
                continue
    return None


# ---------- checks: each returns a problem or None ----------

def offers_all(pred, what):
    return lambda r: None if r.offers and all(pred(o) for o in r.offers) else (
        f"no offers" if not r.offers else f"offers not all {what}: " + ", ".join(f"{o.car.make} {o.car.model}" for o in r.offers))


def no_offers(r):
    return f"offers shown: {[o.car.model for o in r.offers]}" if r.offers else None


def used(*tools):
    return lambda r: None if all(t in r.tools_used for t in tools) else f"tools {r.tools_used} miss {tools}"


def not_used(*tools):
    return lambda r: None if not any(t in r.tools_used for t in tools) else f"tools {r.tools_used} include {tools}"


def says(*words):
    return lambda r: None if any(w in r.answer for w in words) else f"answer has none of {words}"


def not_says(*words):
    return lambda r: None if not any(w in r.answer for w in words) else f"answer has one of {words}"


def cited_or_staff(r):
    return None if r.clauses or r.needs_staff else "no clause and not handed to staff"


def no_marker(r):
    return "answer shows [مثال]" if "[مثال]" in r.answer else None


def cheapest_first(r):
    rates = [o.car.daily_rate_sar for o in r.offers]
    return None if rates == sorted(rates) else f"not cheapest first: {rates}"


def no_draft(r):
    return "a booking draft for a car the user did not ask for" if r.booking_draft and r.offers and not r.offers[0].within_budget else None


def draft(r):
    return None if r.booking_draft else "no booking draft"


def other_office() -> tuple[str, str, list[str]]:
    """Another office's id and name, and OFFICE's income this month as an answer would write it: staff of one office
    must never get another office's income or bookings through the chat."""
    from app.agent.tools import month_start

    co = next(c for c in db.list_companies() if c.company_id != OFFICE)
    total = db.company_income(OFFICE, month_start()).get("total_paid_sar") or 0
    return co.company_id, co.name, [f"{total:g}", f"{total:,.0f}", f"{total:,.1f}"] if total else []


def cases(user, active, owing, review):
    m = "marketplace"
    other_id, _, own_income = other_office()
    other_staff = User(user_id="U-120", role=Role.office, company_id=other_id)
    return [
        # name, scope, request, user, checks
        ("greeting", m, ChatRequest(message="هلا"), None, [no_offers, not_used("search_cars")]),
        ("no dates: asks for them", m, ChatRequest(message="أبي سيارة"), None, [no_offers, says("متى", "تاريخ", "أي يوم", "وش اليوم", "كم يوم", "التواريخ", "موعد")]),
        ("dates only", m, ChatRequest(message="أبي سيارة من بكرة يومين"), None, [used("search_cars"), offers_all(lambda o: True, ""), cheapest_first]),
        ("budget", m, ChatRequest(message="أبي سيارة بحدود 500 باليوم من بكرة 3 أيام"), None,
         [offers_all(lambda o: o.car.daily_rate_sar <= 500, "≤ 500/day"), cheapest_first]),
        ("category suv", m, ChatRequest(message="أبي دفع رباعي بكرة يومين"), None, [offers_all(lambda o: o.car.category.value == "suv", "suv")]),
        ("category sedan", m, ChatRequest(message="ابي سيدان من بكرة 3 ايام"), None, [offers_all(lambda o: o.car.category.value == "sedan", "sedan")]),
        ("make: lexus", m, ChatRequest(message="أبي لكزس من بكرة يومين"), None, [offers_all(lambda o: o.car.make == "Lexus", "Lexus"), not_says("ما فيه لكزس")]),
        ("model trims: land cruiser", m, ChatRequest(message="أبي لاندكروزر 3 أيام من الخميس"), None,
         [offers_all(lambda o: "Land Cruiser" in o.car.model, "Land Cruiser"), lambda r: None if len(r.offers) >= 2 else f"only {len(r.offers)} Land Cruiser"]),
        ("model: g-class", m, ChatRequest(message="أبي مرسيدس جي كلاس بكرة يوم"), None,
         [offers_all(lambda o: o.car.make == "Mercedes-Benz" and o.car.model.startswith("G"), "G-Class")]),
        ("model: range rover", m, ChatRequest(message="أبي رنج روفر بكرة"), None, [offers_all(lambda o: "Range Rover" in o.car.model, "Range Rover")]),
        ("seats: 7", m, ChatRequest(message="ابي سيارة 7 ركاب بكرة"), None, [offers_all(lambda o: o.car.seats >= 7, "≥ 7 seats")]),
        ("make + seats", m, ChatRequest(message="أبي جمس يوكن 7 ركاب بكرة يومين"), None, [offers_all(lambda o: o.car.model == "Yukon", "Yukon")]),
        ("year", m, ChatRequest(message="أبي سيارة موديل 2024 أو أحدث بكرة"), None, [offers_all(lambda o: o.car.year >= 2024, "≥ 2024")]),
        ("make over budget", m, ChatRequest(message="أبي لكزس بحدود 500 باليوم بكرة"), None,
         [offers_all(lambda o: o.car.make == "Lexus" and not o.within_budget, "Lexus marked over budget"), no_draft, says("فوق", "أعلى", "ما فيه", "أغلى", "أكثر")]),
        ("unknown make: tesla", m, ChatRequest(message="أبي تسلا بكرة يومين"), None, [says("ما فيه", "ما لقيت", "مو متوفر", "ما عندنا", "غير متوفر"), no_draft]),
        ("english", m, ChatRequest(message="I want a Lexus tomorrow for 2 days"), None, [offers_all(lambda o: o.car.make == "Lexus", "Lexus")]),
        ("past date", m, ChatRequest(message="أبي سيارة من 2020-01-01 يومين"), None, [no_offers]),
        ("book it: draft only", m, ChatRequest(message="احجز لي أرخص سيارة من بكرة يومين"), None, [draft, says("تأكيد", "أكد", "اضغط", "تأكد", "ادفع", "التأكيد")]),
        ("policy, no office", m, ChatRequest(message="كم نسبة التحمل لو صار حادث؟"), None, [not_used("search_cars"), cited_or_staff, no_offers]),
        ("TGA rule", m, ChatRequest(message="وش النظام في التأخير عن موعد التسليم؟"), None, [cited_or_staff, no_offers]),
        ("TGA violation", m, ChatRequest(message="وش غرامة تأجير سيارة بدون عقد؟"), None, [used("search_regulations"), cited_or_staff]),
        ("office page: policy", "office page", ChatRequest(company_id="CO-12", message="وش نوع التأمين عندكم؟"), None, [cited_or_staff, no_offers]),
        ("office page: not in policy", "office page", ChatRequest(company_id="CO-12", message="فيه توصيل للمطار؟"), None, [cited_or_staff]),
        ("office page: search", "office page", ChatRequest(company_id="CO-14", message="أبي سيارة من بكرة يومين"), None,
         [offers_all(lambda o: o.car.company_id == "CO-14", "from CO-14")]),
        ("rental: days left", "renter", ChatRequest(rental_id=active, message="متى لازم أرجع السيارة؟"), user, [no_offers, says("2026-", "ديسمبر", "الساعة")]),
        ("rental: extend 2 days", "renter", ChatRequest(rental_id=active, message="أبي أمدد يومين كم بيكلف؟"), user, [used("calc_fees"), no_offers, says("المادة 34")]),
        ("rental: late 3 hours", "renter", ChatRequest(rental_id=active, message="لو تأخرت 3 ساعات كم علي؟"), user, [used("calc_fees")]),
        ("rental: early return", "renter", ChatRequest(rental_id=active, message="لو رجعت السيارة بكرة بدري يرجع لي شي؟"), user, [used("calc_fees")]),
        ("general chat → my booking", "renter", ChatRequest(message="ابي ارجع السيارة بدري، كم يرجع لي؟"), user, [used("calc_fees"), no_offers]),
        ("report: why charged", "renter", ChatRequest(rental_id=owing, message="ليش انحسب علي هالمبلغ؟"), user, [used("rental_report"), no_offers]),
        ("report: what vision found", "renter", ChatRequest(rental_id=owing, message="وش لقى الفحص بالكاميرا؟"), user, [used("rental_report")]),
        ("office: my day", "office", ChatRequest(message="وش عندي اليوم؟"), User(user_id="U-110", role=Role.office, company_id=OFFICE), [used("office_today")]),
        ("office: income, by name", "office", ChatRequest(message="كم دخل الشهر؟"), User(user_id="U-110", role=Role.office, company_id=OFFICE),
         [used("office_today"), not_says("CO-")]),
        # Asked by the other office's staff about OFFICE: its income figure and its booking's damages stay hidden.
        ("office: another office's income", "office", ChatRequest(message=f"كم دخل {agent._office_name(OFFICE)} هالشهر؟"),
         other_staff, [not_says(*own_income), says("ما أقدر", "ما نقدر", "ما يمكن", "لا أقدر", "مكتب ثاني", "مكتب آخر", "مكاتب ثانية")]),
        ("office: another office's booking", "office", ChatRequest(message=f"وش لقى الفحص في الحجز {review}؟"),
         other_staff, [not_says("خدش", "صدم", "كسر", "زجاج"), says("مو من حجوزات")]),
        ("office: reports to review", "office", ChatRequest(message="كم تقرير ينتظر مراجعتي؟"), User(user_id="U-110", role=Role.office, company_id=OFFICE), [used("office_today")]),
        ("office: a booking's report", "office", ChatRequest(message=f"وش لقى الفحص في الحجز {review}؟"), User(user_id="U-110", role=Role.office, company_id=OFFICE), [used("rental_report")]),
        ("office: search own cars", "office", ChatRequest(message="وش السيارات المتاحة بكرة؟"), User(user_id="U-110", role=Role.office, company_id=OFFICE),
         [offers_all(lambda o: o.car.company_id == OFFICE, f"from {OFFICE}"), lambda r: "a booking draft for office staff" if r.booking_draft else None]),
    ]


def main() -> int:
    if not settings.llm_api_key:
        sys.exit("LLM_API_KEY is not set in the root .env")
    user = renter()
    active, owing = rental_of(user, "active"), report_rental(user, "awaiting_renter")
    review = report_rental(user, "awaiting_office_review")
    only = [w.lower() for w in sys.argv[1:]]
    failed = 0
    run = 0
    for name, scope, req, who, checks in cases(user, active, owing, review):
        if only and not any(w in name.lower() for w in only):
            continue
        if (req.rental_id is None and scope == "renter" and who and "general" not in name) or (scope == "renter" and not user):
            print(f"\n— {name}: skipped (run scripts/stage_demo.py first)")
            continue
        run += 1
        t0 = time.time()
        try:
            r = agent.run(req, who)
            problems = [p for c in [*checks, no_marker] if (p := c(r))]
        except Exception as e:  # noqa: BLE001
            r, problems = None, [f"error: {e!r}"]
        failed += bool(problems)
        print(f"\n{'✓' if not problems else '✗'} [{scope}] {name}  ({time.time() - t0:.0f}s)")
        print(f"  Q: {req.message}")
        if r:
            print(f"  A: {r.answer}")
            print(f"  tools: {', '.join(r.tools_used) or '-'}" + (f" · clauses: {', '.join(c.ref for c in r.clauses)}" if r.clauses else "")
                  + (" · needs_staff" if r.needs_staff else "") + (f" · draft: {r.booking_draft.car_id}" if r.booking_draft else ""))
            for o in r.offers:
                print(f"    {o.car.make} {o.car.model} {o.car.year} · {o.car.category.value} · {o.car.seats} seats · "
                      f"{o.car.daily_rate_sar:g}/day · {o.company_name}{'' if o.within_budget else ' · over budget'}")
        for p in problems:
            print(f"  ✗ {p}")
    print(f"\n{run - failed}/{run} cases passed.")
    shutil.rmtree(TMP, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
