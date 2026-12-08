"""Demo bookings, one in each status, on the RUNNING local system (deploy/local/start-local.ps1), for showing AJEER.

  cd backend/gateway
  python -X utf8 scripts/stage_demo.py            # adds them (about 5 minutes: real vision on every return)
  python -X utf8 scripts/stage_demo.py --clear    # removes them and frees their cars; nothing else is touched

Everything goes through the gateway's own API (real vision, policy and decision; payment and Tajeer are the usual
mocks), as one renter account, "عميل العرض", at office CO-11. Its login is saved in data/local/demo_renter.txt
(git-ignored). The office logs in with its own account (phone 0500011000, SEED_OFFICE_PASSWORD from the root .env).

Bookings (each on its own car of CO-11):
  requested                 waiting for the office (starts in 5 days)
  rejected                  the office refused, refunded
  contracted                accepted; the pickup photos are left for you to take live
  active                    pickup done (8 photos, readings)
  awaiting_office_review    returned; vision compared the photos, the office has not reviewed yet
  awaiting_renter           reviewed and approved, the renter has not paid
  disputed                  the renter disputed the report
  closed                    paid, the car is free again
Bookings you make yourself (any other account) are never touched, also not by --clear.
"""

import argparse
import secrets
import sqlite3
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
LOCAL = ROOT / "data/local"
LOGIN_FILE = LOCAL / "demo_renter.txt"
PHONE = "0599900001"
NAME = "عميل العرض"
OFFICE, OFFICE_PHONE = "CO-11", "0500011000"
PICKUP = {"الأمام": "front", "خلف": "rear", "يمين": "right", "يسار": "left", "أمام يمين": "front_right",
          "أمام يسار": "front_left", "خلف يمين": "rear_right", "خلف يسار": "rear_left"}
RETURN = {"امام يمين": "front_right", "أمام يمين": "front_right", "خلف يمين": "rear_right", "يسار": "left"}
# status -> car (the less expensive cars of CO-11, so the showpiece cars stay free for live testing)
PLAN = {"requested": "CAR-1115", "rejected": "CAR-1112", "contracted": "CAR-1108", "active": "CAR-1114",
        "awaiting_office_review": "CAR-1107", "awaiting_renter": "CAR-1113", "disputed": "CAR-1105",
        "closed": "CAR-1109"}


def env_value(key: str) -> str:
    """A value from the root .env, used and never printed."""
    env = ROOT / ".env"
    if env.is_file():
        for line in env.read_bytes().decode("utf-8", "ignore").splitlines():
            if line.strip().startswith(f"{key}="):
                return line.split("=", 1)[1].strip().strip('"')
    return ""


class Api:
    def __init__(self, base: str):
        import httpx  # noqa: PLC0415 — --clear runs with any Python

        self.c = httpx.Client(base_url=base, timeout=300)

    def __call__(self, method, url, token=None, **kw):
        r = self.c.request(method, url, headers={"Authorization": f"Bearer {token}"} if token else {}, **kw)
        if r.status_code >= 400:
            sys.exit(f"{method} {url} -> HTTP {r.status_code}: {r.text[:300]}")
        return r.json()


def views(folder: Path, names: dict) -> dict:
    return {names[p.stem]: p for p in folder.iterdir() if p.stem in names and p.suffix.lower() in (".jpg", ".jpeg")}


def renter_login(api: Api) -> str:
    if LOGIN_FILE.is_file():
        pw = LOGIN_FILE.read_text(encoding="utf-8").split("password:")[1].strip()
        return api("POST", "/auth/login", json={"phone": PHONE, "password": pw, "role": "renter"})["token"]
    pw = secrets.token_urlsafe(9)
    me = api("POST", "/auth/signup", json={"role": "renter", "name": NAME, "phone": PHONE, "password": pw})
    LOGIN_FILE.write_text(f"AJEER demo renter (local only)\nphone: {PHONE}\npassword: {pw}\n", encoding="utf-8")
    return me["token"]


def stage(api: Api, photos: Path) -> None:
    before, after = views(photos / "Before", PICKUP), views(photos / "After", RETURN)
    if len(before) < 8 or not after:
        sys.exit(f"{photos} needs Before/ with the 8 views and After/ with damaged views")
    pw = env_value("SEED_OFFICE_PASSWORD")
    if not pw:
        sys.exit("SEED_OFFICE_PASSWORD is not set in the root .env")
    office = api("POST", "/auth/login", json={"phone": OFFICE_PHONE, "password": pw, "role": "office"})["token"]
    renter = renter_login(api)
    if any(r["status"] not in ("cancelled",) for r in api("GET", "/me/rentals", renter)["rentals"]):
        sys.exit("The demo bookings are already there. Run with --clear first to start over.")

    now = datetime.now(timezone.utc)
    soon = now + timedelta(seconds=75)
    rid = {}
    for status, car in PLAN.items():
        start = now + timedelta(days=5) if status in ("requested", "rejected") else soon
        body = {"car_id": car, "start_at": start.isoformat(), "end_at": (start + timedelta(days=3)).isoformat(),
                "licence_expiry": "2030-01-01"}
        rid[status] = api("POST", "/rentals", renter, json=body)["rental_id"]
        api("POST", "/payments", renter, json={"rental_id": rid[status], "purpose": "booking"})
        if status == "rejected":
            api("POST", f"/rentals/{rid[status]}/reject", office)
        elif status != "requested":
            api("POST", f"/rentals/{rid[status]}/accept", office)
        print(f"  {rid[status]}  {car}  booked", flush=True)

    print("Waiting for the pickup time...", flush=True)
    time.sleep(max(0, (soon - datetime.now(timezone.utc)).total_seconds()) + 2)

    def upload(r, stage_, view, path):
        files = {"photo": (f"{view}.jpg", path.read_bytes(), "image/jpeg")}
        data = {"stage": stage_, "view": view, "taken_at": datetime.now(timezone.utc).isoformat(), "device_id": "DEMO"}
        return api("POST", f"/rentals/{r}/photos", renter, files=files, data=data)

    for status in ("active", "awaiting_office_review", "awaiting_renter", "disputed", "closed"):
        r = rid[status]
        for v, p in before.items():
            upload(r, "pickup", v, p)
        api("POST", f"/rentals/{r}/pickup/acknowledge", renter, json={"odometer_km": 24000, "fuel_eighths": 8})
        print(f"  {r}  pickup done", flush=True)
        if status == "active":
            continue
        for v, p in {**before, **after}.items():
            upload(r, "return", v, p)
        api("POST", f"/rentals/{r}/return", renter, json={"odometer_km": 24310, "fuel_eighths": 6})
        t0 = time.time()
        rep = api("POST", f"/rentals/{r}/receive", office)
        new = [d for d in rep["damages"] if d["status"] == "new"]
        print(f"  {r}  received, vision: {len(new)} new damage(s) ({time.time() - t0:.0f}s)", flush=True)
        if status == "awaiting_office_review":
            continue
        for n, d in enumerate(d for d in rep["damages"] if d["status"] in ("new", "needs_confirmation")):
            confirmed = n == 0  # the office confirms the first new damage (workshop quote 800 SAR), rejects the rest
            body = {"confirmed": True, "repair_cost_sar": 800} if confirmed else {"confirmed": False}
            rep = api("POST", f"/reports/{rep['report_id']}/damages/{d['damage']['damage_id']}/review", office, json=body)
        rep = api("POST", f"/reports/{rep['report_id']}/approve", office)
        if status == "disputed":
            api("POST", f"/reports/{rep['report_id']}/dispute", renter, json={"reason": "الخدش كان موجود وقت الاستلام"})
        elif status == "closed" and rep["status"] == "awaiting_renter":
            api("POST", "/payments", renter, json={"rental_id": r, "purpose": "return_report"})
        print(f"  {r}  report: {status}", flush=True)

    print("\nDone:")
    for status, r in rid.items():
        print(f"  {status:24} {r}")
    print(f"\nRenter login: {LOGIN_FILE}\nOffice login: phone {OFFICE_PHONE}, the office password from .env")


def clear(db_path: Path) -> None:
    con = sqlite3.connect(db_path)
    user = con.execute("SELECT user_id FROM users WHERE phone = ? AND role = 'renter'", (PHONE,)).fetchone()
    if not user:
        print("No demo bookings.")
        return
    rentals = con.execute("SELECT rental_id, car_id FROM rentals WHERE renter_id = ?", user).fetchall()
    ids = [r for r, _ in rentals]
    q = ",".join("?" * len(ids))
    with con:
        if ids:
            urls = [u for (u,) in con.execute(f"SELECT url FROM photos WHERE rental_id IN ({q})", ids)]
            con.execute(f"DELETE FROM photo_blobs WHERE url IN ({','.join('?' * len(urls))})", urls) if urls else None
            for u in urls:  # the photo files under data/local/photos
                f = db_path.parent / u.removeprefix("/data/")  # data/local/photos/...
                f.unlink(missing_ok=True)
            con.execute(f"DELETE FROM report_damages WHERE report_id IN (SELECT report_id FROM return_reports WHERE rental_id IN ({q}))", ids)
            for t in ("return_reports", "payments", "extensions", "photos"):
                con.execute(f"DELETE FROM {t} WHERE rental_id IN ({q})", ids)
            con.execute(f"DELETE FROM rentals WHERE rental_id IN ({q})", ids)
            # Free the cars, unless another (real) booking is still using them.
            for _, car in rentals:
                busy = con.execute("SELECT 1 FROM rentals WHERE car_id = ? AND status IN ('active', 'returned')", (car,)).fetchone()
                if not busy:
                    con.execute("UPDATE cars SET status = 'available' WHERE car_id = ? AND status IN ('rented', 'awaiting_review')", (car,))
        con.execute("DELETE FROM users WHERE user_id = ?", user)
    (db_path.parent / LOGIN_FILE.name).unlink(missing_ok=True)
    print(f"Removed {len(ids)} demo booking(s) and the demo renter. Your own bookings are untouched.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--clear", action="store_true", help="remove the demo bookings and free their cars")
    ap.add_argument("--gateway", default="http://127.0.0.1:8000")
    ap.add_argument("--photos", type=Path, default=LOCAL / "test_photos")
    ap.add_argument("--db", type=Path, default=LOCAL / "ajeer.db")
    a = ap.parse_args()
    clear(a.db) if a.clear else stage(Api(a.gateway), a.photos)
