"""Zoom levels for the periodic table.

The table is always drawn at its base size, which is also the smallest one:
zooming only ever enlarges the tiles and their text, a step at a time.
"""

from __future__ import annotations

BASE_PERCENT = 100
STEP_PERCENT = 25
MAX_PERCENT = 200

#: Highest zoom level; level 0 is the base size.
MAX_LEVEL = (MAX_PERCENT - BASE_PERCENT) // STEP_PERCENT


def clamp_level(level: int) -> int:
    """``level`` limited to the zoom range, 0 being the base size."""
    return max(0, min(int(level), MAX_LEVEL))


def percent(level: int) -> int:
    """Size of the table at ``level``, as a percentage of the base size."""
    return BASE_PERCENT + STEP_PERCENT * clamp_level(level)


def factor(level: int) -> float:
    """Multiplier for the table's metrics at ``level``."""
    return percent(level) / BASE_PERCENT
