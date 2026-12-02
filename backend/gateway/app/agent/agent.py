"""Orchestrator agent "Ask AJEER" — Member 4.

One LLM with tool calling. Rental context (contract, office, insurance type) is loaded before the first turn.
Rules:
  - every answer cites a clause or sets needs_staff=True
  - low confidence -> ask for another photo or escalate to staff
  - amounts are estimates until staff confirms (is_estimate=True)
"""

from ajeer_contracts.gateway import ChatRequest, ChatResponse

SYSTEM_PROMPT = """TODO"""


def load_context(rental_id: str) -> dict:
    """Rental + policy terms the agent needs before answering."""
    raise NotImplementedError


def run(req: ChatRequest) -> ChatResponse:
    """Run the tool-calling loop and return the final answer."""
    raise NotImplementedError
