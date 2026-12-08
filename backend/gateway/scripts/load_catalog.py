"""Replace everything in the database with the real offices and cars (app/catalog.json), and load their photos.

  cd backend/gateway
  python scripts/load_catalog.py                         # dry run: what it would delete and load
  python scripts/load_catalog.py --apply --photos DIR    # wipe, seed catalog.json, load photos from DIR/<source>/

DIR/<source>/ is the car's folder from catalog.json ("CO-01/CAR-01"): main.* is the cover, the other files follow by
name. Photos go through storage.save_car_photo, so with PHOTO_DB_COPY=true they are also kept in the database
(Hugging Face Space). Uses DATABASE_URL, PHOTO_DIR and SEED_OFFICE_PASSWORD like the gateway. Back up first.

--apply deletes ALL rows (bookings, photos, reports, payments, extensions, cars, offices, office terms, every account
and the id counters). The audit log stays.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, func, select  # noqa: E402

from app import db, storage  # noqa: E402
from app.config import settings  # noqa: E402
from app.models import (  # noqa: E402
    CarRow, CompanyRow, CounterRow, ExtensionRow, OfficeTermsRow, PaymentRow, PhotoBlobRow, PhotoRow, RentalRow,
    ReportDamageRow, ReturnReportRow, UserRow,
)

# Children first (foreign keys).
WIPE = (ReportDamageRow, ReturnReportRow, PaymentRow, ExtensionRow, PhotoRow, PhotoBlobRow, RentalRow, OfficeTermsRow,
        CarRow, UserRow, CompanyRow, CounterRow)
IMAGES = (".jpg", ".jpeg", ".png")  # what storage accepts (webp is converted by the office page, not here)


def photo_files(folder: Path) -> list[Path]:
    files = sorted(p for p in folder.glob("*") if p.suffix.lower() in IMAGES)
    return sorted(files, key=lambda p: p.stem.lower() != "main")  # the cover first


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true", help="write to the database (default: dry run)")
    p.add_argument("--photos", type=Path, help="folder with <office>/<car>/ photo folders")
    a = p.parse_args()

    data = json.loads(db.CATALOG.read_text(encoding="utf-8"))
    db.configure()
    with db.session() as s:
        for t in WIPE:
            print(f"  {t.__tablename__}: {s.scalar(select(func.count()).select_from(t))} rows to delete")
    print(f"Load: {len(data['companies'])} offices, {len(data['cars'])} cars")
    if a.photos:
        n = sum(len(photo_files(a.photos / c["source"])) for c in data["cars"] if (a.photos / c["source"]).is_dir())
        print(f"Photos: {n} files under {a.photos}")
    if not settings.seed_office_password:
        print("SEED_OFFICE_PASSWORD is empty: no office login will be created.")
    if not a.apply:
        print("\nDry run: nothing changed. Add --apply to write.")
        return

    with db.session() as s:
        for t in WIPE:
            s.execute(delete(t))
    db.seed_catalog()
    loaded = 0
    for c in data["cars"]:
        folder = a.photos / c["source"] if a.photos else None
        if folder and folder.is_dir():
            for f in photo_files(folder)[: storage.MAX_CAR_PHOTOS]:
                storage.save_car_photo(c["car_id"], f.read_bytes())
                loaded += 1
    print(f"Done: {len(data['companies'])} offices, {len(data['cars'])} cars, {loaded} photos.")
    for u in data["users"] if settings.seed_office_password else []:
        print(f"  {u['company_id']} login: {u['phone']}")


if __name__ == "__main__":
    main()
