"""Renter reputation — what an office sees when a booking request arrives.

Built only from facts the app already records, over ALL the renter's completed rentals at every company:
  - late returns   received_at is more than GRACE after end_at
  - damages        a damage the office confirmed (it is charged to the renter), on an approved report
  - fees           a late-return, fuel or extra-km fee on the report (extend / early return are normal use)
  - cancellations  rentals the renter cancelled (the app has no renter cancellation yet, so this stays 0)
Rules, not a formula, so the office can be told why: see level().
Facts are returned, never opinions; the page words them. A renter with little history is "new", never "bad".
"""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from ajeer_contracts.decision import FeeKind
from ajeer_contracts.gateway import DamageStatus, RenterReputation, RentalStatus, ReputationLevel, ReportStatus
from . import db
from .models import RentalRow, ReportDamageRow, ReturnReportRow

GRACE = timedelta(minutes=60)  # same hour the office would not charge for
MIN_HISTORY = 2  # completed rentals before we say anything
WATCH_PROBLEMS = 2  # rentals with a problem ...
WATCH_RATIO = 0.4  # ... and at least this share of the completed rentals
WATCH_CANCELLATIONS = 3
COMPLETED = (RentalStatus.returned.value, RentalStatus.closed.value)
# A report counts for damages once the office has approved it; before that the damage list is still a draft.
APPROVED = (ReportStatus.awaiting_renter.value, ReportStatus.disputed.value, ReportStatus.closed.value)
MISUSE_FEES = {FeeKind.late_return.value, FeeKind.fuel.value, FeeKind.extra_km.value}


def level(completed: int, problem_rentals: int, cancellations: int) -> ReputationLevel:
    """new: not enough history. watch: repeated problems or cancellations. trusted: everything else."""
    if completed < MIN_HISTORY:
        return ReputationLevel.new
    if problem_rentals >= WATCH_PROBLEMS and problem_rentals / completed >= WATCH_RATIO:
        return ReputationLevel.watch
    if cancellations >= WATCH_CANCELLATIONS:
        return ReputationLevel.watch
    return ReputationLevel.trusted


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def renter_reputation(renter_id: str) -> RenterReputation:
    with db.session() as s:
        rentals = list(s.scalars(select(RentalRow).where(RentalRow.renter_id == renter_id)))
        done = [r for r in rentals if r.status in COMPLETED]
        cancelled = sum(1 for r in rentals if r.status == "cancelled")
        late, damaged, fees, problems = set(), set(), set(), set()
        for r in done:
            if r.received_at and _utc(r.received_at) - _utc(r.end_at) > GRACE:
                late.add(r.rental_id)
            report = s.scalar(select(ReturnReportRow).where(ReturnReportRow.rental_id == r.rental_id))
            if report is None:
                continue
            if any(f.get("kind") in MISUSE_FEES and f.get("amount_sar", 0) > 0 for f in report.fees or []):
                fees.add(r.rental_id)
            if report.status in APPROVED and s.scalar(
                select(ReportDamageRow.damage_id).where(
                    ReportDamageRow.report_id == report.report_id,
                    ReportDamageRow.status == DamageStatus.confirmed.value,
                ).limit(1)
            ):
                damaged.add(r.rental_id)
        problems = late | damaged | fees
    return RenterReputation(
        renter_id=renter_id, level=level(len(done), len(problems), cancelled), completed_rentals=len(done),
        late_returns=len(late), damaged_rentals=len(damaged), fee_rentals=len(fees), cancellations=cancelled,
    )


def has_booked_with(renter_id: str, company_id: str) -> bool:
    """An office may look up only a renter who has booked with it (no browsing of other people's records)."""
    with db.session() as s:
        return s.scalar(select(RentalRow.rental_id).where(
            RentalRow.renter_id == renter_id, RentalRow.company_id == company_id).limit(1)) is not None
