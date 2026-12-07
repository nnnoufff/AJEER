"""Tamper-proof photo storage — Member 4.

Each upload is a new file: <PHOTO_DIR>/<rental_id>/<stage>/<view>-<photo_id>.<ext>, never overwritten.
A retake is a new photo; the latest photo of a view is the one used. The SHA-256 of the bytes is stored
with the metadata, and every upload, verification and tampering is written to the append-only audit log.

Paths: the database keeps `url` = /data/photos/<relative path> (what the browser loads, served by main.py).
In Docker PHOTO_DIR is /data/photos, so the url is also the file path the vision service reads.
Outside Docker, file_path() maps the url to PHOTO_DIR.
"""

import hashlib
from datetime import datetime
from pathlib import Path

from sqlalchemy import select

from ajeer_contracts.common import View
from ajeer_contracts.gateway import PhotoRecord, PhotoStage, PhotoStatus, RentalStatus
from app import db
from app.config import settings
from app.models import CarRow, PhotoBlobRow, PhotoRow, RentalRow

URL_PREFIX = "/data/photos/"
MAX_BYTES = 15 * 1024 * 1024
# Magic bytes of the formats the vision service decodes.
_FORMATS = ((b"\xff\xd8\xff", "jpg"), (b"\x89PNG\r\n\x1a\n", "png"))
# Which rental status accepts which photos.
_STAGE_NEEDS = {
    PhotoStage.pickup: RentalStatus.contracted,  # before the renter acknowledges the pickup report
    PhotoStage.return_: RentalStatus.active,
    PhotoStage.incident: RentalStatus.active,  # Ask AJEER scratch photo, information only
}


def _ext(data: bytes) -> str:
    for magic, ext in _FORMATS:
        if data.startswith(magic):
            return ext
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    raise db.Conflict("bad_image", "the photo must be a JPEG, PNG or WebP image")


def file_path(url: str) -> Path:
    """The file behind a stored url. Refuses anything outside PHOTO_DIR."""
    if not url.startswith(URL_PREFIX):
        raise ValueError(f"not a photo url: {url}")
    root = Path(settings.photo_dir).resolve()
    p = (root / url.removeprefix(URL_PREFIX)).resolve()
    if root not in p.parents:
        raise ValueError(f"photo url outside the photo folder: {url}")
    return p


def _keep_copy(s, url: str, data: bytes) -> None:
    if settings.photo_db_copy and s.get(PhotoBlobRow, url) is None:
        s.add(PhotoBlobRow(url=url, data=data))


def local_file(url: str) -> Path:
    """file_path(), and with PHOTO_DB_COPY the file is first restored from the database if the disk lost it."""
    p = file_path(url)
    if settings.photo_db_copy and not p.is_file():
        with db.session() as s:
            blob = s.get(PhotoBlobRow, url)
            if blob is not None:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(blob.data)
                try:
                    p.chmod(0o444)
                except OSError:
                    pass
    return p


def _record(row: PhotoRow) -> PhotoRecord:
    return PhotoRecord(photo_id=row.photo_id, rental_id=row.rental_id, stage=row.stage, view=row.view, url=row.url,
                       sha256=row.sha256, taken_at=row.taken_at, lat=row.lat, lng=row.lng, device_id=row.device_id,
                       locked=True, status=row.status)


def lock_photo(
    rental_id: str,
    stage: PhotoStage,
    view: View,
    image_bytes: bytes,
    taken_at: datetime,
    lat: float | None,
    lng: float | None,
    device_id: str,
) -> PhotoRecord:
    """Hash, store write-once, record metadata, write an audit log entry."""
    if not image_bytes:
        raise db.Conflict("bad_image", "the photo is empty")
    if len(image_bytes) > MAX_BYTES:
        raise db.Conflict("photo_too_large", "the photo is larger than 15 MB")
    if taken_at.tzinfo is None:
        raise db.Conflict("invalid_dates", "taken_at needs a timezone")
    ext = _ext(image_bytes)
    stage, view = PhotoStage(stage), View(view)
    digest = hashlib.sha256(image_bytes).hexdigest()
    with db.session() as s:
        rental = db._get(s, RentalRow, rental_id, "rental")
        if rental.status != _STAGE_NEEDS[stage].value:
            raise db.Conflict("wrong_stage", f"{stage.value} photos need a {_STAGE_NEEDS[stage].value} rental, not {rental.status}")
        if stage is PhotoStage.pickup:
            db.check_pickup_day(rental.start_at)
        if stage is PhotoStage.return_ and rental.odometer_km is not None:
            raise db.Conflict("return_sent", "the return was already sent: its photos are locked")
        photo_id = db._next_id(s, PhotoRow, "photo", "PH-{:06d}")
        url = f"{URL_PREFIX}{rental_id}/{stage.value}/{view.value}-{photo_id}.{ext}"
        path = file_path(url)
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "xb") as f:  # "x": fails if the file exists, so nothing is ever overwritten
            f.write(image_bytes)
        try:
            path.chmod(0o444)  # read-only on disk as well
        except OSError:
            pass
        _keep_copy(s, url, image_bytes)
        row = PhotoRow(photo_id=photo_id, rental_id=rental_id, stage=stage.value, view=view.value, url=url, sha256=digest,
                       taken_at=taken_at, lat=lat, lng=lng, device_id=device_id, status=PhotoStatus.verified.value)
        s.add(row)
        db._audit(s, "photo_locked", None, {"photo_id": photo_id, "rental_id": rental_id, "stage": stage.value,
                                            "view": view.value, "sha256": digest})
        return _record(row)


def latest_photos(rental_id: str, stage: PhotoStage) -> dict[View, PhotoRecord]:
    """The latest photo of each view (a retake replaces the earlier photo for use, not on disk)."""
    with db.session() as s:
        rows = s.scalars(select(PhotoRow).where(PhotoRow.rental_id == rental_id, PhotoRow.stage == PhotoStage(stage).value)
                         .order_by(PhotoRow.photo_id))
        return {View(r.view): _record(r) for r in rows}


def verify_photo(photo_id: str) -> PhotoStatus:
    """Recompute the hash and compare it with the stored one.
    Mismatch -> PhotoStatus.tampered: write an audit log entry; the photo is excluded from charging."""
    with db.session() as s:
        row = db._get(s, PhotoRow, photo_id, "photo")
        try:
            ok = hashlib.sha256(local_file(row.url).read_bytes()).hexdigest() == row.sha256
        except (OSError, ValueError):
            ok = False  # a missing file is treated as tampered
        status = PhotoStatus.verified if ok else PhotoStatus.tampered
        db._audit(s, "photo_verified" if ok else "photo_tampered", None, {"photo_id": photo_id, "rental_id": row.rental_id})
        if row.status != status.value:  # the only column of a photo that ever changes
            row.status = status.value
        return status


def audit(event: str, actor_id: str | None, details: dict) -> None:
    """Append-only audit log."""
    with db.session() as s:
        db._audit(s, event, actor_id, details)


def photo_by_url(rental_id: str, url: str, stage: PhotoStage) -> PhotoRecord | None:
    """A stored photo of this rental and stage, by its url (the url the chat sends back)."""
    with db.session() as s:
        row = s.scalars(select(PhotoRow).where(PhotoRow.rental_id == rental_id, PhotoRow.url == url,
                                               PhotoRow.stage == PhotoStage(stage).value)).first()
        return _record(row) if row else None


MAX_CAR_PHOTOS = 6


def save_car_photo(car_id: str, image_bytes: bytes) -> list[str]:
    """An office photo of one of its cars (shown to renters). Stored under PHOTO_DIR/cars/<car_id>/, served by
    /data/photos like the inspection photos. Returns the car's photo urls (the first is the cover)."""
    if not image_bytes:
        raise db.Conflict("bad_image", "the photo is empty")
    if len(image_bytes) > MAX_BYTES:
        raise db.Conflict("photo_too_large", "the photo is larger than 15 MB")
    ext = _ext(image_bytes)
    with db.session() as s:
        car = db._get(s, CarRow, car_id, "car")
        urls = list(car.photo_urls or [])
        if len(urls) >= MAX_CAR_PHOTOS:
            raise db.Conflict("too_many_photos", f"a car has at most {MAX_CAR_PHOTOS} photos: remove one first")
        name = hashlib.sha256(image_bytes).hexdigest()[:16]
        url = f"{URL_PREFIX}cars/{car_id}/{name}.{ext}"
        if url not in urls:
            path = file_path(url)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(image_bytes)
            _keep_copy(s, url, image_bytes)
            urls.append(url)
        car.photo_urls = urls
        db._audit(s, "car_photo_added", None, {"car_id": car_id, "url": url})
        return urls


def remove_car_photo(car_id: str, url: str) -> list[str]:
    """Take a photo off the car (the file stays on disk; nothing is deleted)."""
    with db.session() as s:
        car = db._get(s, CarRow, car_id, "car")
        urls = [u for u in (car.photo_urls or []) if u != url]
        car.photo_urls = urls
        db._audit(s, "car_photo_removed", None, {"car_id": car_id, "url": url})
        return urls
