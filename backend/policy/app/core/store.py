"""File storage for the policy service, one folder per kind under POLICY_INDEX_DIR:

  terms/<company_id>.json            PolicyTerms (GET /terms)
  terms/<company_id>.evidence.json   field -> {value, ref, quote}: where each extracted value came from
  clauses/<company_id>.json          every indexed clause of the company (BM25 corpus, source of truth)
  chroma/                            vector index (see vectors.py)

Writes are atomic (temp file + rename). Every path is built from a validated company_id.
"""

import json
import os
import re
import tempfile
import threading
from pathlib import Path

from app.config import settings
from app.core import converted

_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_lock = threading.RLock()

DOC_TYPES = {
    # doc_type: label used in citations
    "company_policy": "Policy",  # the rental company's own terms / agreement (POST /policies)
    "comprehensive_insurance": "Insurance terms",
    "compulsory_insurance": "Compulsory insurance policy",
    "tga_regulation": "TGA regulation",
    "violation_table": "Violation table",  # fines and penalties by violation (a table, not clauses)
    "rental_contract": "Rental contract",  # a company's contract template/form (not its general terms)
}


class InvalidCompanyId(ValueError):
    pass


def check_company_id(company_id: str) -> str:
    if not isinstance(company_id, str) or not _ID.match(company_id):
        raise InvalidCompanyId(f"Invalid company_id {company_id!r}: use letters, digits, '-' or '_' (e.g. CO-01).")
    return company_id


def root() -> Path:
    return Path(settings.index_dir)


def _path(kind: str, company_id: str, suffix: str = ".json") -> Path:
    return root() / kind / f"{check_company_id(company_id)}{suffix}"


def read_json(path: Path):
    with _lock:
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data) -> None:
    with _lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=1)
            os.replace(tmp, path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise


def terms_path(company_id: str) -> Path:
    return _path("terms", company_id)


def evidence_path(company_id: str) -> Path:
    return _path("terms", company_id, ".evidence.json")


def clauses_path(company_id: str) -> Path:
    return _path("clauses", company_id)


def load_clauses(company_id: str) -> dict:
    """{"company_id", "documents": {doc_id: {...}}, "clauses": [...], "version": int}."""
    data = read_json(clauses_path(company_id))
    return data or {"company_id": company_id, "documents": {}, "clauses": [], "version": 0}


def save_clauses(company_id: str, data: dict) -> None:
    data["version"] = int(data.get("version", 0)) + 1
    write_json(clauses_path(company_id), data)


def search_text(clause: dict) -> str:
    """What is searched (BM25 and embeddings): the parent heading title, then the verbatim clause text.
    A converted violation block is matched on its compact form (see converted.search_text); the full block is cited."""
    ctx = clause.get("context")
    body = converted.search_text(clause["text"]) if converted.is_block(clause["text"]) else clause["text"]
    return f"{ctx}\n{body}" if ctx else body
