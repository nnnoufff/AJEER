"""Policy RAG — Member 2."""

from ajeer_contracts.common import Clause
from ajeer_contracts.policy import SearchResponse


def chunk_policy(text: str) -> list[Clause]:
    """Split a policy into clauses, keeping each clause's reference (e.g. 'Policy §4.2')."""
    raise NotImplementedError


def index_policy(company_id: str, text: str) -> str:
    """Chunk, embed and store a policy in the vector index. Returns policy_id."""
    raise NotImplementedError


def retrieve(company_id: str, question: str, top_k: int) -> list[Clause]:
    """Return the top_k clauses most relevant to the question."""
    raise NotImplementedError


def answer(company_id: str, question: str, top_k: int = 3) -> SearchResponse:
    """Answer only from retrieved clauses and cite them. Low confidence when nothing relevant is found."""
    raise NotImplementedError
