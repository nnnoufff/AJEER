"""Orchestrator agent "Ask AJEER" — Member 4.

One LLM with tool calling. Context is loaded before the first turn:
  - before booking (no rental_id): the company policy only
  - during a rental: the rental, its contract and the company policy
Rules:
  - every answer cites a clause or sets needs_staff=True
  - low confidence -> ask for another photo or escalate to staff
  - amounts are estimates until staff confirms (is_estimate=True)
  - a scratch photo during the rental gets a preliminary range and the cited clause, for information only:
    the agent NEVER opens a claim and never changes any status (a formal in-rental incident report is out of scope)
  - the LLM never computes money or decides liability: tools do
"""

from ajeer_contracts.gateway import ChatRequest, ChatResponse

SYSTEM_PROMPT = """TODO"""


def load_context(company_id: str, rental_id: str | None = None) -> dict:
    """Company policy terms (clients.policy_terms), plus the rental (db.get_rental) when rental_id is given."""
    raise NotImplementedError


def run(req: ChatRequest) -> ChatResponse:
    """Run the tool-calling loop and return the final answer."""
    raise NotImplementedError
