from enum import Enum

from pydantic import BaseModel


class View(str, Enum):
    front = "front"
    rear = "rear"
    right = "right"
    left = "left"
    front_right = "front_right"
    front_left = "front_left"
    rear_right = "rear_right"
    rear_left = "rear_left"


class DamageType(str, Enum):
    scratch = "scratch"
    dent = "dent"
    crack = "crack"
    broken_glass = "broken_glass"
    broken_lamp = "broken_lamp"
    paint_damage = "paint_damage"


class Severity(str, Enum):
    minor = "minor"
    medium = "medium"
    severe = "severe"


class InsuranceType(str, Enum):
    comprehensive = "comprehensive"
    third_party = "third_party"


class Clause(BaseModel):
    """A policy clause used as evidence for an answer or decision."""

    ref: str  # e.g. "Policy §4.2"
    text: str
