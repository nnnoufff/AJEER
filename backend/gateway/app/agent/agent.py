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

Wired today: the policy tools (search_policy, get_policy_terms, search_regulations).
search_cars, prepare_booking, inspect_damage, decide_liability and calc_fees join when db.py is done.
Without LLM_API_KEY (or when the API fails) the agent answers from the policy search alone.
"""

import json
import logging
import re

from ajeer_contracts.common import Clause
from ajeer_contracts.gateway import ChatRequest, ChatResponse

from app import db
from app.agent import tools
from app.config import settings

log = logging.getLogger("gateway.agent")

SYSTEM_PROMPT = """You are "اسأل أجير" (Ask AJEER), the assistant of AJEER, a Saudi car-rental marketplace.
Reply in the user's language; for Arabic use clear Gulf-friendly Arabic. Keep answers short (2-4 sentences).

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
}


def load_context(company_id: str | None = None, rental_id: str | None = None) -> dict:
    """Office policy terms (clients.policy_terms) when company_id is given, plus the rental (db.get_rental)."""
    ctx: dict = {"company_id": company_id, "rental_id": rental_id, "terms": None, "rental": None}
    if company_id:
        terms = tools.get_policy_terms(company_id)
        ctx["terms"] = terms if terms.get("found") else None
    if rental_id:
        try:
            ctx["rental"] = db.get_rental(rental_id).model_dump(mode="json")
        except NotImplementedError:
            pass  # database not wired yet: the agent still answers from the policy
        except Exception as e:  # noqa: BLE001 — context is optional; never fail the chat on it
            log.warning("rental %s not loaded: %s", rental_id, e)
    return ctx


def _tool_specs(ctx: dict) -> list[dict]:
    names = ["search_regulations"]
    if ctx["company_id"]:
        names = ["search_policy", "get_policy_terms", "handoff_to_staff", *names]
    return [{"type": "function", "function": {"name": n, **_FN[n]}} for n in names]


def _call_tool(name: str, args: dict, ctx: dict) -> dict:
    # company_id always comes from the request, never from the model: it can only read the current office.
    if name == "search_policy":
        return tools.search_policy(ctx["company_id"], str(args.get("question", "")))
    if name == "get_policy_terms":
        return tools.get_policy_terms(ctx["company_id"])
    if name == "search_regulations":
        return tools.search_regulations(str(args.get("question", "")))
    if name == "handoff_to_staff":
        return {"ok": True, "needs_staff": True}
    return {"error": f"unknown tool {name}"}


def _context_note(ctx: dict) -> str:
    parts = []
    if ctx["company_id"]:
        parts.append(f"Current office: {ctx['company_id']}.")
        if not ctx["terms"]:
            parts.append("This office has no policy uploaded yet: say the office staff will confirm.")
    else:
        parts.append("No office selected (marketplace). For an office's rules, ask the user to open that office's page.")
    if ctx["rental"]:
        r = ctx["rental"]
        parts.append(f"Current rental {r.get('id')}: status {r.get('status')}, from {r.get('start_at')} to {r.get('end_at')}.")
    return " ".join(parts)


_SECTION = re.compile(r"§\s*([\d.]+)")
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

    def add(self, name: str, result: dict):
        self.used.append(name)
        if name == "handoff_to_staff":
            self.handed_off = True
        if name in ("search_policy", "search_regulations") and not result.get("found"):
            self.search_missed = True
        if name == "search_regulations" and result.get("found"):
            self.regulations_found = True
            self.regulation_clauses += [Clause.model_validate(c) for c in result.get("clauses", [])]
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
            if set(_SECTION.findall(c.ref)) & cited and c not in self.clauses:
                self.clauses.append(c)

    def response(self, answer: str) -> ChatResponse:
        self.attach_cited(answer)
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
        return ChatResponse(answer=answer, clauses=self.clauses, tools_used=self.used, needs_staff=needs_staff)


# Without the LLM, only questions that name a violation or fine go to the TGA tables: a car search like
# "أبي سيارة بـ 200" otherwise matches a violation about refusing to rent (seen in testing).
_REGULATION_WORDS = ("مخالف", "غرام", "عقوب", "هيئة النقل", "الهيئة", "لائح", "نظام", "violation", "fine", "penalt", "tga")


def _is_regulation_question(text: str) -> bool:
    t = text.lower()
    return any(w in t for w in _REGULATION_WORDS)


def _without_llm(req: ChatRequest, ctx: dict) -> ChatResponse:
    """No API key or the API failed: answer straight from the policy search (a quoted clause or "ask the office")."""
    col = _Collector()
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
            return col.response("هذا المكتب ما رفع شروطه عندنا إلى الآن. موظف المكتب بيجاوبك.")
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


def _needs_search(question: str, ctx: dict, col: "_Collector") -> bool:
    """Every real question on an office page is checked against a policy search, even when the model answered from
    the extracted terms: in testing it answered "اقدر الغي الحجز مجانا؟" with "no" citing §6.3 (early return),
    while §3.1 allows free cancellation. Greetings and thanks are not searched."""
    return bool(ctx["company_id"] and "search_policy" not in col.used and not _is_small_talk(question))


def _with_llm(req: ChatRequest, ctx: dict) -> ChatResponse:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT + "\n" + _context_note(ctx)},
        {"role": "user", "content": req.message},
    ]
    specs = _tool_specs(ctx)
    col = _Collector()
    check = _Checker(req.message)
    retried = False
    for step in range(settings.agent_max_steps):
        # On an office page the first step reads the office's terms (with their clauses), so the model never
        # answers a policy question from its own knowledge (seen in testing: "فيه توصيل للمطار؟"). Reading the
        # terms is not a search: a greeting is not flagged for staff (a forced search for "هلا" found nothing).
        first = step == 0 and ctx["company_id"]
        choice = {"type": "function", "function": {"name": "get_policy_terms"}} if first else "auto"
        msg = _openai().chat.completions.create(
            model=settings.llm_model, messages=messages, tools=specs, tool_choice=choice, temperature=0.2,
        ).choices[0].message
        if not msg.tool_calls:
            answer = (msg.content or "").strip()
            col.attach_cited(answer)
            issues = check.problems(answer)
            if issues:
                if retried:
                    log.warning("agent answer failed checks twice, answering from the policy search: %s", issues)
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
                        return col.response("هذا المكتب ما رفع شروطه عندنا إلى الآن. موظف المكتب بيجاوبك.")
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
            result = _call_tool(call.function.name, args, ctx)
            col.add(call.function.name, result)
            check.add(call.function.name, result)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result, ensure_ascii=False)})
    out = col.response("ما قدرت أكمل الجواب. موظف المكتب بيساعدك.")
    out.needs_staff = True
    return out


def run(req: ChatRequest) -> ChatResponse:
    """Run the tool-calling loop and return the final answer (with offers / booking_draft when searching)."""
    ctx = load_context(req.company_id, req.rental_id)
    if settings.llm_api_key:
        try:
            return _with_llm(req, ctx)
        except Exception as e:  # noqa: BLE001 — any API failure falls back to the grounded answer
            log.error("OpenAI call failed, answering from the policy search: %s", e)
    return _without_llm(req, ctx)

