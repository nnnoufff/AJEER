"""Map policy text to the fixed PolicyTerms schema — Member 2.

Deterministic Arabic + English rules. A field is filled only when a clause states it explicitly (amounts need a
currency, ages need an age word, ...). Conflicting statements leave the field unknown (None). Nothing is guessed.
Each filled field keeps its evidence (clause ref + sentence): the clauses go into PolicyTerms.clauses and the
field -> evidence map is saved next to the terms (terms/<company_id>.evidence.json).

insurance_type is required by the shared contract. When the document does not state it unambiguously,
InsuranceTypeUndetermined is raised (the upload fails with 422) instead of assuming a type.
"""

import re

from ajeer_contracts.common import Clause, InsuranceType
from ajeer_contracts.policy import PolicyTerms

from app.core import store
from app.core.segment import Segment, ref_for, segment
from app.core.textnorm import for_search

LABEL = "Policy"


class InsuranceTypeUndetermined(ValueError):
    def __init__(self, company_id: str, found: list[dict]):
        kinds = sorted({f["value"] for f in found})
        why = f"both {' and '.join(kinds)} are mentioned" if kinds else "no insurance type is stated"
        super().__init__(f"Insurance type for {company_id} could not be determined from the document: {why}.")
        self.found = found


class TermsNotFound(LookupError):
    pass


# ---------------------------------------------------------------- patterns (on for_search() text)

_CUR = r"(?:sar|s\.r\.?|sr|riyals?|rials?|ريال|ريالات|ر\.?\s?س)"
_AMT = r"(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)"
_MONEY = re.compile(rf"(?:{_CUR}\s*{_AMT}(?!\s*%)|{_AMT}\s*{_CUR})")

_KW = {
    "deductible": r"deductible|excess|نسبه التحمل|مبلغ التحمل|قيمه التحمل|التحمل",
    "daily_rate": r"daily rate|daily rental (?:rate|fee|price)|rental rate per day|rent per day|"
    r"الايجار اليومي|الاجره اليوميه|السعر اليومي|سعر الايجار اليومي|قيمه الايجار اليومي",
    "daily_rate_not": r"additional driver|child seat|delivery|insurance|late|delay|extension|سائق اضافي|مقعد|توصيل|تامين|تاخير|تمديد",
    "age": r"\bage\b|\baged\b|years old|years of age|\bعمر|\bسن\b|العمر",
    "age_min": r"at least|not less than|minimum|or older|or above|or over|between|لا يقل|الا يقل|ان لا يقل|الحد الادني|فما فوق|او اكثر|بين",
    "extension": r"extend|extension|تمديد",
    "before": r"before|prior|in advance|قبل|مسبقا",
    "late": r"\blate\b|delay|overdue|تاخير|التاخر|تاخر",
    "per_hour": r"per hour|/ ?hour|an hour|each hour|every hour|hourly|لكل ساعه|عن كل ساعه|للساعه|في الساعه|كل ساعه",
    "add_driver": r"additional drivers?|second driver|another driver|other drivers?|anyone other than the renter|"
    r"سائق اضافي|سائقين اضافيين|سائق اخر|سائق ثان|غير المستاجر|شخص اخر",
    "registered": r"registered|listed|named|added to the (?:contract|agreement)|مسجل|مضاف|مدرج|اضافته|اضافه",
    "deny": r"not (?:be )?(?:allowed|permitted)|prohibited|forbidden|may not|must not|shall not|cannot|"
    r"only the renter|no one other|لا يسمح|لا يجوز|يمنع|يحظر|ممنوع|غير مسموح|لا يحق",
    "allow": r"allowed|permitted|may (?:add|be added|drive)|can (?:add|be added|drive)|يسمح|يجوز|يمكن|بالامكان|مسموح",
    "early": r"early return|return(?:ed|s|ing)? (?:the (?:vehicle|car) )?(?:early|before)|before the (?:end|agreed|expiry)|"
    r"الارجاع المبكر|الاعاده المبكره|التسليم المبكر|(?:اعاده|ارجاع|تسليم) السياره قبل|قبل انتهاء (?:مده|العقد)|قبل الموعد",
    "no_refund": r"no refund|not (?:be )?refund|non-refundable|not entitled to (?:a )?refund|"
    r"لا يسترد|لا تسترد|لا يحق[^.]*استرداد|دون استرداد|بدون استرداد|غير مسترد|لا يتم استرداد",
    "refund": r"refund|reimburs|يسترد|تسترد|استرداد|يعاد[^.]*المبلغ|ارجاع المبلغ",
    "exclusion_ctx": r"not covered|not cover|does not cover|shall not cover|exclu|void|not liable|fully liable|"
    r"renter (?:shall |will )?bear|لا يشمل|لا يغطي|لا تغطي|لا تشمل|استثناء|مستثني|يسقط|يتحمل المستاجر|غير مشمول|لا يتحمل",
}
_KW = {k: re.compile(v) for k, v in _KW.items()}

_EXCLUSIONS = {
    "unlisted_driver": r"unlisted driver|unauthori[sz]ed (?:driver|person)|driver (?:not|who is not) (?:listed|named|registered|authori[sz]ed)|"
    r"not (?:listed|named|registered) in the (?:contract|agreement)|غير مسجل في العقد|غير مدرج|غير مذكور في العقد|غير مصرح له|"
    r"سائق غير مصرح|شخص غير مصرح",
    "driving_outside_ksa": r"outside (?:the )?(?:kingdom|ksa|saudi)|خارج (?:المملكه|حدود المملكه|السعوديه)",
    "off_road_use": r"off[- ]road|unpaved|الطرق غير المعبده|طرق غير معبده|خارج الطرق المعبده",
    "drunk_driving": r"alcohol|intoxicat|narcotic|under the influence|مسكر|مخدر|تحت تاثير",
    "racing": r"\bracing\b|\brace\b|rally|تفحيط|سباق",
    "commercial_use": r"for hire|for reward|commercial use|carrying passengers for|نقل الركاب بالاجره|لاغراض تجاريه",
}
_EXCLUSIONS = {k: re.compile(v) for k, v in _EXCLUSIONS.items()}

_INS_EXPLICIT = re.compile(
    r"(?:insurance type|type of insurance|نوع التامين)\s*[:\-–]?\s*(?:is\s+)?(comprehensive|third[- ]party|شامل|ضد الغير|طرف ثالث)"
)
_INS_MENTION = {
    "comprehensive": re.compile(r"comprehensive (?:insurance|cover|coverage|policy)|comprehensively insured|تامين شامل|التامين الشامل|تامينا شاملا"),
    "third_party": re.compile(
        r"third[- ]party (?:liability )?(?:insurance|cover|coverage|policy)|insurance against third part|"
        r"تامين ضد الغير|التامين ضد الغير|تامين الطرف الثالث|تامين المسؤوليه المدنيه"
    ),
}

MIN_TYPE_MENTIONS = 3  # clauses that must mention one insurance type (and no other) when the document never states it

_SPLIT = re.compile(r"(?<=[!?؟؛\n])|(?<=\.)\s+|(?<=:)\s+(?=\d)")


def _sentences(seg: Segment) -> list[tuple[str, str]]:
    """(original sentence, normalised sentence) pairs."""
    out = []
    for s in _SPLIT.split(seg.text):
        s = s.strip()
        if s:
            out.append((s, for_search(s)))
    return out


def _money(norm: str) -> list[tuple[float, int]]:
    vals = []
    for m in _MONEY.finditer(norm):
        raw = m.group(1) or m.group(2)
        vals.append((float(raw.replace(",", "")), m.start()))
    return vals


def _closest_money(norm: str, kw: re.Pattern) -> float | None:
    k = kw.search(norm)
    money = _money(norm)
    if not k or not money:
        return None
    return min(money, key=lambda vm: abs(vm[1] - k.start()))[0]


def _age(norm: str) -> int | None:
    if not (_KW["age"].search(norm) and _KW["age_min"].search(norm)):
        return None
    for m in re.finditer(r"(\d{2})\s*(?:\+|years?|yrs|سنه|سنوات|عاما|عام)?", norm):
        v = int(m.group(1))
        if 16 <= v <= 80:
            return v
    return None


def _hours_notice(norm: str) -> int | None:
    if not (_KW["extension"].search(norm) and _KW["before"].search(norm)):
        return None
    m = re.search(r"(\d{1,3})\s*(hours?|hrs?|ساعه|ساعات)", norm)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d{1,2})\s*(days?|ايام|يوم)", norm)
    return int(m.group(1)) * 24 if m else None


def _add_drivers(norm: str) -> bool | None:
    if not _KW["add_driver"].search(norm):
        return None
    if _KW["registered"].search(norm) and re.search(r"additional|اضافي", norm):
        return True
    if _KW["deny"].search(norm):
        return False
    if _KW["allow"].search(norm):
        return True
    return None


def _early_refund(norm: str) -> bool | None:
    if not _KW["early"].search(norm):
        return None
    if _KW["no_refund"].search(norm):
        return False
    if _KW["refund"].search(norm):
        return True
    return None


_FIELDS = {
    "deductible_sar": lambda n: _closest_money(n, _KW["deductible"]) if _KW["deductible"].search(n) else None,
    "daily_rate_sar": lambda n: _closest_money(n, _KW["daily_rate"])
    if _KW["daily_rate"].search(n) and not _KW["daily_rate_not"].search(n)
    else None,
    "min_driver_age": _age,
    "additional_drivers_allowed": _add_drivers,
    "extension_notice_hours": _hours_notice,
    "late_fee_per_hour_sar": lambda n: _closest_money(n, _KW["late"])
    if _KW["late"].search(n) and _KW["per_hour"].search(n)
    else None,
    "early_return_refund": _early_refund,
}


def _insurance_type(company_id: str, segs: list[Segment]) -> tuple[InsuranceType, dict]:
    explicit, mentions = [], []
    for seg in segs:
        for orig, norm in _sentences(seg):
            m = _INS_EXPLICIT.search(norm)
            if m:
                kind = "comprehensive" if m.group(1) in ("comprehensive", "شامل") else "third_party"
                explicit.append({"value": kind, "ref": ref_for(LABEL, seg), "quote": orig, "seg": seg})
            for kind, pat in _INS_MENTION.items():
                if pat.search(norm):
                    mentions.append({"value": kind, "ref": ref_for(LABEL, seg), "quote": orig, "seg": seg})
    kinds = {f["value"] for f in explicit}
    if len(kinds) == 1:  # "insurance type: comprehensive": the document says it
        return InsuranceType(kinds.pop()), explicit[0]
    kinds = {f["value"] for f in mentions}
    # A passing mention ("the comprehensive insurance provided under this agreement is void if ...") is not a statement of
    # the type. Only a type that the whole document keeps coming back to, and never contradicts, is accepted.
    if len(kinds) == 1 and len({id(f["seg"]) for f in mentions}) >= MIN_TYPE_MENTIONS:
        return InsuranceType(kinds.pop()), mentions[0]
    found = explicit or mentions
    raise InsuranceTypeUndetermined(company_id, [{k: v for k, v in f.items() if k != "seg"} for f in found])


def extract_with_evidence(company_id: str, text: str) -> tuple[PolicyTerms, dict]:
    """PolicyTerms plus {field: {"value", "ref", "quote"} | {"conflict": [...]}}."""
    store.check_company_id(company_id)
    segs = segment(text)
    ins_type, ins_ev = _insurance_type(company_id, segs)
    evidence: dict = {"insurance_type": {k: v for k, v in ins_ev.items() if k != "seg"}}
    used: dict[int, Segment] = {ins_ev["seg"].ordinal: ins_ev["seg"]}
    values: dict = {}

    for field, rule in _FIELDS.items():
        found = []
        for seg in segs:
            for orig, norm in _sentences(seg):
                v = rule(norm)
                if v is not None:
                    found.append((v, seg, orig))
        distinct = {v for v, _, _ in found}
        if len(distinct) == 1:
            v, seg, orig = found[0]
            values[field] = v
            used[seg.ordinal] = seg
            evidence[field] = {"value": v, "ref": ref_for(LABEL, seg), "quote": orig}
        elif len(distinct) > 1:  # contradictory statements: stay unknown, keep the reason
            evidence[field] = {"conflict": [{"value": v, "ref": ref_for(LABEL, s), "quote": o} for v, s, o in found]}

    exclusions = []
    for code, pat in _EXCLUSIONS.items():
        for seg in segs:
            norm = for_search(seg.text)
            if pat.search(norm) and _KW["exclusion_ctx"].search(norm):
                exclusions.append(code)
                used[seg.ordinal] = seg
                evidence.setdefault("exclusions", {})[code] = {"ref": ref_for(LABEL, seg), "quote": seg.text[:300]}
                break

    terms = PolicyTerms(
        company_id=company_id,
        insurance_type=ins_type,
        exclusions=exclusions,
        clauses=[Clause(ref=ref_for(LABEL, s), text=s.text) for _, s in sorted(used.items())],
        **values,
    )
    return terms, evidence


_pending_evidence: dict[str, dict] = {}


def extract_terms(company_id: str, text: str) -> PolicyTerms:
    """Fill every PolicyTerms field from the policy text. Unknown fields stay None."""
    terms, evidence = extract_with_evidence(company_id, text)
    _pending_evidence[company_id] = evidence
    return terms


def save_terms(terms: PolicyTerms) -> None:
    """Persist extracted terms for a company (and the evidence of the last extraction for it)."""
    store.write_json(store.terms_path(terms.company_id), terms.model_dump(mode="json"))
    evidence = _pending_evidence.pop(terms.company_id, None)
    if evidence is not None:
        store.write_json(store.evidence_path(terms.company_id), evidence)


def load_terms(company_id: str) -> PolicyTerms:
    """Return stored terms for a company."""
    data = store.read_json(store.terms_path(company_id))
    if data is None:
        raise TermsNotFound(f"No policy terms stored for company {company_id}.")
    return PolicyTerms.model_validate(data)


def load_evidence(company_id: str) -> dict:
    return store.read_json(store.evidence_path(company_id)) or {}
