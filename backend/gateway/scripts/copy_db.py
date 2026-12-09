"""Copy the whole database to another PostgreSQL (e.g. a Neon project in a region closer to the Space).

  cd backend/gateway
  $env:OLD_DATABASE_URL = "postgresql://...old..."     # the database to copy from: only read, never changed
  $env:NEW_DATABASE_URL = "postgresql://...new..."     # the database to copy into
  python scripts/copy_db.py            # dry run: row counts on both sides
  python scripts/copy_db.py --apply    # empty NEW, copy every table from OLD, then compare the row counts

Copies every table of app/models.py (offices, users, cars, rentals, photos and photo_blobs, reports, payments,
extensions, office terms, counters, audit log). --apply first deletes ALL rows in NEW, including what the gateway
seeded there by itself. Stop the Space or keep it idle while this runs. The URLs are read from the environment only.
"""

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, func, inspect, select, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app import db  # noqa: E402
from app.models import Base  # noqa: E402

BATCH = 200


def counts(engine, tables) -> dict[str, int | None]:
    have = set(inspect(engine).get_table_names())
    with engine.connect() as conn:
        return {t.name: (conn.scalar(select(func.count()).select_from(t)) if t.name in have else None) for t in tables}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="empty NEW and copy OLD into it")
    args = ap.parse_args()

    old_url, new_url = os.getenv("OLD_DATABASE_URL", "").strip(), os.getenv("NEW_DATABASE_URL", "").strip()
    if not old_url or not new_url:
        print("Set OLD_DATABASE_URL and NEW_DATABASE_URL first.")
        return 2
    if make_url(db._url(old_url)).set(password=None) == make_url(db._url(new_url)).set(password=None):
        print("OLD and NEW are the same database: refusing to copy a database onto itself.")
        return 2

    old = create_engine(db._url(old_url))  # read only: no create_all on the source
    new = db.configure(new_url)  # creates any missing table or column in NEW
    tables = Base.metadata.sorted_tables  # parents first

    print(f"OLD: {make_url(db._url(old_url)).host or old_url}")
    print(f"NEW host: {make_url(db._url(new_url)).host}\n")
    before_old, before_new = counts(old, tables), counts(new, tables)
    print(f"{'table':18s} {'OLD':>7s} {'NEW now':>8s}")
    for t in tables:
        print(f"{t.name:18s} {str(before_old[t.name]):>7s} {str(before_new[t.name]):>8s}")
    if not args.apply:
        print("\nDry run. Add --apply to empty NEW and copy OLD into it.")
        return 0

    old_cols = {t: {c["name"] for c in inspect(old).get_columns(t)} for t in inspect(old).get_table_names()}
    with new.begin() as dst:
        for t in reversed(tables):  # children first
            dst.execute(t.delete())
        with old.connect() as src:
            for t in tables:
                if t.name not in old_cols:
                    print(f"  {t.name}: not in OLD, left empty")
                    continue
                cols = [c for c in t.columns if c.name in old_cols[t.name]]
                rows = src.execution_options(yield_per=BATCH).execute(select(*cols))
                n = 0
                for part in rows.partitions():
                    dst.execute(t.insert(), [dict(r._mapping) for r in part])
                    n += len(part)
                print(f"  {t.name}: {n} rows")
        if new.dialect.name == "postgresql":  # the audit log id keeps counting from the copied rows
            dst.execute(text("SELECT setval(pg_get_serial_sequence('audit_log', 'id'), "
                             "COALESCE((SELECT MAX(id) FROM audit_log), 0) + 1, false)"))

    after = counts(new, tables)
    bad = [t.name for t in tables if (before_old[t.name] or 0) != (after[t.name] or 0)]
    print("\nAll row counts match." if not bad else f"\nRow counts differ in: {', '.join(bad)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
