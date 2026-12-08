"""Ask AJEER car search: search_cars -> offers, prepare_booking -> booking_draft (never a booking). SQLite, no network."""

import json
from datetime import datetime, timedelta

import pytest

from ajeer_contracts.common import CarStatus, InsuranceType
from ajeer_contracts.decision import CarOffer, CarSearchResponse
from ajeer_contracts.gateway import BookingRequest, ChatRequest
from ajeer_contracts.policy import PolicyTerms
from app import clients, db
from app.agent import agent, tools
from app.config import settings

from tests.test_agent import FakeOpenAI, _msg

DAY = timedelta(days=1)


def day(n: int) -> str:
    return (datetime.now(tools.RIYADH) + n * DAY).date().isoformat()


def fake_decision_search(req):
    """Stand-in for decision /search: free cars in the category, cheapest first, total = days x rate."""
    busy = {b.car_id for b in req.bookings}
    days = db.rental_days(req.filters.start_at, req.filters.end_at)
    cars = [c for c in req.cars if c.car_id not in busy and c.company_id in req.terms
            and (req.filters.category is None or c.category == req.filters.category)]
    cap = req.filters.max_daily_rate_sar
    offers = [CarOffer(car=c, company_name=c.company_id, days=days, total_sar=c.daily_rate_sar * days,
                       insurance_type=InsuranceType.comprehensive, deductible_sar=2000,
                       within_budget=cap is None or c.daily_rate_sar <= cap)
              for c in sorted(cars, key=lambda c: c.daily_rate_sar)]
    return CarSearchResponse(offers=offers)


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    db.configure("sqlite://")
    db.seed_demo()
    monkeypatch.setattr(settings, "llm_api_key", "")
    monkeypatch.setattr(clients, "policy_terms", lambda cid: PolicyTerms(company_id=cid, insurance_type=InsuranceType.comprehensive))
    monkeypatch.setattr(clients, "decision_search", fake_decision_search)
    # The agent's context load reads the terms through the tool: none extracted for these tests.
    monkeypatch.setattr(tools, "get_policy_terms", lambda cid: {"found": False, "needs_staff": True, "reason": "terms_not_found"})


@pytest.fixture
def llm(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "test-key")

    def use(replies):
        fake = FakeOpenAI(replies)
        monkeypatch.setattr(agent, "_openai", lambda: fake)
        return fake

    return use


# ---------- tools ----------

def test_search_cars_returns_offers_cheapest_first():
    res = tools.search_cars(day(2), day(5))
    assert res["found"] and res["offers"]
    rates = [o["car"]["daily_rate_sar"] for o in res["offers"]]
    assert rates == sorted(rates) and len(rates) <= tools.MAX_OFFERS
    assert res["start_at"].startswith(day(2)) and "T10:00:00+03:00" in res["start_at"]


def test_search_cars_in_one_office_only():
    res = tools.search_cars(day(2), day(5), company_id="CO-01")
    assert res["found"] and {o["car"]["company_id"] for o in res["offers"]} == {"CO-01"}


def test_search_cars_bad_dates():
    assert tools.search_cars(day(5), day(2))["error"] == "invalid_dates"
    assert tools.search_cars(day(-3), day(1))["error"] == "past_dates"
    assert tools.search_cars("بكرة", day(2))["error"] == "invalid_dates"


def test_prepare_booking_is_a_draft_with_the_tool_total():
    car = db.get_car("CAR-0011")
    db.set_car_status("CAR-0011", CarStatus.available)
    res = tools.prepare_booking("CAR-0011", day(2), day(5))
    draft = res["booking_draft"]
    assert res["found"] and draft["car_id"] == "CAR-0011" and draft["total_sar"] == car.daily_rate_sar * 3
    assert draft["company_name"] != "CO-01"  # the office's name, not its id
    assert db.car_available("CAR-0011", tools.parse_when(day(2)), tools.parse_when(day(5)))  # nothing was booked


def test_prepare_booking_refuses_a_booked_car():
    db.set_car_status("CAR-0011", CarStatus.available)
    start = tools.parse_when(day(2))
    db.create_rental("U-002", BookingRequest(car_id="CAR-0011", start_at=start, end_at=start + 3 * DAY), InsuranceType.comprehensive)
    assert tools.prepare_booking("CAR-0011", day(3), day(4))["error"] == "car_unavailable"
    assert tools.prepare_booking("CAR-9999", day(3), day(4))["error"] == "car_not_found"


# ---------- agent ----------

def test_agent_search_returns_offers_and_a_draft(llm):
    args = {"start_at": day(1), "end_at": day(4), "category": "suv"}
    cheapest = tools.search_cars(**args)["offers"][0]
    rate, total = cheapest["car"]["daily_rate_sar"], cheapest["total_sar"]
    fake = llm([_msg(calls=[("search_cars", args)]), _msg(f"لقيت سيارات. الأرخص بـ {rate:g} ريال باليوم والإجمالي {total:g} ريال.")])
    r = agent.run(ChatRequest(message="أبي دفع رباعي من بكرة 3 أيام"))
    assert r.offers and all(o.car.category.value == "suv" for o in r.offers)
    assert r.booking_draft and r.booking_draft.car_id == cheapest["car"]["car_id"] and r.booking_draft.total_sar == total
    assert not r.needs_staff and "search_cars" in r.tools_used
    assert "Today is" in fake.requests[0]["messages"][0]["content"]
    names = {t["function"]["name"] for t in fake.requests[0]["tools"]}
    assert {"search_cars", "prepare_booking"} <= names and "search_policy" not in names


def test_agent_office_page_searches_that_office_without_a_policy_search(monkeypatch, llm):
    searched = []
    monkeypatch.setattr(tools, "search_policy", lambda cid, q: searched.append(q) or {"found": False, "clauses": []})
    args = {"start_at": day(1), "end_at": day(3)}
    llm([_msg(calls=[("get_policy_terms", {})]), _msg(calls=[("search_cars", args)]), _msg("لقيت سيارات متاحة عند المكتب.")])
    r = agent.run(ChatRequest(company_id="CO-01", message="عندكم سيارة من بكرة يومين؟"))
    assert r.offers and {o.car.company_id for o in r.offers} == {"CO-01"}
    assert searched == [] and not r.needs_staff  # a car search is not a policy question


def test_agent_picked_car_gets_its_draft(llm):
    db.set_car_status("CAR-0011", CarStatus.available)
    args = {"car_id": "CAR-0011", "start_at": day(2), "end_at": day(4)}
    llm([_msg(calls=[("prepare_booking", args)]), _msg("جهزت لك مسودة الحجز، اضغط تأكيد وادفع عشان ينحجز.")])
    r = agent.run(ChatRequest(message="احجز لي اللاندكروزر"))
    assert r.booking_draft.car_id == "CAR-0011" and r.offers == []


def test_agent_invented_numbers_fall_back_to_a_fixed_answer(llm):
    args = {"start_at": day(1), "end_at": day(4)}
    llm([_msg(calls=[("search_cars", args)]), _msg("الأرخص بـ 99 ريال."), _msg("الإجمالي 12345 ريال.")])
    r = agent.run(ChatRequest(message="أبي سيارة من بكرة 3 أيام"))
    assert "99" not in r.answer and "12345" not in r.answer and r.offers
    assert r.offers[0].company_name.replace("[مثال] ", "") in r.answer


def test_agent_during_a_rental_has_no_search_tools(llm):
    fake = llm([_msg("هلا! كيف أقدر أساعدك؟")])
    agent.run(ChatRequest(rental_id="R-0000-0000", message="هلا"))
    names = {t["function"]["name"] for t in fake.requests[0]["tools"]}
    assert "search_cars" not in names and "prepare_booking" not in names


def test_tool_results_are_json():
    json.dumps(tools.search_cars(day(1), day(2)))
    json.dumps(tools.prepare_booking("CAR-0007", day(1), day(2)))


def test_office_without_terms_is_offered_under_the_tga_minimum(monkeypatch):
    """No policy and no form: the office's cars are still offered, with third-party insurance (TGA 4801 Art. 42)."""
    def terms(cid):
        if cid == "CO-01":
            raise clients.ServiceError("policy", 404, "terms_not_found", "no terms")
        return PolicyTerms(company_id=cid, insurance_type=InsuranceType.comprehensive)

    monkeypatch.setattr(clients, "policy_terms", terms)
    res = tools.search_cars(day(1), day(3))
    assert res["found"] and "CO-01" in {o["car"]["company_id"] for o in res["offers"]}
    from app import terms as office  # this file stubs tools.get_policy_terms: read the merged terms directly
    t, source = office.terms_with_source("CO-01")
    assert source == "tga" and t.insurance_type is InsuranceType.third_party and t.deductible_sar is None
    assert office.terms_with_source("CO-04")[1] == "office"


def test_a_failing_tool_does_not_break_the_chat(monkeypatch, llm):
    def down(req):
        raise clients.ServiceError("decision", 503, "decision_unreachable", "down")

    monkeypatch.setattr(clients, "decision_search", down)
    fake = llm([_msg(calls=[("search_cars", {"start_at": day(1), "end_at": day(3)})]), _msg("البحث ما يشتغل الحين، جرّب بعد شوي.")])
    r = agent.run(ChatRequest(message="أبي سيارة من بكرة يومين"))
    assert r.answer.startswith("البحث ما يشتغل") and r.offers == []
    assert json.loads(fake.requests[1]["messages"][-1]["content"])["error"] == "service_error:decision_unreachable"


def test_search_cars_with_a_number_of_days():
    res = tools.search_cars(day(1), days=2)
    assert res["found"] and res["end_at"].startswith(day(3))


def test_no_draft_when_the_cheapest_is_over_budget(llm):
    args = {"start_at": day(1), "days": 2, "max_daily_rate_sar": 50}
    llm([_msg(calls=[("search_cars", args)]), _msg("ما فيه شي بهالميزانية، هذي أقرب الخيارات.")])
    r = agent.run(ChatRequest(message="أبي سيارة بحدود 50 باليوم من بكرة يومين"))
    assert r.offers and r.booking_draft is None
    # The response carries the filters, so "see all results" opens the same search with the budget.
    assert r.search is not None and r.search.max_daily_rate_sar == 50


def test_a_car_request_with_a_day_starts_with_a_search(llm):
    fake = llm([_msg(calls=[("search_cars", {"start_at": day(1), "days": 2})]), _msg("لقيت لك سيارات متاحة.")])
    r = agent.run(ChatRequest(message="أبي سيارة من بكرة يومين"))
    assert fake.requests[0]["tool_choice"] == {"type": "function", "function": {"name": "search_cars"}} and r.offers
    assert not agent._is_car_search("وش الفرق بين الشامل وضد الغير؟") and not agent._is_car_search("ابي سيارة")
    assert not agent._is_car_search("أبي سيارة بحدود 300 باليوم")  # a budget, no date: the model asks for dates
    assert agent._is_car_search("عندكم دفع رباعي من الخميس 3 ايام؟")


# ---------- a policy question is not a car search ----------

def test_policy_words_are_not_a_car_search():
    assert not agent._is_car_search("كم التحمل لو صدمت السيارة اليوم؟")
    assert not agent._is_car_search("وش نسبة التحمل اذا صار حادث للسيارة بكرة؟")
    assert agent._is_car_search("أبي سيارة بكرة يومين تأمينها شامل")  # asking for a car wins
    assert agent._is_policy_question("كم نسبة التحمل؟") and not agent._is_policy_question("أبي سيارة من بكرة يومين")


def test_marketplace_policy_question_reads_every_office_terms(monkeypatch, llm):
    def terms(cid):
        if cid == "CO-01":
            return {"found": True, "company_id": cid, "insurance_type": "comprehensive", "deductible_sar": 2000.0,
                    "clauses": [{"ref": "Policy §4.2 (p. 2)", "text": "4.2 نسبة التحمل 2,000 ريال عن كل حادث."}]}
        return {"found": False, "needs_staff": True, "reason": "terms_not_found"}

    monkeypatch.setattr(tools, "get_policy_terms", terms)
    name = db.list_companies()[0].name
    fake = llm([_msg(calls=[("office_terms", {})]),
                _msg(f"التحمل يختلف من مكتب لمكتب: {name} أقصى مبلغ 2000 ريال («{name} — Policy §4.2»). "
                     "باقي المكاتب المعلومة مو موجودة في شروطهم.")])
    r = agent.run(ChatRequest(message="كم نسبة التحمل لو صدمت السيارة اليوم؟"))
    names = {t["function"]["name"] for t in fake.requests[0]["tools"]}
    assert "search_cars" not in names and "prepare_booking" not in names
    assert fake.requests[0]["tool_choice"] == {"type": "function", "function": {"name": "office_terms"}}
    assert r.offers == [] and r.booking_draft is None
    assert [c.ref for c in r.clauses] == [f"{name} — Policy §4.2 (p. 2)"] and not r.needs_staff
    offices = json.loads(fake.requests[1]["messages"][-1]["content"])["offices"]
    assert {o["found"] for o in offices} == {True, False}


def test_office_page_policy_question_with_a_day_reads_the_terms(llm):
    fake = llm([_msg(calls=[("get_policy_terms", {})]), _msg("المعلومة مو موجودة في شروط المكتب، موظف المكتب بيأكد لك.")])
    agent.run(ChatRequest(company_id="CO-01", message="كم التحمل لو صدمت السيارة اليوم؟"))
    assert fake.requests[0]["tool_choice"] == {"type": "function", "function": {"name": "get_policy_terms"}}
    assert "search_cars" not in {t["function"]["name"] for t in fake.requests[0]["tools"]}


# ---------- the TGA rules, and the renter's own booking ----------

def test_marketplace_policy_answer_can_cite_the_tga_rule(monkeypatch, llm):
    rule = {"found": True, "answer": "...", "confidence": 0.8,
            "clauses": [{"ref": "لائحة تأجير السيارات §26 (p. 13)", "text": "المادة 26 ..."}]}
    monkeypatch.setattr(tools, "search_tga_rules", lambda q: rule)
    llm([_msg(calls=[("office_terms", {})]), _msg(calls=[("search_tga_rules", {"question": "التأخير في إعادة السيارة"})]),
         _msg("حسب لائحة هيئة النقل (§26) التأخير يُحسب من سعر اليوم. وكل مكتب له شروطه، والمعلومة مو موجودة في شروطهم.")])
    r = agent.run(ChatRequest(message="وش غرامة التأخير في تسليم السيارة؟"))
    assert "لائحة تأجير السيارات §26 (p. 13)" in [c.ref for c in r.clauses] and r.offers == []


def _rental():
    db.set_car_status("CAR-0011", CarStatus.available)
    start = tools.parse_when(day(1))
    return db.create_rental("U-002", BookingRequest(car_id="CAR-0011", start_at=start, end_at=start + 3 * DAY),
                            InsuranceType.comprehensive)


def test_rental_chat_knows_the_booking_and_its_office(llm):
    rental = _rental()
    fake = llm([_msg(calls=[("get_policy_terms", {})]), _msg("حجزك ينتهي بعد 4 أيام، تبي تمدد كم يوم؟")])
    agent.run(ChatRequest(rental_id=rental.rental_id, message="ابي امدد"))
    system = fake.requests[0]["messages"][0]["content"]
    assert rental.rental_id in system and rental.car_make in system and rental.company_name in system
    names = {t["function"]["name"] for t in fake.requests[0]["tools"]}
    assert {"calc_fees", "search_policy", "get_policy_terms"} <= names and "search_cars" not in names


def test_extension_fee_comes_from_the_tool(monkeypatch, llm):
    from ajeer_contracts.decision import FeeResponse
    rental = _rental()
    seen = []

    def fees(req):
        seen.append(req)
        return FeeResponse(kind=req.kind, amount_sar=req.days * 520, breakdown=[f"{req.days} × 520"],
                           clause={"ref": "Policy §5.1 (p. 2)", "text": "5.1 التمديد بنفس السعر اليومي."})

    monkeypatch.setattr(clients, "decision_fees", fees)
    llm([_msg(calls=[("calc_fees", {"kind": "extend", "days": 2})]),
         _msg("التمديد يومين يكلف 1040 ريال حسب «Policy §5.1»، والسيارة فاضية. المكتب يأكد التمديد.")])
    r = agent.run(ChatRequest(rental_id=rental.rental_id, message="ابي امدد يومين"))
    assert seen[0].rental_id == rental.rental_id and seen[0].days == 2
    assert "1040" in r.answer and [c.ref for c in r.clauses] == ["Policy §5.1 (p. 2)"] and not r.needs_staff


def test_extension_tool_checks_the_car_is_free(monkeypatch):
    from ajeer_contracts.decision import FeeResponse
    monkeypatch.setattr(clients, "decision_fees", lambda req: FeeResponse(kind=req.kind, amount_sar=0, breakdown=[]))
    rental = _rental()
    db.create_rental("U-002", BookingRequest(car_id="CAR-0011", start_at=rental.end_at + DAY, end_at=rental.end_at + 3 * DAY),
                     InsuranceType.comprehensive)
    assert tools.calc_fees(rental.rental_id, "extend", days=1)["car_free_for_extension"] is True
    assert tools.calc_fees(rental.rental_id, "extend", days=2)["car_free_for_extension"] is False


def test_fee_missing_from_the_contract_is_not_guessed(monkeypatch):
    def missing(req):
        raise clients.ServiceError("decision", 422, "missing_term", "no daily_rate_sar")

    monkeypatch.setattr(clients, "decision_fees", missing)
    assert tools.calc_fees(_rental().rental_id, "extend", days=1) == {"found": False, "reason": "not_in_contract", "kind": "extend"}


def test_late_fee_answer_is_the_tool_steps(monkeypatch, llm):
    from ajeer_contracts.decision import FeeResponse
    monkeypatch.setattr(clients, "decision_fees", lambda req: FeeResponse(
        kind=req.kind, amount_sar=45, breakdown=["(180 ريال × 3 ساعات ÷ 24) × 2 = 45 ريال", "حسب لائحة تأجير السيارات الخاصة (هيئة النقل)، المادة 35"],
        clause={"ref": "Policy §6.2 (p. 2)", "text": "6.2 30 ريال عن كل ساعة تأخير."}))
    llm([_msg(calls=[("calc_fees", {"kind": "late_return", "hours": 3})]), _msg("بتدفع 45 ريال، 30 ريال عن كل ساعة حسب «Policy §6.2».")])
    r = agent.run(ChatRequest(rental_id=_rental().rental_id, message="لو تأخرت 3 ساعات كم ادفع؟"))
    assert "45" in r.answer and "المادة 35" in r.answer and "30 ريال عن كل ساعة" not in r.answer and r.clauses == []


def test_clause_refs_read_as_arabic_in_the_answer():
    assert agent.readable_refs("من «[مثال] مكتب الريم — Policy §4.2 (p. 2)».") == "من مكتب الريم (البند 4.2)."
    assert agent.readable_refs("حسب Policy §4.1 و §4.2") == "حسب البند 4.1 و البند 4.2"


def test_cars_awaiting_review_are_not_offered():
    db.set_car_status("CAR-0011", CarStatus.awaiting_review)
    ids = {o["car"]["car_id"] for o in tools.search_cars(day(1), day(3))["offers"]}
    assert "CAR-0011" not in ids
    assert tools.prepare_booking("CAR-0011", day(1), day(3))["error"] == "car_unavailable"


def test_double_brackets_around_a_ref_are_removed():
    assert agent.readable_refs("مبلغ التحمل ((«Policy §4.2»)).") == "مبلغ التحمل (البند 4.2)."


def test_a_bare_tga_article_reads_as_an_article():
    from ajeer_contracts.common import Clause
    col = agent._Collector()
    col.clauses = [Clause(ref="لائحة تأجير السيارات الخاصة §40 (p. 1)", text="..."), Clause(ref="Policy §4.2 (p. 2)", text="...")]
    out = col.response("ربع خزان على الأقل (§40)، والتحمل «Policy §4.2».")
    assert "(المادة 40)" in out.answer and "(البند 4.2)" in out.answer


def test_tga_search_falls_back_to_the_users_words(monkeypatch):
    asked = []

    def search(q):
        asked.append(q)
        return {"found": q == "الوقود عند التسليم", "clauses": []}

    monkeypatch.setattr(tools, "search_tga_rules", search)
    out = agent._call_tool("search_tga_rules", {"question": "fuel rule"}, {"question": "الوقود عند التسليم"})
    assert out["found"] and asked == ["fuel rule", "الوقود عند التسليم"]


def test_a_regulation_name_far_before_the_ref_is_not_its_label():
    from ajeer_contracts.common import Clause
    col = agent._Collector()
    col.clauses = [Clause(ref="لائحة تأجير السيارات الخاصة §40 (p. 1)", text="...")]
    out = col.response("حسب لائحة تأجير السيارات الخاصة، لازم ربع الخزان كحد أدنى (§40).").answer
    assert "(المادة 40)" in out and "(،" not in out
    assert agent.readable_refs("(لائحة تأجير السيارات الخاصة §35)") == "(لائحة تأجير السيارات الخاصة، المادة 35)"
