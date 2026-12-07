"""Replace the example offices and cars with the real catalog from an Excel file.

One sheet per rental office: columns "السيارة" (car) and "Daily Price (SAR)" (and optionally "Model" = year).

  cd backend/gateway
  python scripts/replace_catalog.py AJEER_Data.xlsx                 # dry run: prints what it would do, changes nothing
  python scripts/replace_catalog.py AJEER_Data.xlsx --apply         # wipes the old data and loads the new

Uses DATABASE_URL (same as the gateway). Back up first:  pg_dump -U ajeer ajeer > backup.sql

What --apply deletes: ALL rentals, photos, reports, payments, cars, companies and office users (they belong to the
example data). Renter accounts and the audit log stay (use --drop-renters to remove renters too).
"""

import argparse
import secrets
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import openpyxl  # noqa: E402
from sqlalchemy import delete, select  # noqa: E402

from app import db  # noqa: E402
from app.auth import hash_password  # noqa: E402
from app.models import (  # noqa: E402
    CarRow, CompanyRow, CounterRow, PaymentRow, PhotoRow, RentalRow, ReportDamageRow, ReturnReportRow, UserRow,
)

# Arabic name in the sheet -> (make, model, category, seats). category: sedan | suv | family.
# Seats are typical values, not the real ones: correct them per car when the offices confirm.
CARS = {
    "رولز رويس كولينان": ("Rolls-Royce", "Cullinan", "suv", 5),
    "رولز رويس فانتوم": ("Rolls-Royce", "Phantom", "sedan", 5),
    "رولز رويس قوست": ("Rolls-Royce", "Ghost", "sedan", 5),
    "مرسيدس G63": ("Mercedes-Benz", "G63", "suv", 5),
    "مرسيدس الجوهرة 500": ("Mercedes-Benz", "S 500", "sedan", 5),
    "مرسيدس الجوهرة 450": ("Mercedes-Benz", "S 450", "sedan", 5),
    "مرسيدس الجوهرة": ("Mercedes-Benz", "S-Class", "sedan", 5),
    "مرسيدس S 450": ("Mercedes-Benz", "S 450", "sedan", 5),
    "مرسيدس A 200": ("Mercedes-Benz", "A 200", "sedan", 5),
    "مرسيدس C200": ("Mercedes-Benz", "C 200", "sedan", 5),
    "لكزس LX 600": ("Lexus", "LX 600", "suv", 7),
    "لكزس ES 300": ("Lexus", "ES 300", "sedan", 5),
    "لكزس ES 250": ("Lexus", "ES 250", "sedan", 5),
    "ليكزس اف سبورت": ("Lexus", "F Sport", "sedan", 5),
    "جيب لكزس": ("Lexus", "LX", "suv", 7),
    "بي إم 735": ("BMW", "735", "sedan", 5),
    "بي إم 520": ("BMW", "520", "sedan", 5),
    "بي إم 420": ("BMW", "420", "sedan", 5),
    "بي ام الفئة السابعة": ("BMW", "7 Series", "sedan", 5),
    "بي ام دبليو": ("BMW", "BMW", "sedan", 5),
    "رنج روفر فوج": ("Land Rover", "Range Rover Vogue", "suv", 5),
    "رنج روفر سبورت": ("Land Rover", "Range Rover Sport", "suv", 5),
    "رنج روفر": ("Land Rover", "Range Rover", "suv", 5),
    "ديفندر": ("Land Rover", "Defender", "suv", 5),
    "جيب لاند": ("Land Rover", "Land Rover", "suv", 5),
    "باترول بلاتينيوم": ("Nissan", "Patrol Platinum", "suv", 7),
    "باترول SE": ("Nissan", "Patrol SE", "suv", 7),
    "لاندكروزر GXR": ("Toyota", "Land Cruiser GXR", "suv", 7),
    "لاندكروزر GX": ("Toyota", "Land Cruiser GX", "suv", 7),
    "لاند كروزر فيكسار": ("Toyota", "Land Cruiser VXR", "suv", 7),
    "جمس يوكن": ("GMC", "Yukon", "suv", 7),
    "جيمس يوكن": ("GMC", "Yukon", "suv", 7),
    "جمس تاهو": ("Chevrolet", "Tahoe", "suv", 7),
    "تاهو": ("Chevrolet", "Tahoe", "suv", 7),
    "جمس سيرا": ("GMC", "Sierra", "suv", 5),
    "جمس سلفرادو": ("Chevrolet", "Silverado", "suv", 5),
    "شاص": ("Toyota", "Land Cruiser Pickup", "suv", 5),
    "شاص ربع مصندق": ("Toyota", "Land Cruiser Pickup", "suv", 5),
    "هايلوكس": ("Toyota", "Hilux", "suv", 5),
    "جيب رانجلر": ("Jeep", "Wrangler", "suv", 5),
    "جيب رانجلر ربع": ("Jeep", "Wrangler", "suv", 5),
    "جراند شروكي": ("Jeep", "Grand Cherokee", "suv", 5),
    "دوج تشارجر": ("Dodge", "Charger", "sedan", 5),
    "فورد تورس": ("Ford", "Taurus", "sedan", 5),
    "تورس": ("Ford", "Taurus", "sedan", 5),
    "أكسنت": ("Hyundai", "Accent", "sedan", 5),
    "بورش": ("Porsche", "Porsche", "sedan", 4),
    "جي كلاس": ("Mercedes-Benz", "G-Class", "suv", 5),
}

SKIP_ROW_PREFIXES = ("الأسعار", "#")


def read_workbook(path: Path, default_year: int) -> list[dict]:
    """[{name, cars: [{make, model, year, category, seats, daily_rate_sar}]}] - one entry per sheet."""
    offices, unknown = [], []
    for ws in openpyxl.load_workbook(path, data_only=True):
        header = [str(c).strip() if c is not None else "" for c in next(ws.iter_rows(values_only=True))]
        name_col = header.index("السيارة")
        price_col = next(i for i, h in enumerate(header) if h.startswith("Daily Price"))
        year_col = header.index("Model") if "Model" in header else None
        cars = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            label, price = row[name_col], row[price_col]
            if label is None or str(label).startswith(SKIP_ROW_PREFIXES) or not isinstance(price, (int, float)):
                continue  # footnotes and the small availability table next to the prices
            label = str(label).strip()
            if label not in CARS:
                unknown.append(f"{ws.title}: {label}")
                continue
            make, model, category, seats = CARS[label]
            year = int(row[year_col]) if year_col is not None and row[year_col] else default_year
            cars.append(dict(make=make, model=model, year=year, category=category, seats=seats,
                             daily_rate_sar=Decimal(str(price))))
        offices.append({"name": ws.title.strip(), "cars": cars})
    if unknown:
        sys.exit("Cars without a mapping in CARS (add them to the script):\n  " + "\n  ".join(unknown))
    return offices


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("xlsx", type=Path)
    p.add_argument("--apply", action="store_true", help="write to the database (default: dry run)")
    p.add_argument("--city", default="الرياض", help="city of every office (the Excel has no city)")
    p.add_argument("--default-year", type=int, default=2023, help="model year when the sheet has none")
    p.add_argument("--start-company", type=int, default=11,
                   help="first company number (CO-11...). Not CO-01..05: the policy service already holds policies under those ids")
    p.add_argument("--drop-renters", action="store_true", help="also delete renter accounts")
    a = p.parse_args()

    offices = read_workbook(a.xlsx, a.default_year)
    for i, o in enumerate(offices):
        print(f"CO-{a.start_company + i:02d}  {o['name']}  ({len(o['cars'])} cars)")
        for c in o["cars"][:3]:
            print(f"    {c['make']} {c['model']} {c['year']}  {c['category']}  {c['daily_rate_sar']} SAR")
    if not a.apply:
        print("\nDry run: nothing changed. Add --apply to write.")
        return

    db.configure()
    logins = []
    with db.session() as s:
        # children first (foreign keys)
        for table in (ReportDamageRow, ReturnReportRow, PaymentRow, PhotoRow, RentalRow, CarRow):
            s.execute(delete(table))
        s.execute(delete(UserRow).where(UserRow.role == "office") if not a.drop_renters else delete(UserRow))
        s.execute(delete(CompanyRow))
        s.flush()
        for i, o in enumerate(offices):
            n = a.start_company + i
            cid = f"CO-{n:02d}"
            s.add(CompanyRow(company_id=cid, name=o["name"], city=a.city, address=""))
            s.flush()
            for j, c in enumerate(o["cars"], start=1):
                s.add(CarRow(car_id=f"CAR-{n:02d}{j:02d}", company_id=cid, plate=f"TBD-{cid}-{j:03d}",  # real plates: fill in later
                             status="available", **c))
            password = secrets.token_urlsafe(9)
            phone = f"05000{n:02d}000"  # placeholder: change to the office's real mobile number
            uid = f"U-{n:02d}0"
            s.add(UserRow(user_id=uid, role="office", name=f"موظف {o['name']}", phone=phone, company_id=cid,
                          password_hash=hash_password(password)))
            logins.append((cid, o["name"], phone, password))
        # ids handed out later by the app must not collide with these
        for name, value in (("company", a.start_company + len(offices) - 1), ("car", 0)):
            row = s.get(CounterRow, name)
            if row is None:
                s.add(CounterRow(name=name, value=value))
            elif name == "company":
                row.value = max(row.value, value)
    print("\nDone. Office logins (phone / temporary password):")
    for cid, name, phone, pw in logins:
        print(f"  {cid}  {name}: {phone} / {pw}")
    print(f"{datetime.now(timezone.utc):%F %T} UTC")


if __name__ == "__main__":
    main()
