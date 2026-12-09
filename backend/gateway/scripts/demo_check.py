"""Walks the demo scenario against a running gateway and prints PASS / FAIL for every step.

  cd backend/gateway
  python3 scripts/demo_check.py                                   # local gateway on :8000
  python3 scripts/demo_check.py --url https://USER-ajeer-api.hf.space --office-password '<SEED_OFFICE_PASSWORD>'

Read-only: it logs in, reads and checks, and never changes data. Run scripts/stage_features.py first (it creates the
story: Fahd trusted, Reem new, Khaled watch, the Taurus oil change that clashes with the 3-day booking Fahd makes live).
Exit code 1 if any step failed, so it can also run before a presentation as a last check.
"""

import argparse
import sys
from datetime import datetime, timedelta, timezone

import httpx

OFFICE_PHONE = "0500011000"  # CO-11 شركة 76, the 4 offices are seeded from app/catalog.json
RENTER_PHONE = "0559876543"  # فهد, created by stage_features.py
RENTER_PASSWORD = "ajeer123"
CULLINAN, WRAITH, G63 = "CAR-1101", "CAR-1102", "CAR-1103"
TAURUS = "CAR-1115"  # the live demo car

failed = 0


def check(name: str, ok: bool, detail: str = "") -> bool:
    global failed
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"   [{detail}]" if detail else ""))
    if not ok:
        failed += 1
    return ok


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--office-password", default="ajeer-office")
    ap.add_argument("--company", default="CO-11")
    a = ap.parse_args()
    c = httpx.Client(base_url=a.url.rstrip("/"), timeout=120)  # a sleeping Space needs a long first wait
    co = a.company

    print("\n1. The system is up and real")
    r = c.get("/health")
    check("gateway answers /health", r.status_code == 200, r.text[:80])
    check("running on real data (MOCK off)", r.status_code == 200 and r.json().get("mock") is False)

    print("\n2. The offices and their cars (from the backend)")
    companies = c.get("/companies").json().get("companies", [])
    check("4 real offices", len(companies) == 4, f"{len(companies)} found")
    cars = c.get(f"/companies/{co}/cars").json().get("cars", [])
    check(f"{co} has its cars", len(cars) > 0, f"{len(cars)} cars")
    check("Cullinan, Wraith and G63 are in the fleet", {CULLINAN, WRAITH, G63} <= {x["car_id"] for x in cars})
    with_photo = [x for x in cars if x.get("photo_urls")]
    check("cars have photos", len(with_photo) > 0, f"{len(with_photo)} of {len(cars)}")
    if with_photo:
        pr = c.get(with_photo[0]["photo_urls"][0])
        check("a car photo downloads", pr.status_code == 200 and pr.headers.get("content-type", "").startswith("image"),
              f"HTTP {pr.status_code}")

    print("\n3. Office login")
    r = c.post("/auth/login", json={"phone": OFFICE_PHONE, "password": a.office_password, "role": "office"})
    if not check("office logs in", r.status_code == 200, f"HTTP {r.status_code}"):
        print("\nCannot go on without the office token (check --office-password = SEED_OFFICE_PASSWORD).")
        return 1
    office = {"Authorization": f"Bearer {r.json()['token']}"}
    check("the account belongs to the office", r.json().get("company_id") == co, str(r.json().get("company_id")))

    print("\n4. Booking requests with reputation and suggested deposit  (feature 1 and 3)")
    rentals = c.get(f"/companies/{co}/rentals", headers=office).json().get("rentals", [])
    by_id = {x["rental_id"]: x for x in rentals}
    story = {"S-0434": ("new", 3000), "S-0435": ("watch", 2250)}
    for rid, (level, deposit) in story.items():
        rental = by_id.get(rid)
        if not check(f"{rid} is a waiting request", bool(rental) and rental["status"] == "requested"):
            continue
        rep = c.get(f"/companies/{co}/renters/{rental['renter_id']}/reputation", headers=office)
        got = rep.json().get("level") if rep.status_code == 200 else f"HTTP {rep.status_code}"
        check(f"{rid} renter reputation = {level}", got == level, str(got))
        dep = c.get(f"/companies/{co}/rentals/{rid}/deposit", headers=office)
        got = dep.json().get("suggested_sar") if dep.status_code == 200 else f"HTTP {dep.status_code}"
        check(f"{rid} suggested deposit = {deposit:,} SAR", got == deposit, str(got))

    rep = c.get(f"/companies/{co}/renters/U-901/reputation", headers=office)
    got = rep.json().get("level") if rep.status_code == 200 else f"HTTP {rep.status_code}"
    check("Fahd (the live renter) is trusted", got == "trusted", str(got))

    print("\n5. Predictive maintenance  (feature 2)")
    m = c.get(f"/companies/{co}/maintenance", headers=office)
    if check("maintenance answers", m.status_code == 200, f"HTTP {m.status_code}"):
        fleet = {x["car_id"]: x for x in m.json()["cars"]}
        cul = fleet.get(CULLINAN, {})
        oil = (cul.get("items") or [{}])[0]
        check("Cullinan oil change is critical", cul.get("status") == "critical", str(cul.get("status")))
        check("Cullinan has few km and days left", oil.get("remaining_km") is not None and oil["remaining_km"] <= 1000
              and (oil.get("days_left") or 99) <= 7, f"{oil.get('remaining_km')} km, {oil.get('days_left')} days")
        tau = fleet.get(TAURUS, {})
        t_oil = (tau.get("items") or [{}])[0]
        check("Taurus (live demo car) oil change is critical", tau.get("status") == "critical", str(tau.get("status")))
        check("Taurus has 300 km or less left, so a 3-day booking (450 km) clashes",
              t_oil.get("remaining_km") is not None and t_oil["remaining_km"] <= 300, str(t_oil.get("remaining_km")))
        check("no booking waits on the Taurus yet (the live one is still to come)", not tau.get("conflict"),
              str((tau.get("conflict") or {}).get("rental_id")))
        for car in (WRAITH, G63):
            check(f"{car} oil change is due soon", fleet.get(car, {}).get("status") == "soon", str(fleet.get(car, {}).get("status")))
        check("cars without a service record say unknown, not a guess",
              any(x["status"] == "unknown" for x in fleet.values()))

    print("\n6. The renter side")
    r = c.post("/auth/login", json={"phone": RENTER_PHONE, "password": RENTER_PASSWORD, "role": "renter"})
    if check("renter (Fahd) logs in", r.status_code == 200, f"HTTP {r.status_code}"):
        renter = {"Authorization": f"Bearer {r.json()['token']}"}
        mine = c.get("/me/rentals", headers=renter).json().get("rentals", [])
        check("his bookings are only his history, no waiting request", not any(x["status"] in ("requested", "contracted", "active") for x in mine), f"{len(mine)} bookings")
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0) + timedelta(days=10)
    s = c.get("/cars/search", params={"start_at": start.isoformat(), "end_at": (start + timedelta(days=3)).isoformat()})
    ok = s.status_code == 200 and len(s.json().get("offers", s.json().get("cars", []))) > 0
    check("search returns offers (needs the decision service)", ok, f"HTTP {s.status_code}")

    print(f"\n{'ALL STEPS PASSED' if not failed else str(failed) + ' STEP(S) FAILED'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
