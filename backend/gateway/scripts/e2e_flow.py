"""The whole AJEER journey, end to end, on the real services. Prints one line per check and exits 1 if any failed.

  cd backend/gateway
  python -X utf8 scripts/e2e_flow.py --photos ../../data/local/test_photos

What runs for real: vision (:8101, the damage model), policy (:8102, the TGA regulation), decision (:8103), and the
agent (OpenAI) when LLM_API_KEY is set (root .env). What is mocked, as everywhere in AJEER: payment and Tajeer.
The gateway runs in this process on a NEW temporary SQLite database seeded with the real catalog (app/catalog.json):
the local database (data/local) is never touched.

--photos: a folder with Before/ (8 clean views, used at pickup) and After/ (damaged views, used at return), JPEG
files named in Arabic as the renters' test photos are (أمام يمين.jpg ...).

Journey: search -> sign up -> book and pay -> office rejects one booking (refund) and the renter cancels another
(refund) -> office accepts (Tajeer) -> 8 pickup photos + hash check + damage check -> pickup readings -> extension
(car's own rate) -> agent answers from the TGA regulation -> early return (8 photos, readings) -> office dashboard ->
office receives (vision compare) -> report: new damages, early-return line, fuel -> office reviews -> liability under
third-party insurance (TGA Art. 42) -> approve -> renter disputes -> office resolves -> renter pays -> closed, car free
-> office fills its terms form (comprehensive + deductible) -> the next booking is under it.
"""

import argparse
import os
import secrets
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def load_env() -> None:
    """Root .env (LLM_API_KEY for the agent). Values are used, never printed."""
    env = ROOT / ".env"
    if env.is_file():
        for line in env.read_bytes().decode("utf-8", "ignore").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


load_env()
# Under data/local (git-ignored): vision reads photos only inside VISION_PHOTO_ROOT, which start-local.ps1 sets there.
(ROOT / "data/local/e2e").mkdir(parents=True, exist_ok=True)
TMP = Path(tempfile.mkdtemp(prefix="run-", dir=ROOT / "data/local/e2e"))
os.environ.update(MOCK="false", DATABASE_URL=f"sqlite:///{(TMP / 'e2e.db').as_posix()}", PHOTO_DIR=str(TMP / "photos"),
                  VISION_URL="http://127.0.0.1:8101", POLICY_URL="http://127.0.0.1:8102",
                  DECISION_URL="http://127.0.0.1:8103", SEED_OFFICE_PASSWORD=secrets.token_urlsafe(12),
                  JWT_SECRET=secrets.token_urlsafe(32))

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import db, main  # noqa: E402
from app.config import settings  # noqa: E402

PICKUP = {"الأمام": "front", "خلف": "rear", "يمين": "right", "يسار": "left", "أمام يمين": "front_right",
          "أمام يسار": "front_left", "خلف يمين": "rear_right", "خلف يسار": "rear_left"}
RETURN = {"امام يمين": "front_right", "أمام يمين": "front_right", "خلف يمين": "rear_right", "يسار": "left"}
REAL_OFFICES = {"CO-11", "CO-12", "CO-13", "CO-14"}

results: list[tuple[bool, str]] = []


def check(ok, label: str, detail: str = "") -> bool:
    ok = bool(ok)
    results.append((ok, label))
    print(f"  {'✓' if ok else '✗'} {label}" + (f"  — {detail}" if detail and not ok else ""), flush=True)
    return ok


def step(title: str) -> None:
    print(f"\n{title}", flush=True)


def views(folder: Path, names: dict) -> dict:
    return {names[p.stem]: p for p in folder.iterdir() if p.stem in names and p.suffix.lower() in (".jpg", ".jpeg")}


def main_() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--photos", type=Path, default=ROOT / "data/local/test_photos")
    a = ap.parse_args()
    before, after = views(a.photos / "Before", PICKUP), views(a.photos / "After", RETURN)
    if len(before) < 8 or not after:
        sys.exit(f"--photos needs Before/ with the 8 views and After/ with damaged views (found {len(before)} / {len(after)})")

    db.init_db()  # creates the tables and seeds the real catalog
    api = TestClient(main.app)

    def call(method, url, token=None, **kw):
        h = {"Authorization": f"Bearer {token}"} if token else {}
        r = api.request(method, url, headers=h, **kw)
        return r, (r.json() if r.headers.get("content-type", "").startswith("application/json") else None)

    def ok(r) -> str:
        return f"HTTP {r.status_code}: {r.text[:200]}"

    for name, url in (("vision", settings.vision_url), ("policy", settings.policy_url), ("decision", settings.decision_url)):
        try:
            up = httpx.get(f"{url}/health", timeout=5).json()
        except httpx.HTTPError:
            up = {}
        if up.get("mock") is not False:
            sys.exit(f"{name} is not running for real at {url}: start deploy/local/start-local.ps1 first")

    # ---------- catalog ----------
    step("1. Real catalog and search")
    _, cos = call("GET", "/companies")
    names = [c["name"] for c in cos["companies"]]
    check({c["company_id"] for c in cos["companies"]} == REAL_OFFICES, "only the 4 real offices", str(names))
    check(not any("مثال" in n for n in names), "no example ([مثال]) office")
    now = datetime.now(timezone.utc)
    q = {"start_at": (now + timedelta(days=1)).isoformat(), "end_at": (now + timedelta(days=3)).isoformat()}
    r, s = call("GET", "/cars/search", params=q)
    offers = s["offers"] if s else []
    check(r.status_code == 200 and len(offers) >= 30, "search finds the offices' cars", f"{len(offers)} offers, {ok(r)}")
    r, s = call("GET", "/cars/search", params={**q, "max_daily_rate_sar": 500})
    check(s and all(o["car"]["daily_rate_sar"] <= 500 for o in s["offers"]) and s["offers"], "budget 500/day: only cars within it")
    r, t = call("GET", "/companies/CO-13/terms")
    check(t and t["insurance_type"] == "third_party" and t["deductible_sar"] is None,
          "office without terms: TGA minimum (third-party, no deductible)")
    check(t and any("§42" in c["ref"] for c in t["clauses"]), "terms cite TGA Art. 42")

    # ---------- accounts ----------
    step("2. Accounts")
    phone = "059" + "".join(secrets.choice("0123456789") for _ in range(7))
    r, me = call("POST", "/auth/signup", json={"role": "renter", "name": "اختبار", "phone": phone, "password": "test-pass-1"})
    check(r.status_code == 200, "renter signs up", ok(r))
    renter = me["token"]
    r, off = call("POST", "/auth/login", json={"phone": "0500013000", "password": settings.seed_office_password, "role": "office"})
    check(r.status_code == 200 and off["company_id"] == "CO-13", "office CO-13 logs in", ok(r))
    office = off["token"]
    r, _ = call("POST", "/auth/login", json={"phone": "0500013000", "password": "wrong-password", "role": "office"})
    check(r.status_code == 401, "wrong password is refused")

    cars = sorted(call("GET", "/companies/CO-13/cars")[1]["cars"], key=lambda c: c["daily_rate_sar"])
    car, car2, car3 = cars[0], cars[1], cars[2]

    def book(c, start, days):
        body = {"car_id": c["car_id"], "start_at": start.isoformat(), "end_at": (start + timedelta(days=days)).isoformat(),
                "licence_expiry": "2030-01-01"}
        r, rental = call("POST", "/rentals", renter, json=body)
        if r.status_code != 200:
            return r, None
        r2, pay = call("POST", "/payments", renter, json={"rental_id": rental["rental_id"], "purpose": "booking"})
        return r2, (rental, pay)

    # ---------- booking ----------
    step("3. Booking, payment, reject, cancel")
    start = now + timedelta(minutes=2)
    r, got = book(car, start, 3)
    check(got and got[1]["status"] == "paid" and got[1]["amount_sar"] == 3 * car["daily_rate_sar"],
          f"book {car['make']} {car['model']} 3 days, paid 3 × {car['daily_rate_sar']:g}", ok(r))
    rid = got[0]["rental_id"]
    r, other = book(car2, now + timedelta(days=10), 2)
    r, _ = call("POST", f"/rentals/{other[0]['rental_id']}/reject", office)
    check(r.status_code == 200 and call("GET", f"/rentals/{other[0]['rental_id']}", renter)[1]["status"] == "rejected",
          "office rejects a booking", ok(r))
    r, third = book(car3, now + timedelta(days=12), 1)
    r, _ = call("POST", f"/rentals/{third[0]['rental_id']}/cancel", renter)
    check(r.status_code == 200, "renter cancels before acceptance", ok(r))
    inc = call("GET", "/companies/CO-13/income", office)[1]
    check(inc and inc["refunded_sar"] == other[1]["amount_sar"] + third[1]["amount_sar"], "both refunded", str(inc))
    _, dash = call("GET", "/companies/CO-13/dashboard", office)
    check(rid in [x["rental_id"] for x in dash["requests"]], "dashboard shows the new request")
    r, _ = call("POST", f"/rentals/{rid}/accept", "x")
    check(r.status_code == 401, "accepting needs the office's login")
    r, rental = call("POST", f"/rentals/{rid}/accept", office)
    check(r.status_code == 200 and rental["status"] == "contracted" and rental["tajeer_contract_no"],
          "office accepts: contracted, Tajeer contract number (mock)", ok(r))

    # ---------- pickup ----------
    step("4. Pickup: 8 photos, hash check, damage check, readings")
    time.sleep(max(0, (start - datetime.now(timezone.utc)).total_seconds()) + 1)

    def upload(stage, view, path):
        return call("POST", f"/rentals/{rid}/photos", renter, files={"photo": (f"{view}.jpg", path.read_bytes(), "image/jpeg")},
                    data={"stage": stage, "view": view, "taken_at": datetime.now(timezone.utc).isoformat(), "device_id": "E2E"})

    statuses = [upload("pickup", v, p)[1].get("status") for v, p in before.items()]
    check(statuses == ["verified"] * 8, "8 pickup photos locked and verified", str(statuses))
    r, ins = call("POST", f"/rentals/{rid}/photos/pickup/front_right/inspect", renter)
    check(r.status_code == 200 and ins["damages"] == [], "clean pickup photo: no damage found", ok(r) if r.status_code != 200 else str(ins["damages"]))
    r, rental = call("POST", f"/rentals/{rid}/pickup/acknowledge", renter, json={"odometer_km": 10000, "fuel_eighths": 8})
    check(r.status_code == 200 and rental["status"] == "active", "renter acknowledges pickup: active", ok(r))

    # ---------- during the rental ----------
    step("5. During the rental: extension, agent")
    r, ext = call("POST", f"/rentals/{rid}/extensions", renter, json={"days": 1})
    check(r.status_code == 200 and ext["amount_sar"] == car["daily_rate_sar"], f"extension 1 day at the car's own rate ({car['daily_rate_sar']:g})", ok(r))
    end_before = rental["end_at"]
    r, _ = call("POST", f"/extensions/{ext['extension_id']}/approve", office)
    rental = call("GET", f"/rentals/{rid}", renter)[1]
    check(r.status_code == 200 and rental["end_at"] != end_before, "office approves: return date moves", ok(r))
    if settings.llm_api_key:
        r, ans = call("POST", "/chat", renter, json={"rental_id": rid, "message": "كم رسوم التأخير لو تأخرت ساعتين؟"})
        refs = [c["ref"] for c in (ans or {}).get("clauses", [])]
        check(r.status_code == 200 and (any("§35" in x for x in refs) or "35" in ans["answer"]),
              "agent: late fee answered from TGA Art. 35", (ans or {}).get("answer", ok(r))[:200])
        r, ans = call("POST", "/chat", renter, json={"message": "أبي سيارة بحدود 500 باليوم من بكرة يومين"})
        check(r.status_code == 200 and ans["offers"] and all(o["car"]["daily_rate_sar"] <= 500 for o in ans["offers"]),
              "agent: budget search across offices, no booking made", (ans or {}).get("answer", ok(r))[:200])
    else:
        check(True, "agent skipped (no LLM_API_KEY)")

    # ---------- early return ----------
    step("6. Early return: 8 photos, readings, office dashboard")
    ret = {**before, **after}
    statuses = [upload("return", v, p)[1].get("status") for v, p in ret.items()]
    check(statuses == ["verified"] * 8, "8 return photos verified", str(statuses))
    r, _ = call("POST", f"/rentals/{rid}/return", renter, json={"odometer_km": 10180, "fuel_eighths": 6})
    check(r.status_code == 200, "renter sends the return readings", ok(r))
    _, dash = call("GET", "/companies/CO-13/dashboard", office)
    check(rid in [x["rental_id"] for x in dash["returns_today"]], "office dashboard lists the early return")

    # ---------- report ----------
    step("7. Office receives: vision compare, report")
    t0 = time.time()
    r, rep = call("POST", f"/rentals/{rid}/receive", office)
    if not check(r.status_code == 200 and rep["status"] == "awaiting_office_review", f"report built ({time.time() - t0:.0f}s)", ok(r)):
        return summary()
    new = [d for d in rep["damages"] if d["status"] == "new"]
    check(len(new) >= 1, f"vision found new damage on the returned car ({len(new)} new, {len(rep['damages'])} in all)",
          str([(d["damage"]["view"], d["damage"]["part"], d["status"]) for d in rep["damages"]]))
    kinds = {f["kind"]: f for f in rep["fees"]}
    check("early_return" in kinds and kinds["early_return"]["amount_sar"] == 0,
          "early-return line: no refund (the office's terms give none)", str(kinds.get("early_return")))
    check("fuel" in kinds and kinds["fuel"]["amount_sar"] > 0, "missing fuel charged (2/8 at today's price)", str(kinds.get("fuel")))

    # ---------- review ----------
    step("8. Office review, liability, approve")
    first = new[0]["damage"]["damage_id"]
    r, rep = call("POST", f"/reports/{rep['report_id']}/damages/{first}/review", office, json={"confirmed": True, "repair_cost_sar": 800})
    d = next(x for x in rep["damages"] if x["damage"]["damage_id"] == first)
    dec = d.get("decision") or {}
    check(dec.get("renter_amount_sar") == 800 and dec.get("payer") == "renter",
          "third-party insurance: renter bears the full repair cost", str(dec))
    check(dec.get("clause") and "§42" in dec["clause"]["ref"], "decision cites TGA Art. 42", str(dec.get("clause")))
    for x in rep["damages"]:
        if x["status"] in ("new", "needs_confirmation") and x["damage"]["damage_id"] != first:
            r, rep = call("POST", f"/reports/{rep['report_id']}/damages/{x['damage']['damage_id']}/review", office, json={"confirmed": False})
    r, rep = call("POST", f"/reports/{rep['report_id']}/approve", office)
    expected = 800 + kinds["fuel"]["amount_sar"]
    check(r.status_code == 200 and rep["status"] == "awaiting_renter" and abs(rep["renter_total_sar"] - expected) < 0.01,
          f"approved: renter owes {expected:g}", ok(r) if r.status_code != 200 else str(rep["renter_total_sar"]))

    # ---------- dispute and pay ----------
    step("9. Dispute, resolve, pay, close")
    r, rep = call("POST", f"/reports/{rep['report_id']}/dispute", renter, json={"reason": "الخدش كان موجود قبل"})
    check(r.status_code == 200 and rep["status"] == "disputed", "renter disputes", ok(r))
    r, rep = call("POST", f"/reports/{rep['report_id']}/resolve", office, json={"amount_sar": 500})
    check(r.status_code == 200 and rep["status"] == "awaiting_renter" and rep["renter_total_sar"] == 500, "office resolves at 500", ok(r))
    r, p = call("POST", "/payments", renter, json={"rental_id": rid, "purpose": "return_report"})
    check(r.status_code == 200 and p["amount_sar"] == 500 and p["status"] == "paid", "renter pays 500", ok(r))
    rental = call("GET", f"/rentals/{rid}", renter)[1]
    carnow = next(c for c in call("GET", "/companies/CO-13/cars")[1]["cars"] if c["car_id"] == car["car_id"])
    check(rental["status"] == "closed" and carnow["status"] == "available", "booking closed, car available again")

    # ---------- office terms form ----------
    step("10. Office fills its terms form")
    r, t = call("PUT", "/companies/CO-13/terms/form", office, json={"insurance_type": "comprehensive", "deductible_sar": 1000, "min_driver_age": 21})
    check(r.status_code == 200 and t["insurance_type"] == "comprehensive" and t["deductible_sar"] == 1000, "terms saved", ok(r))
    r, t = call("PUT", "/companies/CO-12/terms/form", office, json={"insurance_type": "third_party"})
    check(r.status_code == 403, "an office cannot change another office's terms")
    r, nxt = book(car2, now + timedelta(days=20), 1)
    check(nxt and nxt[0]["insurance_type"] == "comprehensive", "the next booking is under comprehensive insurance", ok(r))

    return summary()


def summary() -> int:
    failed = [label for good, label in results if not good]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed." + (f" Failed: {failed}" if failed else ""))
    print(f"Test data (temporary database and photos, safe to delete): {TMP}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main_())
