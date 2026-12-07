"""Shared bits for the vision scripts. Run scripts from backend/vision: python scripts/<name>.py ..."""

import sys
from pathlib import Path

VISION_DIR = Path(__file__).resolve().parents[1]
if str(VISION_DIR) not in sys.path:
    sys.path.insert(0, str(VISION_DIR))

from ajeer_contracts.common import DamageType  # noqa: E402

# Training class order = DamageType order. The service maps names, so order only matters here.
CLASSES = [t.value for t in DamageType]
