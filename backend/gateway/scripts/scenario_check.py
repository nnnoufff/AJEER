"""One full rental, the way it is shown in the demo, run against the gateway in-process with the real vision, policy
and decision services. Prints each step and exits 1 at the first step that fails.

  1. a new renter signs up and books a car of CO-11 for today (start in two minutes, three days), and pays
  2. the office accepts it (Tajeer mock)
  3. the renter photographs the car at pickup (8 views) and acknowledges the readings -> active
  4. the renter returns it early (today, booked for three days): 8 return photos, 3 of them with damage, readings
  5. the office presses "استلمت السيارة": vision compares pickup and return photos -> report
  6. the office reviews every damage (repair cost from the workshop, or "not a damage") and approves
  7. the renter pays the report -> closed, the car is available again

  cd backend/gateway
  python -X utf8 scripts/scenario_check.py

Needs the local services (deploy/local/start-local.ps1) and data/local/test_photos (Before/ and After/).
Runs on a COPY of data/local/ajeer.db with its own test accounts: the real database and passwords are not touched.
"""

import os
import secrets
import shutil
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# Under data/local: the vision service only reads photos stored there. Removed at the end.
TMP = Path(tempfile.mkdtemp(prefix="scenario-", dir=ROOT / "data/local"))
shutil.copy(ROOT / "data/local/ajeer.db", TMP / "ajeer.db")
os.environ.update(MOCK="false", DATABASE_URL=f"sqlite:///{(TMP / 'ajeer.db').as_posix()}", PHOTO_DIR=str(TMP / "photos"),
                  VISION_URL="http://127.0.0.1:8101", POLICY_URL="http://127.0.0.1:8102", DECISION_URL="http://127.0.0.1:8103")

from fastapi.testclient import TestClient  # noqa: E402

from ajeer_contracts.gateway import Role  # noqa: E402
from app import auth, db  # noqa: E402
from app.main import app  # noqa: E402

OFFICE = "CO-11"
PHOTOS = ROOT / "data/local/test_photos"
PICKUP = {"الأمام": "front", "خلف": "rear", "يمين": "right", "يسار": "left", "أمام يمين": "front_right",
          "أمام يسار": "front_left", "خلف يمين": "rear_right", "خلف يسار": "rear_left"}
RETURN = {"امام يمين": "front_right", "أمام يمين": "front_right", "خلف يمين": "rear_right", "يسار": "left"}
client = TestClient(app, raise_server_exceptions=False)


def step(n, text):
    print(f"\n[{n}] {text}", flush=True)


def call(method, url, token=None, expect=200, **kw):
    r = client.request(method, url, headers={"Authorization": f"Bearer {token}"} if token else {}, **kw)
    if r.status_code != expect:
        sys.exit(f"    ✗ {method} {url} -> HTTP {r.status_code}: {r.text[:400]}")
    return r.json()


def check(ok, text):
    print(f"    {'✓' if ok else '✗'} {text}", flush=True)
    if not ok:
        sys.exit(1)


def views(folder: Path, names: dict) -> dict:
    return {names[p.stem]: p for p in folder.iterdir() if p.stem in names and p.suffix.lower() in (".jpg", ".jpeg")}


def upload(token, rid, stage, view, path):
    files = {"photo": (f"{view}.jpg", path.read_bytes(), "image/jpeg")}
    data = {"stage": stage, "view": view, "taken_at": datetime.now(timezone.utc).isoformat(), "device_id": "SCENARIO"}
    return call("POST", f"/rentals/{rid}/photos", token, files=files, data=data)


def main():
    before, after = views(PHOTOS / "Before", PICKUP), views(PHOTOS / "After", RETURN)
    if len(before) < 8 or not after:
        sys.exit(f"{PHOTOS} needs Before/ with the 8 views and After/ with damaged views")

    # Test accounts, in the copy only.
    pw = secrets.token_urlsafe(9)
    renter = call("POST", "/auth/signup", json={"role": "renter", "name": "عميل تجربة", "phone": "0598765400", "password": pw})["token"]
    db.create_user(Role.office, "موظف تجربة", "0598765401", company_id=OFFICE, password_hash=auth.hash_password(pw))
    office = call("POST", "/auth/login", json={"phone": "0598765401", "password": pw, "role": "office"})["token"]

    step(1, f"Renter books a car of {OFFICE} for today and pays")
    now = datetime.now(timezone.utc)
    start, end = now + timedelta(minutes=2), now + timedelta(days=3, minutes=2)
    found = call("GET", "/cars/search", params={"start_at": start.isoformat(), "end_at": end.isoformat()})
    car = next((o["car"] for o in found["offers"] if o["car"]["company_id"] == OFFICE), None)
    check(car is not None, f"a free car of {OFFICE} today: {car and car['make']} {car and car['model']} ({car and car['car_id']})")
    rental = call("POST", "/rentals", renter, json={"car_id": car["car_id"], "start_at": start.isoformat(),
                                                    "end_at": end.isoformat(), "licence_expiry": "2030-01-01"})
    rid = rental["rental_id"]
    check(rental["status"] == "requested", f"{rid} requested")
    paid = call("POST", "/payments", renter, json={"rental_id": rid, "purpose": "booking"})
    check(paid["status"] == "paid", f"booking paid: {paid['amount_sar']} SAR")
    mine = call("GET", f"/companies/{OFFICE}/rentals", office)["rentals"]
    check(any(r["rental_id"] == rid for r in mine), "the office sees the request")

    step(2, "Office accepts")
    r = call("POST", f"/rentals/{rid}/accept", office)
    check(r["status"] == "contracted" and r.get("tajeer_contract_no"), f"contracted, Tajeer {r.get('tajeer_contract_no')}")

    step(3, "Renter: pickup photos (8 views) and readings")
    for v, p in before.items():
        rec = upload(renter, rid, "pickup", v, p)
    check(rec["status"] == "verified", "8 pickup photos locked and verified")
    t0 = time.time()
    ins = call("POST", f"/rentals/{rid}/photos/pickup/front_right/inspect", renter)
    check("damages" in ins, f"vision answers at pickup ({len(ins['damages'])} marks on front_right, {time.time() - t0:.0f}s)")
    r = call("POST", f"/rentals/{rid}/pickup/acknowledge", renter, json={"odometer_km": 24000, "fuel_eighths": 8})
    check(r["status"] == "active", "active (renter acknowledged the pickup report)")
    check(db.get_car(car["car_id"]).status.value == "rented", "car is rented")

    step(4, "Renter: early return (booked 3 days, back today), 8 return photos with 3 damaged views")
    for v, p in {**before, **after}.items():
        upload(renter, rid, "return", v, p)
    r = call("POST", f"/rentals/{rid}/return", renter, json={"odometer_km": 24180, "fuel_eighths": 6})
    check(r["status"] == "active" and r["odometer_km"] == 24180, "return photos and readings sent (waiting for the office)")

    step(5, "Office: received the car -> vision report")
    t0 = time.time()
    rep = call("POST", f"/rentals/{rid}/receive", office)
    check(rep["status"] == "awaiting_office_review", f"report {rep['report_id']} built in {time.time() - t0:.0f}s")
    for d in rep["damages"]:
        x = d["damage"]
        print(f"      - {x['type']} on {x['part']} ({x['view']}), {x['severity']}, {x['confidence']:.0%} -> {d['status']}")
    for f in rep["fees"]:
        print(f"      - fee {f['kind']}: {f['amount_sar']} SAR  {' | '.join(f['breakdown'])}")
    check(any(d["status"] == "new" for d in rep["damages"]), "vision found new damage on the return photos")

    step(6, "Office reviews each damage and approves")
    # Confirms the first new damage (workshop quote 1,200 SAR) and rejects the rest, the unsure one included.
    first = next(d["damage"]["damage_id"] for d in rep["damages"] if d["status"] == "new")
    for d in [d for d in rep["damages"] if d["status"] in ("new", "needs_confirmation")]:
        body = {"confirmed": True, "repair_cost_sar": 1200} if d["damage"]["damage_id"] == first else {"confirmed": False}
        rep = call("POST", f"/reports/{rep['report_id']}/damages/{d['damage']['damage_id']}/review", office, json=body)
    for d in rep["damages"]:
        dec = d.get("decision") or {}
        if dec:
            print(f"      - {d['damage']['part']}: renter {dec.get('renter_amount_sar')} SAR, clause {(dec.get('clause') or {}).get('ref')}")
    print(f"      total for the renter: {rep['renter_total_sar']} SAR")
    check(rep["renter_total_sar"] > 0 and any((d.get("decision") or {}).get("renter_amount_sar") for d in rep["damages"]),
          "the confirmed damage is charged, capped by the contract")
    rep = call("POST", f"/reports/{rep['report_id']}/approve", office)
    check(rep["status"] in ("awaiting_renter", "closed"), f"approved -> {rep['status']}")

    step(7, "Renter sees the report and pays")
    seen = call("GET", f"/rentals/{rid}/report", renter)
    check(seen["renter_total_sar"] == rep["renter_total_sar"], f"renter sees {seen['renter_total_sar']} SAR")
    if rep["status"] == "awaiting_renter":
        p = call("POST", "/payments", renter, json={"rental_id": rid, "purpose": "return_report"})
        check(p["status"] == "paid" and p["amount_sar"] == rep["renter_total_sar"], f"paid {p['amount_sar']} SAR")
    r = call("GET", f"/rentals/{rid}", renter)
    rep = call("GET", f"/rentals/{rid}/report", renter)
    check(r["status"] == "closed" and rep["status"] == "closed", "rental and report closed")
    check(db.get_car(car["car_id"]).status.value == "available", "car available again")
    print("\nAll steps passed.")


if __name__ == "__main__":
    try:
        main()
    finally:
        if db._engine is not None:
            db._engine.dispose()  # Windows keeps the copy locked while a connection is open
        for _ in range(10):  # OneDrive or the photo store can hold a file for a moment
            shutil.rmtree(TMP, ignore_errors=True)
            if not TMP.exists():
                break
            time.sleep(1)
        else:
            print(f"Could not remove {TMP}: delete it by hand.")
