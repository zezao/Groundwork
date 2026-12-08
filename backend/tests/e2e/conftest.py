"""Make the sibling test-support modules importable for the E2E test.

The existing suites keep their fakes next to them (``deep_dive_support`` etc.).
This conftest puts those directories on ``sys.path`` so one integration test can
reuse the same canned transport and payload builders without copying them.
"""

from __future__ import annotations

import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
for _sibling in ("deep_dives", "interview", "evaluation"):
    _path = str((_HERE.parent / _sibling).resolve())
    if _path not in sys.path:
        sys.path.insert(0, _path)
