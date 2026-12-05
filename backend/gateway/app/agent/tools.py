"""Agent tools. Each tool wraps one client call. The LLM never computes money or decides liability."""

TOOL_SPECS = [
    {
        "name": "inspect_damage",
        "description": "Detect damage in a photo the renter sent. Returns part, type, severity, confidence. Informational: never opens a claim.",
        "input": {"rental_id": "str", "view": "View", "photo_url": "str"},
        "calls": "clients.vision_inspect",
    },
    {
        "name": "search_policy",
        "description": "Answer a question from the company policy with cited clauses.",
        "input": {"company_id": "str", "question": "str"},
        "calls": "clients.policy_search",
    },
    {
        "name": "decide_liability",
        "description": "Decide who pays for a damage given the insurance type and fault.",
        "input": {"rental_id": "str", "damage_id": "str", "fault": "Fault"},  # agent: fault=unknown unless a Najm report exists
        "calls": "clients.decision_decide",
    },
    {
        "name": "estimate_cost",
        "description": "Estimate the repair cost range in SAR for a damage.",
        "input": {"damage_id": "str"},
        "calls": "clients.decision_estimate",
    },
    {
        "name": "calc_fees",
        "description": "Calculate the fee for extending, returning early or returning late.",
        "input": {"rental_id": "str", "kind": "FeeKind", "days": "int", "hours": "int"},
        "calls": "clients.decision_fees",
    },
]


def inspect_damage(rental_id: str, view: str, photo_url: str) -> dict:
    raise NotImplementedError


def search_policy(company_id: str, question: str) -> dict:
    raise NotImplementedError


def decide_liability(rental_id: str, damage_id: str, fault: str) -> dict:
    raise NotImplementedError


def estimate_cost(damage_id: str) -> dict:
    raise NotImplementedError


def calc_fees(rental_id: str, kind: str, days: int = 0, hours: int = 0) -> dict:
    raise NotImplementedError
