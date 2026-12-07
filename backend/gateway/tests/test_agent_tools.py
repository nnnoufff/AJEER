"""Ask AJEER reaches the rental's records: the return report explained, liability per damage, a scratch photo, and the
office's day. SQLite and fakes for vision / decision / policy (as in test_reports), no network."""

from datetime import timedelta
from types import SimpleNamespace

import pytest

from ajeer_contracts.common import CarStatus, InsuranceType, View
from ajeer_contracts.decision import DecideResponse, Payer
from ajeer_contracts.gateway import BookingRequest, ChatRequest, PaymentPurpose, PaymentRequest, PhotoStage, Role
from ajeer_contracts.vision import Damage, InspectResponse
from app import clients, db, payments, reports
from app.agent import agent, tools
from app.config import settings
from tests.test_agent import FakeOpenAI, _msg
from tests.test_reports import CLAUSE, NOW, returned_rental, setup, upload  # noqa: F401 — setup is the autouse fixture

OFFICE = SimpleNamespace(user_id="U-001", role=Role.office, company_id="CO-01")
RENTER = SimpleNamespace(user_id="U-002", role=Role.renter, company_id=None)


@pytest.fixture(autouse=True)
def no_llm(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "")
    monkeypatch.setattr(tools, "get_policy_terms", lambda cid: {"found": False, "reason": "terms_not_found"})
    monkeypatch.setattr(clients, "policy_terms", reports.policy_terms)


@pytest.fixture
def llm(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "test-key")

    def use(replies):
        fake = FakeOpenAI(replies)
        monkeypatch.setattr(agent, "_openai", lambda: fake)
        return fake

    return use


def _received():
    rid = returned_rental()
    reports.create_on_receive(rid, office_user_id="U-001")
    return rid


# ---------- tools ----------

def test_report_explains_each_damage():
    rep = tools.rental_report(_received())
    assert rep["found"] and rep["status"] == "awaiting_office_review"
    by_id = {d["damage_id"]: d for d in rep["damages"]}
    new, old, unsure = by_id["d-001"], by_id["d-002"], by_id["d-003"]
    assert new["status"] == "new" and new["confidence_pct"] == 90 and "75%" in new["why_status"]
    assert new["part"] == "الباب الخلفي يمين" and new["type"] == "صدمة" and new["charged"]
    assert new["rule"] == "R4_comprehensive_deductible" and new["renter_cap_sar"] == 2000
    assert new["renter_amount_sar"] is None and "أقصى مبلغ" in new["amount_note"]
    assert old["status"] == "pre_existing" and not old["charged"]
    assert unsure["status"] == "needs_confirmation" and "50%" in unsure["why_status"] and not unsure["charged"]
    assert rep["clauses"] == [CLAUSE.model_dump(mode="json")]


def test_no_report_before_the_office_receives_the_car():
    out = tools.rental_report(returned_rental())
    assert out == {"found": False, "reason": "no_report_yet", "rental_status": "active",
                   "note": "The report is built when the office receives the car."}


def test_liability_of_one_damage_and_an_unknown_one():
    rid = _received()
    one = tools.decide_liability(rid, "d-001")
    assert one["found"] and one["payer"] == "renter" and "التحمّل" in one["why_rule"] and one["clauses"]
    assert tools.decide_liability(rid, "d-999")["reason"] == "damage_not_in_report"


def test_scratch_photo_gives_the_contract_cap_and_changes_nothing(monkeypatch):
    rid = returned_rental()  # active, return photos sent
    photo = upload(rid, PhotoStage.incident, View.left)
    seen = Damage(damage_id="x-1", view=View.left, part="front_door_left", type="scratch", severity="minor",
                  bbox=[0, 0, 5, 5], confidence=0.81)
    monkeypatch.setattr(clients, "vision_inspect", lambda r, v, b: InspectResponse(rental_id=r, view=v, damages=[seen]))
    asked = []

    def decide(req):
        asked.append(req)
        return DecideResponse(damage_id=req.damage.damage_id, payer=Payer.renter, rule_id="R4_comprehensive_deductible",
                              renter_cap_sar=2000, clause=CLAUSE)

    monkeypatch.setattr(clients, "decision_decide", decide)
    out = tools.inspect_damage(rid, photo.url)
    assert out["found"] and out["damages"][0]["part"] == "الباب الأمامي يسار" and out["damages"][0]["renter_cap_sar"] == 2000
    assert asked[0].repair_cost_sar is None and asked[0].damage.is_new is True
    assert db.get_rental(rid).status.value == "active"  # information only
    assert tools.inspect_damage(rid, "/data/photos/other.jpg")["reason"] == "photo_not_found"


def test_office_day_counts_and_payments():
    rid = _received()
    db.set_car_status("CAR-0011", CarStatus.available)
    booked = db.create_rental("U-002", BookingRequest(car_id="CAR-0011", start_at=NOW + timedelta(days=5),
                                                      end_at=NOW + timedelta(days=7)), InsuranceType.comprehensive)
    payments.pay(PaymentRequest(rental_id=booked.rental_id, purpose=PaymentPurpose.booking), "U-002")
    day = tools.office_today("CO-01")
    assert day["reports_to_review"]["count"] == 1 and day["reports_to_review"]["rentals"][0]["rental_id"] == rid
    assert day["fleet"]["awaiting_review"] >= 1 and day["fleet_total"] == sum(day["fleet"].values())
    assert day["this_month_payments"]["bookings_paid_sar"] == booked.total_sar
    assert day["new_requests"]["count"] == 1
    assert tools.office_today("CO-02")["reports_to_review"]["count"] == 0  # another office sees nothing of it


# ---------- agent ----------

def test_office_staff_get_office_tools_for_their_own_office(llm):
    fake = llm([_msg(calls=[("office_today", {})]), _msg("اليوم ما فيه سيارات طالعة.")])
    r = agent.run(ChatRequest(company_id="CO-02", message="كم سيارة تطلع اليوم؟"), OFFICE)
    req = fake.requests[0]
    names = {t["function"]["name"] for t in req["tools"]}
    assert {"office_today", "office_rentals", "rental_report"} <= names and "prepare_booking" not in names
    assert req["tool_choice"]["function"]["name"] == "office_today" and "CO-01" in req["messages"][0]["content"]
    assert r.tools_used == ["office_today"] and not r.needs_staff


def test_renter_never_gets_office_tools(llm):
    fake = llm([_msg(calls=[("get_policy_terms", {})]), _msg("هلا")])
    agent.run(ChatRequest(company_id="CO-01", message="هلا"), RENTER)
    names = {t["function"]["name"] for t in fake.requests[0]["tools"]}
    assert not names & {"office_today", "office_rentals", "rental_report"}
    assert agent._call_tool("office_today", {}, agent.load_context("CO-01", None, RENTER)) == {"found": False, "error": "not_office"}


def test_office_cannot_read_another_office_report():
    rid = _received()  # CO-01's rental
    other = SimpleNamespace(user_id="U-009", role=Role.office, company_id="CO-02")
    assert agent._call_tool("rental_report", {"rental_id": rid}, agent.load_context(None, None, other))["error"] == "not_your_office"
    assert agent._call_tool("rental_report", {"rental_id": rid}, agent.load_context(None, None, OFFICE))["found"]


def test_report_question_after_return_reads_the_report_with_its_clause(llm):
    rid = _received()
    fake = llm([_msg(calls=[("rental_report", {})]),
                _msg("لقى الفحص صدمة في الباب الخلفي يمين بثقة 90%، وأقصى مبلغ عليك 2000 ريال حسب «Policy §4.2».")])
    r = agent.run(ChatRequest(rental_id=rid, message="ليش انحسب علي؟"), RENTER)
    assert fake.requests[0]["tool_choice"]["function"]["name"] == "rental_report"
    assert "2000" in r.answer and [c.ref for c in r.clauses] == ["Policy §4.2"] and not r.needs_staff


def test_scratch_photo_in_the_chat_is_inspected_first(monkeypatch, llm):
    rid = returned_rental()
    photo = upload(rid, PhotoStage.incident, View.left)
    monkeypatch.setattr(tools, "inspect_damage", lambda r, url: {"found": True, "damages": [], "note": "none"})
    fake = llm([_msg(calls=[("inspect_damage", {})]), _msg("ما لقيت ضرر واضح في الصورة.")])
    r = agent.run(ChatRequest(rental_id=rid, message="صورة خدش", photo_url=photo.url), RENTER)
    assert fake.requests[0]["tool_choice"]["function"]["name"] == "inspect_damage"
    assert r.tools_used == ["inspect_damage"]


def test_photo_url_is_ignored_without_a_rental():
    assert agent.load_context(None, None, RENTER, "/data/photos/x.jpg")["photo_url"] is None


def test_office_day_without_the_llm_is_a_fixed_answer():
    r = agent.run(ChatRequest(message="كم سيارة تطلع اليوم؟"), OFFICE)
    assert r.tools_used == ["office_today"] and r.answer.startswith("اليوم: 0 سيارة تطلع")


def test_a_disputed_report_says_the_dispute_is_with_the_office():
    rid = _received()
    rep = tools.rental_report(rid)
    assert rep["dispute_ar"] is None
    reports.review_damage(rep["report_id"], "d-001", True, 1500, "U-001")
    reports.review_damage(rep["report_id"], "d-003", False, None, "U-001")
    reports.approve(rep["report_id"], "U-001")
    reports.dispute(rep["report_id"], "U-002", "الضرر كان موجود")
    rep = tools.rental_report(rid)
    assert rep["status"] == "disputed" and "ما انرفض ولا انقبل" in rep["dispute_ar"] and "المادة 56" in rep["dispute_ar"]
    excluded = next(d for d in rep["damages"] if d["damage_id"] == "d-003")
    assert excluded["status"] == "rejected" and "استبعد" in excluded["why_status"]
    assert next(d for d in rep["damages"] if d["damage_id"] == "d-001")["renter_amount_sar"] == 1500


def test_general_chat_of_a_renter_is_about_their_current_booking(llm):
    rid = returned_rental()  # active: the car is with the renter
    fake = llm([_msg(calls=[("get_policy_terms", {})]), _msg("تقدر ترجعها الحين حسب «Policy §4.2».")])
    agent.run(ChatRequest(message="ابي ارجع السياره الحين عادي ؟"), RENTER)
    assert rid in fake.requests[0]["messages"][0]["content"]  # the booking is in the context
    names = {t["function"]["name"] for t in fake.requests[0]["tools"]}
    assert "calc_fees" in names and "search_cars" not in names


def test_a_car_search_stays_a_marketplace_search(llm):
    returned_rental()
    fake = llm([_msg("وش التواريخ؟")])
    agent.run(ChatRequest(message="ابي سيارة من بكرة لين الخميس"), RENTER)
    assert "search_cars" in {t["function"]["name"] for t in fake.requests[0]["tools"]}
    assert agent._current_rental(None) is None and agent._current_rental(OFFICE) is None


def test_a_budget_reply_is_not_about_the_current_booking(llm):
    rid = returned_rental()
    fake = llm([_msg("وش التواريخ؟")])
    agent.run(ChatRequest(message="بحدود 1000 ريال"), RENTER)
    assert rid not in fake.requests[0]["messages"][0]["content"]
    assert "search_cars" in {t["function"]["name"] for t in fake.requests[0]["tools"]}


# ---------- dispute answered by the office ----------

def _disputed():
    rid = _received()
    rep = tools.rental_report(rid)
    reports.review_damage(rep["report_id"], "d-001", True, 1500, "U-001")
    reports.review_damage(rep["report_id"], "d-003", False, None, "U-001")
    reports.approve(rep["report_id"], "U-001")
    reports.dispute(rep["report_id"], "U-002", "الضرر كان موجود")
    return rid, rep["report_id"]


def test_office_agrees_a_lower_amount_and_the_renter_pays_it():
    _, report_id = _disputed()
    out = reports.resolve_dispute(report_id, "U-001", 500)
    assert out.status.value == "awaiting_renter" and out.renter_total_sar == 500
    with pytest.raises(db.Conflict):
        reports.resolve_dispute(report_id, "U-001", 0)  # no longer disputed


def test_office_drops_the_claim_and_the_car_is_free_again():
    rid, report_id = _disputed()
    with pytest.raises(db.Conflict) as e:
        reports.resolve_dispute(report_id, "U-001", 999999)
    assert e.value.code == "bad_amount"
    out = reports.resolve_dispute(report_id, "U-001", 0)
    assert out.status.value == "closed" and db.get_rental(rid).status.value == "closed"
    assert db.get_car(db.get_rental(rid).car_id).status.value == "available"


def test_office_cannot_set_rented_or_awaiting_review_by_hand(monkeypatch):
    from fastapi.testclient import TestClient
    from app import main
    monkeypatch.setattr(main.settings, "mock", False)
    c = TestClient(main.app)
    h = {"Authorization": "Bearer " + c.post("/auth/login", json={"phone": "0500000101", "password": "ajeer123",
                                                                  "role": "office"}).json()["token"]}
    db.set_car_status("CAR-0011", CarStatus.available)
    r = c.post("/cars/CAR-0011/status", json={"status": "awaiting_review"}, headers=h)
    assert r.status_code == 409 and r.json()["detail"]["code"] == "status_not_manual"
    assert c.post("/cars/CAR-0011/status", json={"status": "maintenance"}, headers=h).json()["status"] == "maintenance"
