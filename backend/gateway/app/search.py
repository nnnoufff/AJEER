"""Marketplace car search across offices — Member 4. Used by GET /cars/search and by the agent's search_cars tool.

The gateway gathers the inputs (cars, their bookings, each office's policy terms); the ranking and the budget logic
are in decision /search (Member 3). An office with no terms of its own gets the TGA minimum (app/terms.py).
"""

from ajeer_contracts.decision import CarSearchRequest, CarSearchResponse, SearchFilters

from app import clients, db
from app.terms import office_terms

# Policy service answers meaning "this office has no usable terms": its cars are not offered.
SKIP_OFFICE = ("policy_not_found", "terms_not_found")


def marketplace_search(filters: SearchFilters) -> CarSearchResponse:
    cars, bookings = db.search_inputs(filters.start_at, filters.end_at, filters.city)
    terms = {}
    for cid in {c.company_id for c in cars}:
        try:
            terms[cid] = office_terms(cid)
        except clients.ServiceError as e:
            if e.code not in SKIP_OFFICE:
                raise  # an office without terms is left out (decision skips its cars); other errors are real
    res = clients.decision_search(CarSearchRequest(filters=filters, cars=cars, bookings=bookings, terms=terms))
    names = {c.company_id: c.name for c in db.list_companies()}  # the search contract carries ids only
    for o in res.offers:
        o.company_name = names.get(o.car.company_id, o.company_name)
    return res
