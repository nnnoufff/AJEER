"""The terms the gateway applies to an office — Member 4. Every caller reads them here, never the policy service directly.

Order, later wins:
  1. TGA regulation 4801 (اللائحة التنفيذية لنشاط تأجير السيارات الخاصة): the floor for every office. An office without
     its own terms gets the regulation's minimum: third-party insurance (Art. 42) and no deductible, since a deductible
     exists only when the contract states it (Art. 42, 46). Late return follows Art. 35; fuel is the renter's (Art. 46).
  2. The office's uploaded policy (policy service /terms), when it has one.
  3. What the office entered in its terms form (insurance type, deductible, minimum driver age).
The daily rate is the car's own price (for_car): offices price each car, so an office-wide rate would be wrong.

Clauses quote the relevant sentences of each article (backend/policy, scope REG-TGA-PRIVATE; only the brackets of the
Art. 35 formula are tidied), so the decision service cites the article behind a fee or a liability.
"""

from ajeer_contracts.common import Clause, InsuranceType
from ajeer_contracts.policy import PolicyTerms

from app import clients, db

TGA = "لائحة تأجير السيارات الخاصة"
FORM_REF = "شروط المكتب"

# Order matters: the decision service cites the first clause with its keywords (Art. 35 for extension and late return).
TGA_CLAUSES = [
    Clause(ref=f"{TGA} §35", text=(
        "مدة العقد قابلة للتمديد بموافقة مقدم الخدمة والمستفيد. "
        "تحتسب قيمة ساعات التأخير عن الموعد المحدد لإعادة السيارة الخاصة -بحد أقصى- أربع ساعات، وفق المعادلة التالية: "
        "((قيمة التأجير اليومي × عدد ساعات التأخير)/ 24) × 2 = تكلفة قيمة ساعات التأخير. "
        "يحسب التأخير في أي جزء من الساعة الواحدة بساعة كاملة.")),
    Clause(ref=f"{TGA} §42", text=(
        "إخضاع السيارة الخاصة لتغطية تأمينية بما يغطي -كحد أدنى- المسؤولية المدنية تجاه الغير وفق الوثيقة الموحدة "
        "للتأمين الإلزامي. الإفصاح عن نوع التغطية التأمينية في العقد حسب وثيقة التأمين الصادرة للسيارة الخاصة، "
        "ونسبة التحمل (إن وجدت).")),
    Clause(ref=f"{TGA} §46", text=(
        "يتحمل المستفيد التكاليف الآتية: نسبة التحمل (إن وجدت) المشار لها في العقد. "
        "قيمة الوقود وتعبئة هواء الإطارات خلال فترة التأجير. الأضرار الناجمة عن سوء استخدام السيارة الخاصة. "
        "الأضرار الناتجة عن الحوادث المرورية والتي لا تغطيها وثيقة التأمين أو التغطية التأمينية الإضافية المحددة بالعقد.")),
]


def tga_default(company_id: str) -> PolicyTerms:
    """The regulation's minimum, for an office with no terms of its own."""
    return PolicyTerms(company_id=company_id, insurance_type=InsuranceType.third_party, clauses=list(TGA_CLAUSES))


def _form_clause(form: dict) -> Clause:
    if form["insurance_type"] == InsuranceType.comprehensive.value:
        text = f"نوع التأمين: شامل. نسبة التحمل {form['deductible_sar']:,.0f} ريال عن كل حادث."
    else:
        text = "نوع التأمين: ضد الغير. يتحمل المستأجر كامل تكلفة إصلاح أضرار السيارة."
    if form.get("min_driver_age"):
        text += f" يجب ألا يقل عمر المستأجر عن {form['min_driver_age']} سنة."
    return Clause(ref=FORM_REF, text=text)


def office_terms(company_id: str) -> PolicyTerms:
    return terms_with_source(company_id)[0]


def terms_with_source(company_id: str) -> tuple[PolicyTerms, str]:
    """(terms, source): source "office" when the office gave terms (form or policy), "tga" when only the regulation applies."""
    source = "office"
    try:
        terms = clients.policy_terms(company_id)
        terms = terms.model_copy(update={"clauses": [*terms.clauses, *TGA_CLAUSES]})
    except clients.ServiceError as e:
        if e.status != 404:  # terms_not_found: the office uploaded no policy
            raise
        terms, source = tga_default(company_id), "tga"
    form = db.office_form(company_id)
    if form:
        terms = terms.model_copy(update={
            "insurance_type": InsuranceType(form["insurance_type"]),
            "deductible_sar": form["deductible_sar"],
            "min_driver_age": form["min_driver_age"] or terms.min_driver_age,
            # the office's own words come first, so a fee or a decision cites them before the regulation
            "clauses": [_form_clause(form), *terms.clauses],
        })
        source = "office"
    return terms, source


def for_car(terms: PolicyTerms, car_id: str) -> PolicyTerms:
    """The car's own daily rate (extension, early-return refund, late-return formula)."""
    return terms.model_copy(update={"daily_rate_sar": float(db.get_car(car_id).daily_rate_sar)})
