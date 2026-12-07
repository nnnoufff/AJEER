"""Change-detection metrics — Member 1. Pure functions, used by scripts/eval_change.py.

A "case" is one view of one car: what /compare returned and the ground-truth boxes of the
damages that are really new (labelled on the return photo).

At a confidence threshold t the gateway treats a prediction as:
  charged  : is_new=True and confidence >= t       (status new)
  review   : is_new=None, or is_new=True and < t   (status needs_confirmation, never charged)
  ignored  : is_new=False                          (status pre_existing)
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.core.compare import iou


@dataclass
class Pred:
    bbox: list[int]
    is_new: bool | None
    confidence: float


@dataclass
class Case:
    preds: list[Pred]
    gt_new: list[list[int]]
    name: str = ""


@dataclass
class Report:
    threshold: float
    tp: int = 0  # charged and really new
    fp: int = 0  # charged but not new (a renter would be wrongly charged)
    fn: int = 0  # really new but not charged
    review: int = 0  # sent to staff
    review_hits: int = 0  # really-new damages that at least reached staff review
    gt: int = 0
    wrong: list[str] = field(default_factory=list)

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 1.0

    @property
    def recall(self) -> float:
        return self.tp / self.gt if self.gt else 1.0

    @property
    def recall_with_review(self) -> float:
        """New damages that were charged OR sent to staff (nothing slipped through)."""
        return (self.tp + self.review_hits) / self.gt if self.gt else 1.0

    def as_dict(self) -> dict:
        return {
            "threshold": self.threshold, "tp": self.tp, "fp": self.fp, "fn": self.fn, "gt_new": self.gt,
            "review": self.review, "precision": round(self.precision, 4), "recall": round(self.recall, 4),
            "recall_with_review": round(self.recall_with_review, 4),
        }


def _greedy(preds: list[list[int]], gts: list[list[int]], thr: float) -> tuple[set[int], set[int]]:
    """Indices of matched predictions and matched ground truth (one-to-one, by IoU)."""
    pairs = sorted(((iou(p, g), i, j) for i, p in enumerate(preds) for j, g in enumerate(gts)), reverse=True)
    mp, mg = set(), set()
    for ov, i, j in pairs:
        if ov < thr:
            break
        if i not in mp and j not in mg:
            mp.add(i)
            mg.add(j)
    return mp, mg


def evaluate(cases: list[Case], threshold: float, iou_thr: float = 0.3) -> Report:
    r = Report(threshold=threshold)
    for c in cases:
        charged = [p.bbox for p in c.preds if p.is_new is True and p.confidence >= threshold]
        review = [p.bbox for p in c.preds if p.is_new is None or (p.is_new is True and p.confidence < threshold)]
        mp, mg = _greedy(charged, c.gt_new, iou_thr)
        r.gt += len(c.gt_new)
        r.tp += len(mp)
        r.fp += len(charged) - len(mp)
        r.fn += len(c.gt_new) - len(mg)
        r.review += len(review)
        if len(charged) > len(mp):
            r.wrong.append(c.name)
        rest = [g for j, g in enumerate(c.gt_new) if j not in mg]
        _, mr = _greedy(review, rest, iou_thr)
        r.review_hits += len(mr)
    return r


def sweep(cases: list[Case], thresholds: list[float], iou_thr: float = 0.3) -> list[Report]:
    return [evaluate(cases, t, iou_thr) for t in thresholds]


def suggest_threshold(reports: list[Report], min_precision: float = 0.95) -> Report | None:
    """Lowest threshold whose charged precision >= min_precision (charges the most while
    keeping wrong charges rare). None if no threshold reaches it."""
    ok = [r for r in sorted(reports, key=lambda r: r.threshold) if r.precision >= min_precision and r.tp > 0]
    return ok[0] if ok else None


# ---------- review-based evaluation (scripts/review_eval.py) ----------
# No pixel labels needed: a person looks at each numbered box and writes what it really is.
#   pickup rows: truth = "damage" or "false"
#   return rows: truth = "new", "old" or "false"
# plus, per photo, how many real damages (pickup) / really-new damages (return) got no box at all.

PICKUP_TRUTH = {"damage", "false"}
RETURN_TRUTH = {"new", "old", "false"}


@dataclass
class ReviewRow:
    confidence: float
    truth: str
    is_new: bool | None = None  # return rows only
    type: str = ""


def _ratio(a: int, b: int) -> float | None:
    return round(a / b, 4) if b else None


def score_pickup(rows: list[ReviewRow], missed: int, threshold: float) -> dict:
    """Detection quality on single photos at a confidence threshold."""
    kept = [r for r in rows if r.confidence >= threshold]
    tp = sum(r.truth == "damage" for r in kept)
    fp = sum(r.truth == "false" for r in kept)
    # real damages: every row marked damage (kept or not) + damages the model never boxed
    real = sum(r.truth == "damage" for r in rows) + missed
    return {"threshold": threshold, "boxes": len(kept), "tp": tp, "false_alarms": fp, "real_damages": real,
            "precision": _ratio(tp, tp + fp), "recall": _ratio(tp, real)}


def score_return(rows: list[ReviewRow], missed_new: int, threshold: float) -> dict:
    """What the gateway would do at CONFIDENCE_THRESHOLD = threshold:
    charged = is_new True and confidence >= threshold; review = is_new None, or True below threshold."""
    charged = [r for r in rows if r.is_new is True and r.confidence >= threshold]
    review = [r for r in rows if r.is_new is None or (r.is_new is True and r.confidence < threshold)]
    good = sum(r.truth == "new" for r in charged)
    wrong = len(charged) - good  # a renter would pay for an old damage or a false alarm
    really_new = sum(r.truth == "new" for r in rows) + missed_new
    caught = good + sum(r.truth == "new" for r in review)
    return {"threshold": threshold, "charged": len(charged), "charged_correct": good, "wrongly_charged": wrong,
            "to_staff": len(review), "really_new": really_new,
            "charge_precision": _ratio(good, len(charged)), "new_recall_charged": _ratio(good, really_new),
            "new_recall_with_staff": _ratio(caught, really_new),
            "new_called_old": sum(r.truth == "new" and r.is_new is False for r in rows)}
