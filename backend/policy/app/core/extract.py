"""Map policy text to the fixed PolicyTerms schema — Member 2."""

from ajeer_contracts.policy import PolicyTerms


def extract_terms(company_id: str, text: str) -> PolicyTerms:
    """Fill every PolicyTerms field from the policy text. Unknown fields stay None."""
    raise NotImplementedError


def save_terms(terms: PolicyTerms) -> None:
    """Persist extracted terms for a company."""
    raise NotImplementedError


def load_terms(company_id: str) -> PolicyTerms:
    """Return stored terms for a company."""
    raise NotImplementedError
