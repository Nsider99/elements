"""Which property colours the table, and how values map onto the colour ramp.

The default colouring is the classification (one colour per category). The
alternatives bucket a numeric property of every element into six steps, so the
table can show a trend at a glance. Everything here is data plus arithmetic —
no GTK — so the bucketing and its legend labels can be tested directly.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from gettext import gettext as _

from elements.data import ElementFacts, get_elements, get_facts_for_symbol

DEFAULT_MODE = "category"
BUCKET_COUNT = 6
NO_DATA_CSS_CLASS = "color-none"
COLOR_CSS_CLASSES: tuple[str, ...] = tuple(
    f"color-{index}" for index in range(1, BUCKET_COUNT + 1)
)

_SCALE_TITLES: dict[str, str] = {
    "electronegativity": _("Electronegativity (Pauling)"),
    "melting": _("Melting point (K)"),
    "boiling": _("Boiling point (K)"),
    "atomic-mass": _("Atomic mass (u)"),
}

COLOR_MODES: tuple[str, ...] = (DEFAULT_MODE, *_SCALE_TITLES)


@dataclass(frozen=True, slots=True)
class ColorScale:
    """A numeric property and its division into the table's colour steps."""

    mode: str
    title: str
    buckets: Mapping[str, int]
    steps: tuple[str, ...]

    def css_class(self, symbol: str) -> str:
        """Colour class for ``symbol``, greyed out when it has no value."""
        bucket = self.buckets.get(symbol)
        return NO_DATA_CSS_CLASS if bucket is None else f"color-{bucket}"


def mode_title(mode: str) -> str:
    """Menu label for a colouring mode."""
    if mode == DEFAULT_MODE:
        return _("Classification")
    return _SCALE_TITLES.get(mode, mode)


def bucket_values(
    values: Mapping[str, float], buckets: int = BUCKET_COUNT
) -> tuple[dict[str, int], tuple[tuple[float, float], ...]]:
    """Splits ``values`` into equally wide buckets, low values first.

    Returns the bucket (1-based) of every symbol and the value range each
    bucket covers, so the legend can be labelled from the same numbers.
    """
    if not values:
        return {}, ()

    low = min(values.values())
    high = max(values.values())
    if high <= low:
        return {symbol: buckets for symbol in values}, ((low, high),)

    width = (high - low) / buckets
    assignments = {
        symbol: min(buckets, max(1, int((value - low) / width) + 1))
        for symbol, value in values.items()
    }
    ranges = tuple(
        (low + width * index, low + width * (index + 1)) for index in range(buckets)
    )
    return assignments, ranges


def format_number(value: float) -> str:
    """Short, human-scale rendering of a property value."""
    if value >= 1000:
        return f"{value:,.0f}"
    if value >= 10:
        return f"{value:.0f}"
    return f"{value:.2f}".rstrip("0").rstrip(".")


def format_range(low: float, high: float) -> str:
    """Legend label for one bucket."""
    return f"{format_number(low)} – {format_number(high)}"


def property_values(mode: str) -> dict[str, float]:
    """Every element that has a value for ``mode``, keyed by symbol."""
    values: dict[str, float] = {}
    for element in get_elements():
        facts = get_facts_for_symbol(element.symbol)
        if facts is None:
            continue
        value = _property_value(facts, mode)
        if value is not None:
            values[element.symbol] = value
    return values


_SCALE_CACHE: dict[str, ColorScale] = {}


def build_scale(mode: str) -> ColorScale | None:
    """Builds the scale for ``mode``; None means classification colouring."""
    if mode == DEFAULT_MODE:
        return None
    cached = _SCALE_CACHE.get(mode)
    if cached is not None:
        return cached

    buckets, ranges = bucket_values(property_values(mode))
    scale = ColorScale(
        mode=mode,
        title=mode_title(mode),
        buckets=buckets,
        steps=tuple(format_range(low, high) for low, high in ranges),
    )
    _SCALE_CACHE[mode] = scale
    return scale


def _property_value(facts: ElementFacts, mode: str) -> float | None:
    if mode == "electronegativity":
        return facts.electronegativity
    if mode == "melting":
        return facts.melting_kelvin
    if mode == "boiling":
        return facts.boiling_kelvin
    if mode == "atomic-mass":
        # Synthetic elements only have a mass number for their longest-lived isotope.
        mass = facts.mass if facts.mass is not None else facts.mass_number
        return None if mass is None else float(mass)
    return None
