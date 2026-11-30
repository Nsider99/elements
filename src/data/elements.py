"""Table entries, loaded from the bundled ``chemistry.json``.

The JSON file is the single source of truth for element identity (name,
atomic number, classification) as well as for physical facts. This module only
maps period/group onto the grid positions used by the table widget.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any, Mapping

from elements.data.dataset import get_records
from elements.models import Element

#: The f-block sits in its own rows below the main table.
_LANTHANIDE_ROW = 8
_ACTINIDE_ROW = 9
_FIRST_LANTHANIDE = 57
_FIRST_ACTINIDE = 89
_F_BLOCK_COLUMN_OFFSET = 2


def _display_position(record: Mapping[str, Any]) -> tuple[int, int]:
    """Maps a record onto the grid, detaching the lanthanides and actinides."""
    number = record["atomic_number"]
    category = record["category"]
    if category == "Lanthanide":
        return _LANTHANIDE_ROW, number - _FIRST_LANTHANIDE + _F_BLOCK_COLUMN_OFFSET
    if category == "Actinide":
        return _ACTINIDE_ROW, number - _FIRST_ACTINIDE + _F_BLOCK_COLUMN_OFFSET
    return record["period"] - 1, record["group"] - 1


@lru_cache(maxsize=1)
def get_elements() -> tuple[Element, ...]:
    """Returns every element, ordered by atomic number."""
    elements: list[Element] = []
    for symbol, record in get_records().items():
        display_row, display_column = _display_position(record)
        elements.append(
            Element(
                atomic_number=record["atomic_number"],
                symbol=symbol,
                name=record["name"],
                period=record["period"],
                group=record["group"],
                category=record["category"],
                display_row=display_row,
                display_column=display_column,
            )
        )
    return tuple(sorted(elements, key=lambda element: element.atomic_number))


@lru_cache(maxsize=1)
def get_element_index() -> dict[str, Element]:
    return {element.symbol: element for element in get_elements()}
