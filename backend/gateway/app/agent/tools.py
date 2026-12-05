"""Agent tools. Each tool wraps one client call. The LLM never computes money or decides liability."""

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


def search_policy(company_id: str, question: str) -> dict:
    raise NotImplementedError


def decide_liability(rental_id: str, damage_id: str) -> dict:
    raise NotImplementedError


def calc_fees(rental_id: str, kind: str, days: int = 0, hours: int = 0) -> dict:
    raise NotImplementedError
