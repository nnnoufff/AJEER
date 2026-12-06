"""Persistent vector index (ChromaDB) for policy clauses.

One collection per embedding model (vector sizes differ). Each vector carries metadata:
company_id, policy_id, doc_id, doc_name, doc_type, page, clause_no, ref.
Every query filters on company_id, and results are checked again after the query (defence in depth).
"""

import hashlib
import logging
import threading

from app.core import store
from app.core.embeddings import EmbeddingUnavailable, get_embedder

log = logging.getLogger(__name__)
_lock = threading.Lock()
_client = None


def _chroma():
    global _client
    with _lock:
        if _client is None:
            try:
                import chromadb
                from chromadb.config import Settings as ChromaSettings
            except ImportError as e:
                raise EmbeddingUnavailable("chromadb is not installed (pip install -r requirements-ml.txt).") from e
            path = store.root() / "chroma"
            path.mkdir(parents=True, exist_ok=True)
            _client = chromadb.PersistentClient(path=str(path), settings=ChromaSettings(anonymized_telemetry=False))
        return _client


def reset_client() -> None:
    """Tests: forget the client (e.g. after changing POLICY_INDEX_DIR)."""
    global _client
    with _lock:
        _client = None


def _collection():
    name = get_embedder().name
    slug = "".join(c if c.isalnum() else "_" for c in name.split("/")[-1])[:40]
    cname = f"clauses_{slug}_{hashlib.sha1(name.encode()).hexdigest()[:8]}"
    return _chroma().get_or_create_collection(cname, metadata={"hnsw:space": "cosine", "model": name})


def add(company_id: str, clauses: list[dict]) -> None:
    if not clauses:
        return
    col = _collection()
    vecs = get_embedder().embed_passages([store.search_text(c) for c in clauses])
    col.upsert(
        ids=[c["id"] for c in clauses],
        embeddings=vecs,
        documents=[c["text"] for c in clauses],
        metadatas=[
            {
                "company_id": company_id,
                "policy_id": c["policy_id"],
                "doc_id": c["doc_id"],
                "doc_name": c["doc_name"],
                "doc_type": c["doc_type"],
                "page": int(c["page"]),
                "clause_no": c.get("clause_no") or "",
                "ref": c["ref"],
            }
            for c in clauses
        ],
    )


def delete_ids(ids: list[str]) -> None:
    if ids:
        _collection().delete(ids=ids)


def ids_for(company_id: str) -> list[str]:
    return _collection().get(where={"company_id": company_id}, include=[])["ids"]


def query(company_id: str, question: str, n: int) -> list[tuple[str, float]]:
    """[(clause_id, cosine similarity)] best first, only from this company."""
    if n <= 0:
        return []
    col = _collection()
    res = col.query(
        query_embeddings=[get_embedder().embed_query(question)],
        n_results=n,
        where={"company_id": company_id},
        include=["metadatas", "distances"],
    )
    out = []
    for cid, meta, dist in zip(res["ids"][0], res["metadatas"][0], res["distances"][0]):
        if meta.get("company_id") != company_id:  # must never happen; never leak another company's clause
            log.error("vector index returned a clause of %s for %s", meta.get("company_id"), company_id)
            continue
        out.append((cid, 1.0 - float(dist)))
    return out
