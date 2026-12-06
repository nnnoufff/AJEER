"""PolicyTerms extraction (Arabic + English), missing values, conflicts and persistence."""

import pytest

from ajeer_contracts.common import InsuranceType
from app.core import extract
from tests.conftest import sample


def test_arabic_policy_terms():
    terms, ev = extract.extract_with_evidence("CO-01", sample("sample_policy_ar.txt"))
    assert terms.insurance_type == InsuranceType.comprehensive
    assert terms.deductible_sar == 2000
    assert terms.daily_rate_sar == 180
    assert terms.min_driver_age == 21
    assert terms.additional_drivers_allowed is False
    assert terms.extension_notice_hours == 24
    assert terms.late_fee_per_hour_sar == 30
    assert terms.early_return_refund is False
    assert set(terms.exclusions) == {"unlisted_driver", "driving_outside_ksa", "off_road_use"}
    assert ev["deductible_sar"]["ref"] == "Policy §4.2 (p. 2)"
    assert ev["early_return_refund"]["ref"] == "Policy §6.3 (p. 3)"


def test_english_policy_terms_and_unknown_fields():
    terms, ev = extract.extract_with_evidence("CO-02", sample("sample_policy_en.txt"))
    assert terms.insurance_type == InsuranceType.comprehensive
    assert terms.deductible_sar == 1500
    assert terms.min_driver_age == 23
    assert terms.additional_drivers_allowed is True
    assert terms.extension_notice_hours == 12
    assert terms.late_fee_per_hour_sar == 40
    assert terms.early_return_refund is True
    assert terms.daily_rate_sar is None  # not in the document: stays unknown
    assert "daily_rate_sar" not in ev
    assert "unlisted_driver" not in terms.exclusions  # not stated in this document


def test_every_value_has_evidence_in_the_text():
    text = sample("sample_policy_ar.txt")
    terms, ev = extract.extract_with_evidence("CO-01", text)
    refs = {c.ref for c in terms.clauses}
    for field, e in ev.items():
        if field == "exclusions":
            continue
        assert e["quote"] in text, field
        assert e["ref"] in refs, field
    for c in terms.clauses:
        assert c.text in text


def test_missing_values_stay_none():
    text = "Article 1\nInsurance type: third party.\nArticle 2\nThe renter must keep the car clean."
    terms = extract.extract_terms("CO-03", text)
    assert terms.insurance_type == InsuranceType.third_party
    for field in ("deductible_sar", "daily_rate_sar", "min_driver_age", "additional_drivers_allowed",
                  "extension_notice_hours", "late_fee_per_hour_sar", "early_return_refund"):
        assert getattr(terms, field) is None, field
    assert terms.exclusions == []


def test_amounts_need_a_currency_and_percentages_are_not_amounts():
    text = "Insurance type: comprehensive.\nThe deductible is 20% of the repair cost.\nClause 4.2 applies to the deductible."
    terms = extract.extract_terms("CO-04", text)
    assert terms.deductible_sar is None


def test_conflicting_statements_stay_unknown():
    text = ("Insurance type: comprehensive.\nThe deductible is SAR 2,000.\n"
            "For luxury cars the deductible is SAR 5,000.")
    terms, ev = extract.extract_with_evidence("CO-05", text)
    assert terms.deductible_sar is None
    assert len(ev["deductible_sar"]["conflict"]) == 2


def test_insurance_type_is_never_assumed():
    with pytest.raises(extract.InsuranceTypeUndetermined) as e:
        extract.extract_terms("CO-06", "The renter must be at least 21 years old.")
    assert "no insurance type" in str(e.value)
    both = "Comprehensive insurance is offered for SAR 50 a day. Third-party insurance is included by default."
    with pytest.raises(extract.InsuranceTypeUndetermined) as e:
        extract.extract_terms("CO-06", both)
    assert {f["value"] for f in e.value.found} == {"comprehensive", "third_party"}


def test_a_passing_mention_does_not_set_the_insurance_type():
    # Real Hertz terms mention "the comprehensive insurance provided" once, in a clause about reporting accidents.
    one = "If the renter does not report the accident, the comprehensive insurance provided will be void."
    with pytest.raises(extract.InsuranceTypeUndetermined):
        extract.extract_terms("CO-06", one)
    repeated = (
        "1. Comprehensive insurance covers damage to the car.\n"
        "2. The comprehensive insurance deductible is SAR 2,000.\n"
        "3. Comprehensive insurance does not cover tyres.\n"
    )
    assert extract.extract_terms("CO-06", repeated).insurance_type == InsuranceType.comprehensive


def test_explicit_type_wins_over_mentions():
    text = "نوع التأمين: ضد الغير.\nيمكن إضافة تأمين شامل مقابل رسوم إضافية."
    assert extract.extract_terms("CO-07", text).insurance_type == InsuranceType.third_party


def test_save_and_load_terms(index_dir):
    terms = extract.extract_terms("CO-01", sample("sample_policy_ar.txt"))
    extract.save_terms(terms)
    loaded = extract.load_terms("CO-01")
    assert loaded == terms
    assert extract.load_evidence("CO-01")["deductible_sar"]["value"] == 2000
    with pytest.raises(extract.TermsNotFound):
        extract.load_terms("CO-99")


def test_terms_are_per_company(index_dir):
    extract.save_terms(extract.extract_terms("CO-01", sample("sample_policy_ar.txt")))
    extract.save_terms(extract.extract_terms("CO-02", sample("sample_policy_en.txt")))
    assert extract.load_terms("CO-01").deductible_sar == 2000
    assert extract.load_terms("CO-02").deductible_sar == 1500


@pytest.mark.parametrize("bad", ["../etc", "CO 01", "", "a/b", "x" * 80])
def test_company_id_is_validated(index_dir, bad):
    from app.core.store import InvalidCompanyId

    with pytest.raises(InvalidCompanyId):
        extract.load_terms(bad)
