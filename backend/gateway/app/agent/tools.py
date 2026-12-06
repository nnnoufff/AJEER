"""Agent tools. Each tool wraps one client call. The LLM never computes money or decides liability.

Policy answers come from the policy service (Member 2): every confident answer carries clauses; a weak or missing
answer returns found=False and needs_staff=True, so the agent hands over to the office instead of guessing.
"""

from ajeer_contracts.policy import SearchRequest

from app import clients
from app.config import settings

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


def search_cars(start_at: str, end_at: str, city: str | None = None, category: str | None = None, max_daily_rate_sar: float | None = None) -> dict:
    raise NotImplementedError


def prepare_booking(car_id: str, start_at: str, end_at: str) -> dict:
    raise NotImplementedError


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


def search_regulations(question: str) -> dict:
    """Both TGA tables (private car, apps); the best confident result first."""
    results = [_search(scope, question) for scope in settings.tga_scopes]
    results.sort(key=lambda r: (r["found"], r.get("confidence", 0)), reverse=True)
    best = results[0] if results else {"found": False, "needs_staff": True, "clauses": []}
    return {**best, "unverified": True, "note": "TGA fines come from a table not checked against the official text."}


def decide_liability(rental_id: str, damage_id: str) -> dict:
    raise NotImplementedError


def calc_fees(rental_id: str, kind: str, days: int = 0, hours: int = 0) -> dict:
    raise NotImplementedError
