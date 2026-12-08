"""Ask AJEER wiring to the policy service: clients, tools and the agent loop. No network, no API key."""

import json
from types import SimpleNamespace

import httpx
import pytest

from ajeer_contracts.common import Clause
from ajeer_contracts.gateway import ChatRequest
from ajeer_contracts.policy import SearchResponse
from app import clients
from app.agent import agent, tools
from app.config import settings

DEDUCTIBLE = Clause(ref="Policy §4.2 (p. 2)", text="4.2 يتحمل المستأجر نسبة التحمل وقدرها 2,000 ريال عن كل حادث.")
VIOLATION = Clause(ref="TGA violations table (private car) §23 (p. 5)", text="تأجير سيارة دون عقد إلكتروني ...")


def fake_search(answers: dict):
    """answers: scope -> SearchResponse, or an exception to raise."""
    calls = []

    def search(req):
        calls.append((req.company_id, req.question))
        out = answers.get(req.company_id, clients.ServiceError("policy", 404, "policy_not_found"))
        if isinstance(out, Exception):
            raise out
        return out

    search.calls = calls
    return search


FOUND = SearchResponse(answer="حسب Policy §4.2: 2,000 ريال", clauses=[DEDUCTIBLE], confidence=0.85)
WEAK = SearchResponse(answer="ما لقيت بندًا صريحًا. أقرب البنود: §5.1", clauses=[DEDUCTIBLE], confidence=0.3)
NONE = SearchResponse(answer="ما لقيت بندًا", clauses=[], confidence=0.15)


@pytest.fixture(autouse=True)
def no_key(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "")
    # Context load: the office has no extracted terms (the clients themselves are tested below).
    monkeypatch.setattr(tools, "get_policy_terms", lambda cid: {"found": False, "needs_staff": True, "reason": "terms_not_found"})


# ---------- clients ----------

def test_client_returns_contract_model(monkeypatch):
    def request(method, url, **kw):
        assert (method, url) == ("POST", f"{settings.policy_url}/search")
        assert kw["json"] == {"company_id": "CO-01", "question": "كم التحمل", "top_k": 3}
        return httpx.Response(200, json=FOUND.model_dump(), request=httpx.Request(method, url))

    monkeypatch.setattr(httpx, "request", request)
    from ajeer_contracts.policy import SearchRequest

    assert clients.policy_search(SearchRequest(company_id="CO-01", question="كم التحمل")) == FOUND


def test_client_keeps_the_service_error_code(monkeypatch):
    body = {"detail": {"code": "policy_not_found", "message": "No policy has been uploaded for company CO-03."}}
    monkeypatch.setattr(httpx, "request", lambda m, u, **kw: httpx.Response(404, json=body, request=httpx.Request(m, u)))
    with pytest.raises(clients.ServiceError) as e:
        clients.policy_terms("CO-03")
    assert (e.value.status, e.value.code) == (404, "policy_not_found")


def test_client_unreachable(monkeypatch):
    def down(m, u, **kw):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx, "request", down)
    with pytest.raises(clients.ServiceError) as e:
        clients.policy_terms("CO-01")
    assert e.value.code == "unreachable"


# ---------- tools ----------

def test_search_policy_found(monkeypatch):
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": FOUND}))
    r = tools.search_policy("CO-01", "كم التحمل")
    assert r["found"] and not r["needs_staff"] and r["clauses"][0]["ref"] == DEDUCTIBLE.ref


def test_weak_match_is_not_evidence(monkeypatch):
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": WEAK}))
    r = tools.search_policy("CO-01", "ابي اطلع البحرين")
    assert not r["found"] and r["needs_staff"] and r["clauses"] == []


def test_office_without_policy(monkeypatch):
    monkeypatch.setattr(clients, "policy_search", fake_search({}))
    r = tools.search_policy("CO-03", "كم التحمل")
    assert r["reason"] == "no_policy_uploaded" and r["needs_staff"]


def test_regulations_search_both_tables_and_flag_unverified(monkeypatch):
    search = fake_search({"REG-TGA-VIOL-APPS": SearchResponse(answer="المخالفة 23", clauses=[VIOLATION], confidence=0.72)})
    monkeypatch.setattr(clients, "policy_search", search)
    r = tools.search_regulations("غرامة التأجير بدون عقد")
    assert {c for c, _ in search.calls} == set(settings.tga_scopes)
    assert r["found"] and r["unverified"] and r["scope"] == "REG-TGA-VIOL-APPS"


# ---------- agent without an API key ----------

def test_agent_without_key_quotes_the_clause(monkeypatch):
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": FOUND}))
    r = agent.run(ChatRequest(company_id="CO-01", message="كم التحمل"))
    assert r.clauses == [DEDUCTIBLE] and not r.needs_staff and "2,000" in r.answer


def test_agent_without_key_hands_over_when_nothing_found(monkeypatch):
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": NONE}))
    r = agent.run(ChatRequest(company_id="CO-01", rental_id="R-0412", message="كم سعر البنزين؟"))
    assert r.needs_staff and r.clauses == [] and "موظف المكتب" in r.answer


def test_agent_without_office_uses_regulations(monkeypatch):
    monkeypatch.setattr(clients, "policy_search", fake_search({"REG-TGA-VIOL-PRIVATE": SearchResponse(answer="المخالفة 23", clauses=[VIOLATION], confidence=0.8)}))
    r = agent.run(ChatRequest(message="وش غرامة التأجير بدون عقد إلكتروني؟"))
    assert r.tools_used == ["search_regulations"] and r.clauses == [VIOLATION] and agent.UNVERIFIED_NOTE in r.answer


def test_agent_without_key_does_not_send_car_search_to_regulations(monkeypatch):
    search = fake_search({"REG-TGA-VIOL-PRIVATE": SearchResponse(answer="المخالفة 58", clauses=[VIOLATION], confidence=0.64)})
    monkeypatch.setattr(clients, "policy_search", search)
    r = agent.run(ChatRequest(message="أبي سيارة بـ 200 باليوم"))
    assert search.calls == [] and r.clauses == [] and not r.needs_staff


def test_agent_survives_policy_service_down(monkeypatch):
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": clients.ServiceError("policy", 0, "unreachable")}))
    r = agent.run(ChatRequest(company_id="CO-01", message="كم التحمل"))
    assert r.needs_staff and r.clauses == []


# ---------- agent with the OpenAI loop (fake client) ----------

def _msg(content=None, calls=()):
    tool_calls = [
        SimpleNamespace(id=f"call_{n}", function=SimpleNamespace(name=name, arguments=json.dumps(args, ensure_ascii=False)))
        for n, (name, args) in enumerate(calls)
    ] or None
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content, tool_calls=tool_calls))])


class FakeOpenAI:
    def __init__(self, replies):
        self.replies = list(replies)
        self.requests = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.requests.append(kw)
        return self.replies.pop(0)


@pytest.fixture
def llm(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "test-key")

    def use(replies):
        fake = FakeOpenAI(replies)
        monkeypatch.setattr(agent, "_openai", lambda: fake)
        return fake

    return use


def test_llm_calls_the_tool_and_cites_the_clause(monkeypatch, llm):
    search = fake_search({"CO-01": FOUND})
    monkeypatch.setattr(clients, "policy_search", search)
    fake = llm([_msg(calls=[("search_policy", {"question": "كم التحمل", "company_id": "CO-02"})]), _msg("التحمل 2,000 ريال حسب «Policy §4.2».")])
    r = agent.run(ChatRequest(company_id="CO-01", message="كم التحمل لو صار حادث؟"))
    assert r.answer.startswith("التحمل 2,000") and r.clauses == [DEDUCTIBLE] and not r.needs_staff
    assert search.calls == [("CO-01", "كم التحمل")]  # the model cannot switch office
    tool_msg = fake.requests[1]["messages"][-1]
    assert tool_msg["role"] == "tool" and json.loads(tool_msg["content"])["found"] is True


def test_llm_answer_without_clause_sets_needs_staff(monkeypatch, llm):
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": NONE}))
    llm([_msg(calls=[("search_policy", {"question": "توصيل للمطار"})]), _msg("ما لقيت بند، موظف المكتب بيأكد لك.")])
    r = agent.run(ChatRequest(company_id="CO-01", message="فيه توصيل للمطار؟"))
    assert r.needs_staff and r.clauses == []


def test_llm_terms_answer_attaches_the_cited_clause(monkeypatch, llm):
    late = Clause(ref="Policy §6.2 (p. 2)", text="6.2 رسوم التأخير 30 ريال عن كل ساعة.")
    terms = {"found": True, "company_id": "CO-01", "late_fee_per_hour_sar": 30, "clauses": [DEDUCTIBLE.model_dump(), late.model_dump()]}
    monkeypatch.setattr(tools, "get_policy_terms", lambda cid: terms)
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": NONE}))
    llm([_msg(calls=[("get_policy_terms", {})]), _msg("رسوم التأخير 30 ريال عن كل ساعة «Policy §6.2».")])
    r = agent.run(ChatRequest(company_id="CO-01", message="تأخرت 3 ساعات كم علي؟"))
    assert r.clauses == [late] and not r.needs_staff


def test_llm_regulation_answer_always_says_unverified(monkeypatch, llm):
    monkeypatch.setattr(clients, "policy_search", fake_search({"REG-TGA-VIOL-PRIVATE": SearchResponse(answer="المخالفة 23", clauses=[VIOLATION], confidence=0.8)}))
    llm([_msg(calls=[("search_regulations", {"question": "غرامة"})]), _msg("المخالفة 23: «تأجير سيارة دون عقد إلكتروني».")])
    r = agent.run(ChatRequest(message="وش الغرامة؟"))
    assert agent.UNVERIFIED_NOTE in r.answer and r.clauses == [VIOLATION]


def test_llm_computed_total_is_rewritten(monkeypatch, llm):
    late = Clause(ref="Policy §6.2 (p. 2)", text="6.2 رسوم التأخير 30 ريال عن كل ساعة.")
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": SearchResponse(answer="30 ريال", clauses=[late], confidence=0.85)}))
    fake = llm([_msg(calls=[("search_policy", {"question": "تأخير"})]), _msg("3 ساعات × 30 = 90 ريال."), _msg("30 ريال عن كل ساعة «Policy §6.2»، والمكتب يحسب المبلغ عند الإرجاع.")])
    r = agent.run(ChatRequest(company_id="CO-01", message="تأخرت 3 ساعات كم علي؟"))
    assert "90" not in r.answer and r.clauses == [late]
    assert "90" in fake.requests[2]["messages"][-1]["content"]  # the model was told which number was invented


def test_llm_twice_wrong_falls_back_to_the_quoted_clause(monkeypatch, llm):
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": FOUND}))
    llm([_msg(calls=[("search_policy", {"question": "q"})]), _msg("تدفع 4000"), _msg("تدفع 4000")])
    r = agent.run(ChatRequest(company_id="CO-01", message="كم التحمل"))
    assert r.answer == agent.readable_refs(FOUND.answer) and r.clauses == [DEDUCTIBLE]


def test_regulation_answer_is_the_table_text_not_the_model_wording(monkeypatch, llm):
    v = Clause(ref="TGA §23 (p. 5)", text="وصف المخالفة (Description): تأجير سيارة خاصة بدون بطاقة تشغيل | الغرامة (Fine): 2600")
    monkeypatch.setattr(clients, "policy_search", fake_search({"REG-TGA-VIOL-PRIVATE": SearchResponse(answer="x", clauses=[v], confidence=0.8)}))
    llm([_msg(calls=[("search_regulations", {"question": "عقد إلكتروني"})]), _msg("غرامة التأجير بدون عقد إلكتروني 2600.")])
    r = agent.run(ChatRequest(message="غرامة التأجير بدون عقد إلكتروني؟"))
    assert "«تأجير سيارة خاصة بدون بطاقة تشغيل» (TGA §23 (p. 5))" in r.answer and "عقد إلكتروني" not in r.answer
    assert agent.UNVERIFIED_NOTE in r.answer and r.clauses == [v]


def test_weak_match_text_is_not_passed_to_the_model(monkeypatch):
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": WEAK}))
    assert tools.search_policy("CO-01", "q")["answer"] is None


def test_greeting_on_an_office_page_is_not_sent_to_staff(monkeypatch, llm):
    terms = {"found": True, "company_id": "CO-01", "deductible_sar": 2000, "clauses": [DEDUCTIBLE.model_dump()]}
    monkeypatch.setattr(tools, "get_policy_terms", lambda cid: terms)
    llm([_msg(calls=[("get_policy_terms", {})]), _msg("هلا! كيف أقدر أساعدك؟")])
    r = agent.run(ChatRequest(company_id="CO-01", message="هلا"))
    assert not r.needs_staff and r.clauses == []


def test_policy_value_without_a_clause_is_sent_back(monkeypatch, llm):
    terms = {"found": True, "company_id": "CO-01", "deductible_sar": 2000, "clauses": [DEDUCTIBLE.model_dump()]}
    monkeypatch.setattr(tools, "get_policy_terms", lambda cid: terms)
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": NONE}))
    fake = llm([_msg(calls=[("get_policy_terms", {})]), _msg("أقصى مبلغ تتحمله 2000 ريال."), _msg("أقصى مبلغ تتحمله 2,000 ريال «Policy §4.2».")])
    r = agent.run(ChatRequest(company_id="CO-01", message="لو صار حادث وأنا الغلطان كم بدفع؟"))
    assert r.clauses == [DEDUCTIBLE] and not r.needs_staff and len(fake.requests) == 3


def test_answer_without_search_gets_searched_in_code(monkeypatch, llm):
    cancel = Clause(ref="Policy §3.1 (p. 1)", text="3.1 يحق للمستأجر إلغاء الحجز مجانًا قبل 24 ساعة من وقت الاستلام.")
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": SearchResponse(answer="§3.1", clauses=[cancel], confidence=0.85)}))
    fake = llm([_msg(calls=[("get_policy_terms", {})]), _msg(calls=[("handoff_to_staff", {"reason": "?"})]),
                _msg("تواصل مع المكتب."), _msg("تقدر تلغي مجانًا قبل 24 ساعة من الاستلام «Policy §3.1».")])
    r = agent.run(ChatRequest(company_id="CO-01", message="اقدر الغي الحجز مجانا؟"))
    assert r.clauses == [cancel] and not r.needs_staff and "Policy §3.1" in fake.requests[3]["messages"][-1]["content"]


def test_wrong_clause_from_terms_is_replaced_by_the_search(monkeypatch, llm):
    early = Clause(ref="Policy §6.3 (p. 3)", text="6.3 في حال الإرجاع المبكر لا يسترد المستأجر قيمة الأيام المتبقية.")
    cancel = Clause(ref="Policy §3.1 (p. 1)", text="3.1 يحق للمستأجر إلغاء الحجز مجانًا قبل 24 ساعة من وقت الاستلام.")
    monkeypatch.setattr(tools, "get_policy_terms", lambda cid: {"found": True, "company_id": "CO-01", "clauses": [early.model_dump()]})
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": SearchResponse(answer="§3.1", clauses=[cancel], confidence=0.85)}))
    llm([_msg(calls=[("get_policy_terms", {})]), _msg("لا يمكن الإلغاء مجانًا «Policy §6.3»."),
         _msg("تقدر تلغي مجانًا قبل 24 ساعة من الاستلام «Policy §3.1».")])
    r = agent.run(ChatRequest(company_id="CO-01", message="اقدر الغي الحجز مجانا؟"))
    assert r.clauses == [cancel] and r.answer.startswith("تقدر")


def test_answer_without_search_and_nothing_found_goes_to_staff(monkeypatch, llm):
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": NONE}))
    llm([_msg(calls=[("get_policy_terms", {})]), _msg("ما عندنا معلومات عن التوصيل.")])
    r = agent.run(ChatRequest(company_id="CO-01", message="فيه توصيل للمطار؟"))
    assert r.needs_staff and "search_policy" in r.tools_used


def test_llm_tools_depend_on_context(llm):
    fake = llm([_msg("هلا")])
    agent.run(ChatRequest(message="هلا"))
    # Marketplace (no office, no rental): every office's terms, the car search tools, the TGA rules and tables.
    assert [t["function"]["name"] for t in fake.requests[0]["tools"]] == ["office_terms", "search_cars", "prepare_booking", "search_tga_rules", "search_regulations"]
    assert fake.requests[0]["tool_choice"] == "auto"


def test_llm_must_check_the_policy_first_on_an_office_page(monkeypatch, llm):
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": NONE}))
    fake = llm([_msg(calls=[("get_policy_terms", {})]), _msg(calls=[("search_policy", {"question": "توصيل للمطار"})]),
                _msg("ما لقيت بند، موظف المكتب بيأكد لك.")])
    r = agent.run(ChatRequest(company_id="CO-01", message="فيه توصيل للمطار؟"))
    assert fake.requests[0]["tool_choice"]["function"]["name"] == "get_policy_terms"
    assert [q["tool_choice"] for q in fake.requests[1:]] == ["auto", "auto"] and r.needs_staff


def test_handoff_tool_sets_needs_staff(monkeypatch, llm):
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": NONE}))
    llm([_msg(calls=[("get_policy_terms", {})]), _msg(calls=[("handoff_to_staff", {"reason": "not in policy"})]), _msg("موظف المكتب بيأكد لك.")])
    r = agent.run(ChatRequest(company_id="CO-01", message="فيه كرسي أطفال؟"))
    assert r.needs_staff and "handoff_to_staff" in r.tools_used


def test_llm_failure_falls_back_to_policy_search(monkeypatch):
    monkeypatch.setattr(settings, "llm_api_key", "test-key")
    monkeypatch.setattr(agent, "_openai", lambda: (_ for _ in ()).throw(RuntimeError("401")))
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": FOUND}))
    r = agent.run(ChatRequest(company_id="CO-01", message="كم التحمل"))
    assert r.clauses == [DEDUCTIBLE] and r.tools_used == ["search_policy"]


def test_llm_loop_is_bounded(monkeypatch, llm):
    monkeypatch.setattr(clients, "policy_search", fake_search({"CO-01": FOUND}))
    llm([_msg(calls=[("search_policy", {"question": "q"})])] * settings.agent_max_steps)
    r = agent.run(ChatRequest(company_id="CO-01", message="q"))
    assert r.needs_staff and len(r.tools_used) == settings.agent_max_steps


def test_tga_article_is_listed_once_not_once_per_office():
    from ajeer_contracts.policy import Clause

    from app.agent.agent import _Collector

    col = _Collector()
    col.clauses = [Clause(ref="لائحة تأجير السيارات الخاصة §35 (p. 1)", text="المادة 35")]
    col.terms_clauses = [Clause(ref=f"{o} — لائحة تأجير السيارات الخاصة §{n}", text=f"المادة {n}")
                         for o in ("شركة 76", "النايف", "كار 1") for n in (35, 42)]
    col.terms_clauses.append(Clause(ref="مكتب الريم — Policy §4.2", text="4.2 نسبة التحمل 2,000 ريال"))
    col.attach_cited("المادة §35 و§42، ومكتب الريم §4.2")
    assert [c.ref for c in col.clauses] == ["لائحة تأجير السيارات الخاصة §35 (p. 1)", "شركة 76 — لائحة تأجير السيارات الخاصة §42",
                                            "مكتب الريم — Policy §4.2"]


def test_office_id_is_shown_as_its_name(monkeypatch):
    from types import SimpleNamespace

    from app import db
    from app.agent.agent import _ids_to_names

    monkeypatch.setattr(db, "list_companies", lambda: [SimpleNamespace(company_id="CO-11", name="شركة 76 لتأجير السيارات")])
    assert _ids_to_names("دخل الشهر من مكتب CO-11 هو 100 ريال") == "دخل الشهر من شركة 76 لتأجير السيارات هو 100 ريال"
    assert _ids_to_names("ما فيه مكتب هنا") == "ما فيه مكتب هنا"


def test_office_staff_cannot_ask_another_offices_income(monkeypatch):
    from types import SimpleNamespace

    from ajeer_contracts.gateway import ChatRequest, Role

    from app import db
    from app.agent import agent
    from app.auth import User

    monkeypatch.setattr(db, "list_companies", lambda: [SimpleNamespace(company_id="CO-11", name="شركة 76 لتأجير السيارات"),
                                                        SimpleNamespace(company_id="CO-12", name="النايف لتأجير السيارات")])
    staff = User(user_id="U-120", role=Role.office, company_id="CO-12")
    res = agent.run(ChatRequest(message="كم دخل شركة 76 هالشهر؟"), staff)
    assert "ما أقدر" in res.answer and "شركة 76" in res.answer and res.tools_used == []
    assert agent._other_office("كم دخلنا هالشهر؟", "CO-12") is None
    assert agent._other_office("كم أرباح مكتبي النايف؟", "CO-12") is None  # their own office


def test_office_staff_asking_about_another_offices_booking(monkeypatch):
    from types import SimpleNamespace

    from ajeer_contracts.gateway import ChatRequest, Role

    from app import db
    from app.agent import agent
    from app.auth import User

    monkeypatch.setattr(db, "list_companies", lambda: [SimpleNamespace(company_id="CO-12", name="النايف لتأجير السيارات")])
    monkeypatch.setattr(db, "get_rental", lambda rid: SimpleNamespace(company_id="CO-11"))
    staff = User(user_id="U-120", role=Role.office, company_id="CO-12")
    res = agent.run(ChatRequest(message="وش لقى الفحص في الحجز R-2026-0005؟"), staff)
    assert "مو من حجوزات النايف" in res.answer and res.tools_used == []
