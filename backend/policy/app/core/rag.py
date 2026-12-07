"""Policy RAG — Member 2.

Index:    text -> clauses (segment.py) -> clause store (BM25 corpus) + Chroma vectors (if EMBEDDING_MODEL is set).
Retrieve: hybrid ranking, always inside one company:
            1. BM25 (Okapi, k1=1.5, b=0.75) over the company's clauses, Arabic-normalised tokens
               (query words are expanded to corpus words that share a 4+ letter prefix).
            2. Semantic: cosine similarity of multilingual embeddings (Chroma, filtered by company_id).
            3. Fusion: Reciprocal Rank Fusion, score = sum over both lists of 1 / (60 + rank). Ties -> higher BM25.
Answer:   a clause is evidence only if it covers the question's informative words (IDF-weighted coverage
          >= POLICY_MIN_TERM_COVERAGE) or its cosine similarity >= POLICY_MIN_SEMANTIC_SCORE.
          No evidence -> low confidence, no clauses. Otherwise an LLM answer checked against the clauses
          (LLM_API_KEY set) or an extractive answer that quotes the clause.
"""

import logging
import math
import re
import threading
import uuid
from dataclasses import dataclass, field

from ajeer_contracts.common import Clause
from ajeer_contracts.policy import SearchResponse

from app.config import settings
from app.core import converted, embeddings, llm, store, vectors
from app.core.segment import ref_for, segment
from app.core.textnorm import for_search, is_arabic, numbers_in, tokenize, tokens_match

log = logging.getLogger(__name__)

RRF_K = 60
LOW_CONFIDENCE = 0.15  # returned with no clauses when nothing in the policy supports an answer


class PolicyNotFound(LookupError):
    pass


# ---------------------------------------------------------------- chunking + indexing


def chunk_policy(text: str, label: str = "Policy") -> list[Clause]:
    """Split a policy into clauses, keeping each clause's reference (e.g. 'Policy §4.2 (p. 3)')."""
    return [Clause(ref=ref_for(label, s), text=s.text) for s in segment(text)]


def index_policy(
    company_id: str,
    text: str,
    doc_name: str = "policy",
    doc_type: str = "company_policy",
    doc_id: str | None = None,
    label: str | None = None,
) -> str:
    """Chunk, embed and store a policy in the vector index. Returns policy_id.

    A scope has one document per doc_id (default: the doc_type), so indexing a new one replaces the previous one.
    Pass a distinct doc_id to keep several documents of one type side by side (e.g. two versions of a regulation),
    and label to tell their citations apart (default: the label of the doc_type).
    """
    store.check_company_id(company_id)
    if doc_type not in store.DOC_TYPES:
        raise ValueError(f"Unknown doc_type {doc_type!r}; use one of {sorted(store.DOC_TYPES)}.")
    label = label or store.DOC_TYPES[doc_type]
    if doc_id is not None and not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", doc_id):
        raise ValueError(f"Invalid doc_id {doc_id!r}: use letters, digits, '.', '-' or '_'.")
    segs = segment(text)
    if not segs:
        raise ValueError("The policy text has no clauses to index.")
    policy_id = f"P-{uuid.uuid4().hex[:10].upper()}"
    doc_id = doc_id or doc_type
    new = [
        {
            "id": f"{company_id}:{policy_id}:{s.ordinal:04d}",
            "policy_id": policy_id,
            "doc_id": doc_id,
            "doc_name": doc_name,
            "doc_type": doc_type,
            "page": s.page,
            "clause_no": s.number,
            "ref": ref_for(label, s),
            "text": s.text,
            "context": s.context,
            "ordinal": s.ordinal,
        }
        for s in segs
    ]
    with _index_lock:
        data = store.load_clauses(company_id)
        old_ids = [c["id"] for c in data["clauses"] if c["doc_id"] == doc_id]
        if embeddings.semantic_enabled():  # vectors first: if embedding fails nothing has changed
            vectors.add(company_id, new)
            if old_ids:
                vectors.delete_ids(old_ids)
        data["clauses"] = [c for c in data["clauses"] if c["doc_id"] != doc_id] + new
        data["documents"][doc_id] = {
            "policy_id": policy_id,
            "doc_name": doc_name,
            "doc_type": doc_type,
            "pages": max(s.page for s in segs),
            "clauses": len(new),
        }
        store.save_clauses(company_id, data)
        _synced.pop(company_id, None)
    log.info("indexed %s for %s: %d clauses (%s)", doc_name, company_id, len(new), policy_id)
    return policy_id


_index_lock = threading.RLock()
_synced: dict[str, tuple[int, str]] = {}  # company -> (store version, model) whose vectors are known complete


def _sync_vectors(company_id: str, data: dict) -> None:
    """Embed clauses indexed before semantic search was enabled (or with another model); drop stale vectors."""
    key = (data["version"], embeddings.get_embedder().name)
    if _synced.get(company_id) == key:
        return
    with _index_lock:
        have = set(vectors.ids_for(company_id))
        want = {c["id"]: c for c in data["clauses"]}
        missing = [c for cid, c in want.items() if cid not in have]
        stale = [cid for cid in have if cid not in want]
        if missing:
            log.info("embedding %d clause(s) missing from the vector index for %s", len(missing), company_id)
            vectors.add(company_id, missing)
        if stale:
            vectors.delete_ids(stale)
        _synced[company_id] = key


# ---------------------------------------------------------------- retrieval


@dataclass
class Hit:
    clause: dict
    pos: int = 0  # position in the company corpus
    bm25: float = 0.0
    semantic: float | None = None
    rrf: float = 0.0
    coverage: float = 0.0
    ranks: dict = field(default_factory=dict)

    def as_clause(self) -> Clause:
        return Clause(ref=self.clause["ref"], text=self.clause["text"])


class _Corpus:
    """BM25 index of one company's clauses (rebuilt when the store version changes)."""

    def __init__(self, clauses: list[dict]):
        from rank_bm25 import BM25Okapi

        self.clauses = clauses
        self.docs = [tokenize(store.search_text(c)) for c in clauses]
        self.sets = [set(d) for d in self.docs]
        self.df: dict[str, int] = {}
        for s in self.sets:
            for t in s:
                self.df[t] = self.df.get(t, 0) + 1
        self.bm25 = BM25Okapi(self.docs) if any(self.docs) else None

    def expand(self, q: list[str]) -> list[str]:
        out = list(q)
        for t in q:
            if t not in self.df:
                out += [v for v in self.df if tokens_match(t, v)]
        return out

    def idf(self, token: str) -> float:
        n = len(self.clauses)
        df = self.df.get(token)
        if df is None:
            df = sum(1 for s in self.sets if any(tokens_match(token, v) for v in s))
        return math.log((n - df + 0.5) / (df + 0.5) + 1)

    def coverage(self, q: list[str], i: int) -> float:
        """IDF-weighted share of the question's words found in clause i (rare words count more)."""
        q = list(dict.fromkeys(q))
        if not q:
            return 0.0
        total = sum(self.idf(t) for t in q)
        got = sum(self.idf(t) for t in q if any(tokens_match(t, v) for v in self.sets[i]))
        return got / total if total else 0.0


_corpora: dict[str, tuple[int, _Corpus]] = {}


def _corpus(company_id: str, data: dict) -> _Corpus:
    cached = _corpora.get(company_id)
    if cached and cached[0] == data["version"]:
        return cached[1]
    corpus = _Corpus(data["clauses"])
    _corpora[company_id] = (data["version"], corpus)
    return corpus


def search(company_id: str, question: str, top_k: int) -> list[Hit]:
    """Scored hits for one company, best first."""
    store.check_company_id(company_id)
    data = store.load_clauses(company_id)
    if not data["clauses"]:
        raise PolicyNotFound(f"No policy has been uploaded for company {company_id}.")
    corpus = _corpus(company_id, data)
    q = tokenize(question)
    depth = max(20, 4 * top_k)
    hits = {i: Hit(c, pos=i) for i, c in enumerate(corpus.clauses)}

    lists: list[list[int]] = []
    if corpus.bm25 is not None and q:
        scores = corpus.bm25.get_scores(corpus.expand(q))
        ranked = sorted((i for i in range(len(scores)) if scores[i] > 0), key=lambda i: -scores[i])[:depth]
        for i in range(len(scores)):
            hits[i].bm25 = float(scores[i])
        lists.append(ranked)
        for r, i in enumerate(ranked, start=1):
            hits[i].ranks["bm25"] = r

    if embeddings.semantic_enabled():
        _sync_vectors(company_id, data)
        pos = {c["id"]: i for i, c in enumerate(corpus.clauses)}
        sem = [(pos[cid], sim) for cid, sim in vectors.query(company_id, question, min(depth, len(pos))) if cid in pos]
        for r, (i, sim) in enumerate(sem, start=1):
            hits[i].semantic = sim
            hits[i].ranks["semantic"] = r
        lists.append([i for i, _ in sem])

    for ranked in lists:
        for r, i in enumerate(ranked, start=1):
            hits[i].rrf += 1.0 / (RRF_K + r)
    candidates = [h for h in hits.values() if h.rrf > 0]
    candidates.sort(key=lambda h: (-h.rrf, -h.bm25, h.clause["ordinal"]))
    top = candidates[:top_k]
    for h in top:
        h.coverage = corpus.coverage(q, h.pos)
    return top


def retrieve(company_id: str, question: str, top_k: int) -> list[Clause]:
    """Return the top_k clauses most relevant to the question (only from this company)."""
    return [h.as_clause() for h in search(company_id, question, top_k)]


# ---------------------------------------------------------------- answering


def is_lexical_evidence(h: Hit) -> bool:
    """The clause contains the question's informative words: strong enough to answer by quoting it."""
    return h.coverage >= settings.min_term_coverage


def is_semantic_candidate(h: Hit) -> bool:
    """Close in meaning (e.g. an English question about an Arabic clause). Measured on multilingual-e5-base, cosine
    scores of relevant and unrelated clauses overlap (about 0.77-0.86 vs 0.73-0.79), so similarity alone never
    confirms an answer: the LLM must confirm it (and pass validate_answer), otherwise it is low confidence."""
    return h.semantic is not None and h.semantic >= settings.min_semantic_score


SEMANTIC_ONLY_CONFIDENCE = 0.3  # closest clauses by meaning, not confirmed (no LLM): needs staff


def _semantic_only(question: str, hits: list[Hit]) -> SearchResponse:
    refs = "، ".join(h.clause["ref"] for h in hits)
    if is_arabic(question):
        msg = f"ما لقيت بندًا يجاوب على هذا السؤال بشكل صريح. أقرب البنود له: {refs}. يحتاج تأكيد من موظف الفرع."
    else:
        msg = f"No clause answers this question explicitly. Closest clauses: {refs}. Please confirm with branch staff."
    return SearchResponse(answer=msg, clauses=[h.as_clause() for h in hits], confidence=SEMANTIC_ONLY_CONFIDENCE)


def _strength(h: Hit) -> float:
    return min(1.0, h.coverage)


_SENT = re.compile(r"(?<=[.!?؟؛:])\s+|\n+")


def _best_quote(question: str, text: str) -> str:
    """The sentence(s) of the clause that best match the question, verbatim."""
    q = set(tokenize(question))
    sents = [s.strip() for s in _SENT.split(text) if s.strip()]
    if not sents:
        return text.strip()
    scored = [(sum(1 for t in q if any(tokens_match(t, v) for v in tokenize(s))), -i, s) for i, s in enumerate(sents)]
    best = max(scored)
    if best[0] == 0:
        quote = text.strip()
    else:
        i = -best[1]
        quote = sents[i]
        if len(quote) < 60 and i + 1 < len(sents):  # a heading or label: add what follows
            quote = f"{quote} {sents[i + 1]}"
    return quote if len(quote) <= 500 else quote[:500].rsplit(" ", 1)[0] + " …"


def _not_found(question: str) -> SearchResponse:
    if is_arabic(question):
        msg = "ما لقيت بندًا في سياسة الشركة يجاوب على هذا السؤال. تواصل مع موظف الفرع للتأكد."
    else:
        msg = "The company policy has no clause that answers this question. Please check with branch staff."
    return SearchResponse(answer=msg, clauses=[], confidence=LOW_CONFIDENCE)


def _extractive(question: str, hits: list[Hit]) -> SearchResponse:
    top = hits[0]
    quote = converted.answer_quote(top.clause["text"]) if converted.is_block(top.clause["text"]) else _best_quote(question, top.clause["text"])
    ref = top.clause["ref"]
    text = f"حسب {ref}: «{quote}»" if is_arabic(question) else f"According to {ref}: “{quote}”"
    return SearchResponse(
        answer=text, clauses=[h.as_clause() for h in hits], confidence=round(0.5 + 0.35 * _strength(top), 2)
    )


_INSURANCE_TERMS = {
    "comprehensive": re.compile(r"comprehensive|شامل"),
    "third_party": re.compile(r"third[ -]party|ضد الغير|الطرف الثالث|طرف ثالث"),
}


def validate_answer(answer_text: str, cited: list[dict]) -> str | None:
    """Why an LLM answer is not supported by its cited clauses, or None if it is.

    Every number in the answer must appear in a cited clause (or its reference), and an insurance type named in
    the answer must be named in a cited clause. This blocks invented amounts, computed totals and wrong cover types.
    """
    if not cited:
        return "no clause cited"
    evidence = " ".join(c["text"] + " " + c["ref"] for c in cited)
    allowed = numbers_in(evidence)
    extra = sorted(n for n in numbers_in(answer_text) if n not in allowed)
    if extra:
        return f"numbers not in the cited clauses: {extra}"
    norm_answer, norm_evidence = for_search(answer_text), for_search(evidence)
    for name, pat in _INSURANCE_TERMS.items():
        if pat.search(norm_answer) and not pat.search(norm_evidence):
            return f"insurance type '{name}' not in the cited clauses"
    return None


def _llm_answer(question: str, hits: list[Hit]) -> SearchResponse | None:
    """LLM answer from these clauses, kept only if every cited id was retrieved and validate_answer passes.
    None = LLM off, failed or rejected; a not-supported verdict returns the not-found answer."""
    if not llm.enabled():
        return None
    res = llm.grounded_answer(question, [h.clause for h in hits])
    if res is None:
        return None
    if not res["supported"]:
        return _not_found(question)
    by_id = {h.clause["id"]: h for h in hits}
    cited = [by_id[c] for c in dict.fromkeys(res["cited"]) if c in by_id]
    problem = validate_answer(res["answer"], [h.clause for h in cited])
    if problem is None and len(cited) == len(set(res["cited"])):
        lexical = [h for h in cited if is_lexical_evidence(h)]
        conf = round(0.6 + 0.35 * max(_strength(h) for h in lexical), 2) if lexical else 0.6
        return SearchResponse(answer=res["answer"], clauses=[h.as_clause() for h in cited], confidence=min(0.95, conf))
    log.warning("LLM answer rejected (%s)", problem or "cited a clause that was not retrieved")
    return None


def answer(company_id: str, question: str, top_k: int = 3) -> SearchResponse:
    """Answer only from retrieved clauses and cite them. Low confidence when nothing relevant is found.

    confidence: 0.62-0.85 quoted clause with the question's words · 0.6-0.95 LLM answer validated against its
    clauses · 0.3 closest clauses by meaning only (not confirmed) · 0.15 nothing relevant (no clauses).
    Anything below 0.5 means: do not rely on it, hand over to staff.
    """
    top_k = max(1, min(int(top_k or 3), 10))
    hits = search(company_id, question, top_k)
    lexical = [h for h in hits if is_lexical_evidence(h)]
    semantic = sorted(
        (h for h in hits if not is_lexical_evidence(h) and is_semantic_candidate(h)), key=lambda h: -h.semantic
    )
    if not lexical and not semantic:
        return _not_found(question)
    llm_res = _llm_answer(question, lexical + semantic)
    if llm_res is not None:
        return llm_res
    if lexical:
        return _extractive(question, lexical)
    return _semantic_only(question, semantic[:2])
