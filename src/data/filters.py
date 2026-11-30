"""Filter definitions and the element sets they select.

The menus (keys and labels) are defined here; which element belongs to which
filter is chemistry data, so it comes from ``chemistry.json``: the
classification from ``category``, the physical state from ``state_at_20c``,
and the curated memberships from ``tags`` and ``core_share``.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from gettext import gettext as _
from typing import Any, Mapping

from elements.data.categories import CATEGORIES, is_metal_category
from elements.data.dataset import get_records


@dataclass(frozen=True, slots=True)
class ElementFilter:
    key: str
    label: str


@dataclass(frozen=True, slots=True)
class ClassificationFilter(ElementFilter):
    category: str


@dataclass(frozen=True, slots=True)
class CoreMassFilter(ElementFilter):
    pass


_PROPERTY_FILTERS: tuple[ElementFilter, ...] = (
    ElementFilter("solid-elements", _("Solid elements")),
    ElementFilter("liquid-elements", _("Liquid elements")),
    ElementFilter("gaseous-elements", _("Gaseous elements")),
    ElementFilter("natural-elements", _("Natural elements")),
    ElementFilter("artificial-elements", _("Artificial elements")),
    ElementFilter("radioactive-elements", _("Radioactive elements")),
    ElementFilter("monoisotopic-elements", _("Monoisotopic elements")),
    ElementFilter("isotopic-elements", _("Isotopic elements")),
    ElementFilter("life-process-elements", _("Elements in life processes")),
    ElementFilter("native-elements", _("Native elements")),
    ElementFilter("ferromagnetic-elements", _("Ferromagnetic elements")),
    ElementFilter("metals", _("Metals")),
    ElementFilter("light-metals", _("Light metals")),
    ElementFilter("heavy-metals", _("Heavy metals")),
    ElementFilter("noble-metals", _("Noble metals")),
)

#: Classification filters follow the same order and labels as the legend.
_CLASSIFICATION_FILTERS: tuple[ClassificationFilter, ...] = tuple(
    ClassificationFilter(category.filter_key, category.label, category.key)
    for category in CATEGORIES
)

_CORE_MASS_FILTERS: tuple[CoreMassFilter, ...] = (
    CoreMassFilter("core-mass-gt-1", "> 1 %"),
    CoreMassFilter("core-mass-1e-2-to-1", "0.01 - 1 %"),
    CoreMassFilter("core-mass-1e-3-to-1e-2", "0.001 - 0.01 %"),
    CoreMassFilter("core-mass-1e-4-to-1e-3", "0.0001 - 0.001 %"),
    CoreMassFilter("core-mass-1e-6-to-1e-4", "1e-6 - 1e-4 %"),
    CoreMassFilter("core-mass-1e-10-to-1e-6", "1e-10 - 1e-6 %"),
    CoreMassFilter("core-mass-1e-25-to-1e-10", "1e-25 - 1e-10 %"),
)

#: Property filters backed by a curated ``tags`` entry in the data file.
_TAG_FILTERS: dict[str, str] = {
    "life-process-elements": "life-process",
    "native-elements": "native",
    "ferromagnetic-elements": "ferromagnetic",
    "light-metals": "light-metal",
    "noble-metals": "noble-metal",
}


def get_property_filters() -> tuple[ElementFilter, ...]:
    return _PROPERTY_FILTERS


def get_classification_filters() -> tuple[ClassificationFilter, ...]:
    return _CLASSIFICATION_FILTERS


def get_core_mass_filters() -> tuple[CoreMassFilter, ...]:
    return _CORE_MASS_FILTERS


def get_filter_symbols(filter_key: str) -> frozenset[str]:
    return _build_filter_symbols().get(filter_key, frozenset())


def get_classification_for_filter(filter_key: str) -> str | None:
    for classification in _CLASSIFICATION_FILTERS:
        if classification.key == filter_key:
            return classification.category
    return None


def _state(record: Mapping[str, Any]) -> str:
    return str(record.get("state_at_20c") or "").casefold()


def _tagged(records: Mapping[str, Mapping[str, Any]], tag: str) -> frozenset[str]:
    return frozenset(
        symbol for symbol, record in records.items() if tag in (record.get("tags") or ())
    )


@lru_cache(maxsize=1)
def _build_filter_symbols() -> dict[str, frozenset[str]]:
    records = get_records()
    symbols = frozenset(records)

    metals = frozenset(
        symbol
        for symbol, record in records.items()
        if is_metal_category(record.get("category", ""))
    )
    natural = frozenset(
        symbol
        for symbol, record in records.items()
        if record.get("occurrence") != "synthetic"
    )

    filter_symbols: dict[str, frozenset[str]] = {
        "solid-elements": frozenset(s for s, r in records.items() if "solid" in _state(r)),
        "liquid-elements": frozenset(s for s, r in records.items() if "liquid" in _state(r)),
        "gaseous-elements": frozenset(s for s, r in records.items() if "gas" in _state(r)),
        "natural-elements": natural,
        "artificial-elements": symbols - natural,
        "radioactive-elements": frozenset(
            s for s, r in records.items() if not r.get("stable", False)
        ),
        "monoisotopic-elements": frozenset(
            s for s, r in records.items() if r.get("monoisotopic", False)
        ),
        "isotopic-elements": frozenset(
            s
            for s, r in records.items()
            if r.get("stable", False) and not r.get("monoisotopic", False)
        ),
        "metals": metals,
    }

    for filter_key, tag in _TAG_FILTERS.items():
        filter_symbols[filter_key] = _tagged(records, tag)

    filter_symbols["heavy-metals"] = metals - filter_symbols["light-metals"]

    for classification in _CLASSIFICATION_FILTERS:
        filter_symbols[classification.key] = frozenset(
            symbol
            for symbol, record in records.items()
            if record.get("category") == classification.category
        )

    for core_mass in _CORE_MASS_FILTERS:
        filter_symbols[core_mass.key] = frozenset(
            symbol
            for symbol, record in records.items()
            if record.get("core_share") == core_mass.key
        )

    return filter_symbols
