"""Orchestrator agent "Ask AJEER" — Member 4.

One LLM with tool calling. Text or voice: the browser turns speech into text (chat/useVoice.js),
so the agent always receives text. Context loaded before the first turn:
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
"""

from ajeer_contracts.gateway import ChatRequest, ChatResponse

SYSTEM_PROMPT = """TODO"""


def load_context(company_id: str | None = None, rental_id: str | None = None) -> dict:
    """Office policy terms (clients.policy_terms) when company_id is given, plus the rental (db.get_rental)."""
    raise NotImplementedError


def run(req: ChatRequest) -> ChatResponse:
    """Run the tool-calling loop and return the final answer (with offers / booking_draft when searching)."""
    raise NotImplementedError
