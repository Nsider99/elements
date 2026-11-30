"""Cursor movement for the periodic table grid.

Pure Python: nothing here imports GTK, so the movement rules can be unit
tested without a display.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping

#: Row and column delta for each arrow direction.
STEPS: dict[str, tuple[int, int]] = {
    "left": (0, -1),
    "right": (0, 1),
    "up": (-1, 0),
    "down": (1, 0),
}


def next_symbol(
    position: tuple[int, int],
    direction: str,
    positions: Mapping[tuple[int, int], str],
    bounds: tuple[int, int],
    selectable: Callable[[str], bool],
) -> str | None:
    """Returns the symbol one cell in ``direction``, or None at the edge.

    Empty cells (gaps in the table, the space above the f-block) and elements
    hidden by a filter are skipped, so the cursor jumps to the next visible
    cell instead of stopping on something that is not there.

    ``bounds`` is the inclusive ``(max_row, max_column)`` of the grid; moving
    past it returns None rather than wrapping around.
    """
    step = STEPS.get(direction)
    if step is None:
        return None

    row_step, column_step = step
    max_row, max_column = bounds
    row = position[0] + row_step
    column = position[1] + column_step

    while 0 <= row <= max_row and 0 <= column <= max_column:
        symbol = positions.get((row, column))
        if symbol is not None and selectable(symbol):
            return symbol
        row += row_step
        column += column_step
    return None
