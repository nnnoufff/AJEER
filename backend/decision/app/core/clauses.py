"""Find the clause that backs a decision or a fee, in the office's PolicyTerms.

PolicyTerms.clauses is a flat list of {ref, text}, so the match is by keywords in the Arabic text.
Returns None when no clause matches: callers then set needs_staff_review (rules) or leave clause empty (fees).
"""

from ajeer_contracts.common import Clause
from ajeer_contracts.policy import PolicyTerms

# Keywords per topic. Arabic text may or may not carry diacritics (التحمّل / التحمل), so both forms are listed.
KEYWORDS: dict[str, tuple[str, ...]] = {
    "deductible": ("نسبة التحمّل", "نسبة التحمل", "التأمين الشامل"),
    "third_party": ("ضد الغير", "تجاه الغير", "كامل تكلفة"),  # "تجاه الغير": TGA 4801 Art. 42 (the legal minimum)
    "breach": ("غير المسجّل", "غير المسجل", "مخالفة للعقد", "مخالفة العقد", "خارج المملكة", "الطرق الوعرة"),
    "extend": ("التمديد", "تمديد"),
    "early_return": ("الإرجاع المبكر", "الإرجاع قبل", "استرداد"),
    "late_return": ("التأخير", "تأخير"),
    "fuel": ("الوقود", "بخزان", "الخزان", "ثُمن", "ثمن"),
    "extra_km": ("كم لكل يوم", "كيلو", "الكيلومترات", " كم "),
}


def find_clause(terms: PolicyTerms, topic: str) -> Clause | None:
    """First clause whose text contains one of the topic's keywords."""
    words = KEYWORDS[topic]
    for clause in terms.clauses:
        if any(w in clause.text for w in words):
            return clause
    return None
