from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Element:
    atomic_number: int
    symbol: str
    name: str
    period: int
    group: int | None
    category: str
    display_row: int
    display_column: int
