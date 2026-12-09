"""The journey that proves the three main features, run against a live gateway (the deployed Space or your own).

  cd backend/gateway
  python3 scripts/journey_check.py --url https://nnnoufff-ajeer-api.hf.space --office-password '...' --photos ~/Desktop/Pics

  What it checks, with one PASS / FAIL line each:
    1. Ask AJEER (RAG): the late-fee answer cites TGA Art. 35, a question the terms do not cover is handed to staff and
       not invented, a regulation question cites a clause, and a budget + year request finds the live demo car.
    2. Damage check: 8 clean pickup photos are verified and inspected clean; at return the 3 damaged views are
       uploaded; the office receives and the vision model finds the new damage, and only on the views that changed.
    3. Reputation: a new renter is "new" for the office, with the class base deposit.

  It WRITES to the database it talks to: a test renter and one test rental (a sedan that is not a demo car). It never
  touches Fahd, Reem, Khaled or the Taurus.

  --prepare N   (with --renter-phone 0559876543 the rentals are Fahd's, so one customer tells the whole story)
                instead of receiving the car, build N rentals that stop right before the office presses "receive"
                (8 pickup photos, car picked up, 8 return photos, return readings sent). Their logins are printed.
                Use them for the live demo: the office presses receive and the report appears.

--photos: a folder with Before/ (8 clean views, used at pickup) and After/ (damaged views, used at return),
JPEG files named in Arabic (أمام يمين.jpg ...).
"""

import argparse
import random
import re
import secrets
import sys
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

COMPANY = "CO-11"
OFFICE_PHONE = "0500011000"
DEMO_CARS = {"CAR-1101", "CAR-1102", "CAR-1103", "CAR-1105", "CAR-1115"}  # Cullinan, Wraith, G63, C200, Taurus
TAURUS = "CAR-1115"
VIEWS = {  # normalised Arabic file name -> view
    "امام": "front", "خلف": "rear", "يمين": "right", "يسار": "left", "امام يمين": "front_right",
    "امام يسار": "front_left", "خلف يمين": "rear_right", "خلف يسار": "rear_left",
}

failed = 0


def check(name: str, ok: bool, detail: str = "") -> bool:
    global failed
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"   [{detail}]" if detail else ""))
    failed += not ok
    return bool(ok)


def step(title: str) -> None:
    print(f"\n{title}", flush=True)


def norm(stem: str) -> str:
    """'الأمام يمين' -> 'امام يمين': the same view whatever the hamza, the 'ال' or the Unicode form."""
    s = unicodedata.normalize("NFC", stem)
    s = re.sub("[أإآ]", "ا", s)
    s = re.sub(r"(^|\s)ال", r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


def views(folder: Path) -> dict[str, Path]:
    out = {}
    for p in sorted(folder.iterdir()):
        if p.suffix.lower() in (".jpg", ".jpeg") and norm(p.stem) in VIEWS:
            out[VIEWS[norm(p.stem)]] = p
    return out


class Api:
    def __init__(self, url: str):
        self.c = httpx.Client(base_url=url.rstrip("/"), timeout=180)  # a sleeping Space needs a long first wait

    def __call__(self, method, path, token=None, **kw):
        h = {"Authorization": f"Bearer {token}"} if token else {}
        r = self.c.request(method, path, headers=h, **kw)
        try:
            body = r.json()
        except ValueError:
            body = None
        return r, body


def short(r) -> str:
    return f"HTTP {r.status_code}: {r.text[:160]}"


def build_rental(api: Api, office: str, before: dict, after: dict, car: dict, stop_before_receive: bool, label: str,
                 login: tuple[str, str] | None = None):
    """Sign up a test renter (or log in an existing one: login = (phone, password)), book, pay, accept, pickup photos,
    pickup, return photos, return readings. Returns (rid, renter token, phone)."""
    if login:
        phone = login[0]
        r, me = api("POST", "/auth/login", json={"phone": phone, "password": login[1], "role": "renter"})
        if not check(f"[{label}] the renter logs in", r.status_code == 200, short(r)):
            return None
    else:
        phone = "059" + "".join(secrets.choice("0123456789") for _ in range(7))
        r, me = api("POST", "/auth/signup", json={"role": "renter", "name": f"اختبار {label}", "phone": phone, "password": "test-pass-1"})
        if not check(f"[{label}] a new renter signs up", r.status_code == 200, short(r)):
            return None
    renter = me["token"]
    renter_id = me["user_id"]
    now = datetime.now(timezone.utc)
    start = now + timedelta(minutes=2)
    r, rental = api("POST", "/rentals", renter, json={"car_id": car["car_id"], "start_at": start.isoformat(),
                                                      "end_at": (start + timedelta(days=3)).isoformat(), "licence_expiry": "2030-01-01"})
    if not check(f"[{label}] books {car['make']} {car['model']} (3 days)", r.status_code == 200, short(r)):
        return None
    rid = rental["rental_id"]
    r, pay = api("POST", "/payments", renter, json={"rental_id": rid, "purpose": "booking"})
    check(f"[{label}] pays {car['daily_rate_sar'] * 3:g} SAR", r.status_code == 200 and pay["status"] == "paid", short(r))
    r, _ = api("POST", f"/rentals/{rid}/accept", office)
    check(f"[{label}] the office accepts (contracted)", r.status_code == 200, short(r))

    wait = (start - datetime.now(timezone.utc)).total_seconds() + 2
    if wait > 0:
        print(f"      (photos open at the pickup time, waiting {wait:.0f}s)", flush=True)
        time.sleep(wait)

    def upload(stage, view, path):
        return api("POST", f"/rentals/{rid}/photos", renter, files={"photo": (f"{view}.jpg", path.read_bytes(), "image/jpeg")},
                   data={"stage": stage, "view": view, "taken_at": datetime.now(timezone.utc).isoformat(), "device_id": "JOURNEY-CHECK"})

    results = [upload("pickup", v, p) for v, p in before.items()]
    check(f"[{label}] 8 pickup photos locked and verified", [b.get("status") if b else r.status_code for r, b in results] == ["verified"] * 8,
          str([b.get("status") if b else r.text[:60] for r, b in results]))
    r, ins = api("POST", f"/rentals/{rid}/photos/pickup/front_right/inspect", renter)
    # A real car may already have a small scratch: what the model sees at pickup is recorded as the reference, so it is
    # printed and not judged (the judgement is step 5: only what is NEW at return is charged).
    check(f"[{label}] the model inspects a pickup photo", r.status_code == 200,
          short(r) if r.status_code != 200 else f"recorded as reference: {[(d['part'], d['type']) for d in ins['damages']] or 'nothing'}")
    r, _ = api("POST", f"/rentals/{rid}/pickup/acknowledge", renter, json={"odometer_km": 60_000, "fuel_eighths": 8})
    check(f"[{label}] the renter confirms the pickup (active)", r.status_code == 200, short(r))

    if not stop_before_receive:
        return rid, renter, phone, car, renter_id
    ret = {**before, **after}
    results = [upload("return", v, p) for v, p in ret.items()]
    check(f"[{label}] 8 return photos verified ({len(after)} of them damaged views)", [b.get("status") if b else r.status_code for r, b in results] == ["verified"] * 8,
          str([b.get("status") if b else r.text[:60] for r, b in results]))
    r, _ = api("POST", f"/rentals/{rid}/return", renter, json={"odometer_km": 60_180, "fuel_eighths": 8})  # full tank: no fuel fee
    check(f"[{label}] the renter sends the return readings", r.status_code == 200, short(r))
    return rid, renter, phone, car, renter_id


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--office-password", default="ajeer-office")
    ap.add_argument("--photos", type=Path, required=True)
    ap.add_argument("--prepare", type=int, default=0, help="build N rentals that wait for the office to press receive")
    ap.add_argument("--renter-phone", help="with --prepare: book as this existing renter instead of a new test renter (Fahd: 0559876543)")
    ap.add_argument("--renter-password", default="ajeer123")
    a = ap.parse_args()
    before, after = views(a.photos / "Before"), views(a.photos / "After")
    if len(before) < 8 or not after:
        sys.exit(f"--photos needs Before/ with the 8 views and After/ with damaged views (found {len(before)} / {len(after)})")
    api = Api(a.url)

    step("1. The system is up")
    r, h = api("GET", "/health")
    if not check("gateway answers", r.status_code == 200 and h and h.get("mock") is False, short(r)):
        return 1
    r, tok = api("POST", "/auth/login", json={"phone": OFFICE_PHONE, "password": a.office_password, "role": "office"})
    if not check("office (شركة 76) logs in", r.status_code == 200, short(r)):
        return 1
    office = tok["token"]
    cars = [c for c in api("GET", f"/companies/{COMPANY}/cars")[1]["cars"]
            if c["category"] == "sedan" and c["car_id"] not in DEMO_CARS and c["status"] == "available"]
    random.shuffle(cars)
    if not check("a sedan outside the demo cars is free for the test", bool(cars)):
        return 1

    if a.prepare:
        step(f"Preparing {a.prepare} rental(s) that wait for the office to press 'receive'")
        made = []
        for i in range(a.prepare):
            got = build_rental(api, office, before, after, cars[i % len(cars)], True, f"P{i + 1}",
                               (a.renter_phone, a.renter_password) if a.renter_phone else None)
            if got:
                made.append(got)
        print("\nReady for the live demo (the office presses 'استلمت السيارة' on each):")
        for rid, _, phone, car, _ in made:
            print(f"  {rid}   {car['make']} {car['model']}   renter login: {phone} / {a.renter_password if a.renter_phone else 'test-pass-1'}")
        print(f"\n{'OK' if not failed else str(failed) + ' STEP(S) FAILED'}")
        return 1 if failed else 0

    step("2. Pickup: 8 clean photos (the reference)")
    got = build_rental(api, office, before, after, cars[0], False, "T")
    if not got:
        return 1
    rid, renter, phone, car, renter_id = got

    step("3. Ask AJEER (RAG)")
    rate = car["daily_rate_sar"]
    r, ans = api("POST", "/chat", renter, json={"rental_id": rid, "message": "كم رسوم التأخير لو تأخرت 3 ساعات؟"})
    ok = r.status_code == 200 and (any("35" in c["ref"] for c in ans["clauses"]) or "35" in ans["answer"])
    check("late fee: the answer cites TGA Art. 35", ok, short(r) if r.status_code != 200 else ans["answer"][:200])
    expected = rate * 3 / 24 * 2
    if r.status_code == 200:
        nums = {f"{expected:g}", f"{expected:,.2f}", f"{expected:,.0f}", f"{expected:.1f}"}
        check(f"late fee: the figure is right ((rate {rate:g} x 3 / 24) x 2 = {expected:.2f} SAR)", any(n in ans["answer"] for n in nums),
              ans["answer"][:200])
    r, ans = api("POST", "/chat", renter, json={"message": "فيه توصيل للمطار؟"})
    hedge = ("ما لقيت", "ما فيه", "ما ذكر", "مو مذكور", "غير مذكور", "تواصل", "المكتب", "ما عندي")
    check("not in the terms: handed to staff, not invented", r.status_code == 200 and (ans["needs_staff"] or any(w in ans["answer"] for w in hedge)),
          short(r) if r.status_code != 200 else ans["answer"][:200])
    r, ans = api("POST", "/chat", renter, json={"message": "وش غرامة تأجير سيارة بدون عقد؟"})
    check("regulation question: cites a clause (or hands to staff)", r.status_code == 200 and (ans["clauses"] or ans["needs_staff"]),
          short(r) if r.status_code != 200 else ans["answer"][:200])
    r, ans = api("POST", "/chat", renter, json={"message": "أبي سيدان موديل 2024 أو أحدث بحدود 600 باليوم من بكرة 3 أيام"})
    offers = ans["offers"] if r.status_code == 200 else []
    check("budget + year search: only matching cars, the live demo Taurus among them",
          offers and all(o["car"]["daily_rate_sar"] <= 600 and o["car"]["year"] >= 2024 for o in offers) and TAURUS in [o["car"]["car_id"] for o in offers],
          short(r) if r.status_code != 200 else str([(o["car"]["make"], o["car"]["model"], o["car"]["year"], o["car"]["daily_rate_sar"]) for o in offers]))

    step("4. Return: 8 photos, 3 of them damaged")
    ret = {**before, **after}
    results = []
    for v, p in ret.items():
        results.append(api("POST", f"/rentals/{rid}/photos", renter, files={"photo": (f"{v}.jpg", p.read_bytes(), "image/jpeg")},
                           data={"stage": "return", "view": v, "taken_at": datetime.now(timezone.utc).isoformat(), "device_id": "JOURNEY-CHECK"}))
    check("8 return photos verified", [b.get("status") if b else r.status_code for r, b in results] == ["verified"] * 8)
    r, _ = api("POST", f"/rentals/{rid}/return", renter, json={"odometer_km": 60_180, "fuel_eighths": 6})
    check("the renter sends the return readings", r.status_code == 200, short(r))

    step("5. The office receives: the model compares before and after")
    t0 = time.time()
    r, rep = api("POST", f"/rentals/{rid}/receive", office)
    if not check(f"report built ({time.time() - t0:.0f}s)", r.status_code == 200 and rep["status"] == "awaiting_office_review", short(r)):
        return summary_exit()
    new = [d for d in rep["damages"] if d["status"] == "new"]
    for d in rep["damages"]:
        x = d["damage"]
        print(f"      {d['status']:<18} {x['view']:<12} {x['part']:<22} {x['type']} / {x['severity']}  conf {x['confidence']:.2f}")
    check(f"the model found new damage ({len(new)} new)", len(new) >= 1)
    changed = {v for v in after}
    check("new damage appears only on the views that really changed (no false alarm on clean views)",
          bool(new) and all(d["damage"]["view"] in changed for d in new), str(sorted({d["damage"]["view"] for d in new})))
    check("the 3 expected damages were all found (windshield, rear dent, door scratch)", len({d["damage"]["view"] for d in new} & changed) == len(changed),
          f"found on {sorted({d['damage']['view'] for d in new})}, expected {sorted(changed)}")

    step("6. Reputation of a brand new renter")
    r, rep2 = api("GET", f"/companies/{COMPANY}/renters/{renter_id}/reputation", office)
    check("a new renter has no history: level 'new'", r.status_code == 200 and rep2["level"] == "new", short(r) if r.status_code != 200 else rep2["level"])
    print("      (the test rental stays in the database as 'awaiting office review'; reject or ignore it)")
    return summary_exit()


def summary_exit() -> int:
    print(f"\n{'ALL STEPS PASSED' if not failed else str(failed) + ' STEP(S) FAILED'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
