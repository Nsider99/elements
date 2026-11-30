"""Filter selection, filter catalog and element search.

Pure Python: nothing here imports GTK, so the filtering and search rules can
be unit tested without a display and reused by any front end.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from gettext import gettext as _
from typing import Callable, Iterable, Sequence

from elements.data import (
    ClassificationFilter,
    CoreMassFilter,
    ElementFilter,
    get_classification_filters,
    get_classification_for_filter,
    get_category_display_name,
    get_core_mass_filters,
    get_filter_symbols,
    get_property_filters,
)
from elements.models import Element

PROPERTY = "property"
CLASSIFICATION = "classification"
CORE_MASS = "core-mass"

#: The three filter menus, in toolbar order.
FILTER_GROUPS: tuple[str, ...] = (CLASSIFICATION, PROPERTY, CORE_MASS)

#: Slider bounds; values at or below the minimum mean "antiquity".
TIMELINE_MIN_YEAR = 1650
TIMELINE_MAX_YEAR = 2026

_FIELD_BY_GROUP: dict[str, str] = {
    PROPERTY: "property_key",
    CLASSIFICATION: "classification_key",
    CORE_MASS: "core_mass_key",
}


@dataclass(frozen=True, slots=True)
class FilterSelection:
    """An immutable snapshot of the active filters.

    One instance per state; every change replaces it, so the toolbar, the
    table and the sidebar cannot disagree about what is active.
    """

    property_key: str | None = None
    classification_key: str | None = None
    core_mass_key: str | None = None
    timeline_year: int | None = None
    temperature_kelvin: float | None = None

    def key_for(self, group: str) -> str | None:
        return getattr(self, _FIELD_BY_GROUP[group])

    def with_key(self, group: str, key: str | None) -> "FilterSelection":
        """Returns a copy with one menu filter set (or cleared with None)."""
        return replace(self, **{_FIELD_BY_GROUP[group]: key})

    def with_timeline(self, year: int | None) -> "FilterSelection":
        return replace(self, timeline_year=year)

    def with_temperature(self, kelvin: float | None) -> "FilterSelection":
        return replace(self, temperature_kelvin=kelvin)

    def symbols(self) -> frozenset[str] | None:
        """Elements passing every active menu filter, or None if none is set."""
        selected = [
            get_filter_symbols(key)
            for key in (self.property_key, self.classification_key, self.core_mass_key)
            if key is not None
        ]
        if not selected:
            return None
        return frozenset.intersection(*selected)

    def focus_category(self) -> str | None:
        if self.classification_key is None:
            return None
        return get_classification_for_filter(self.classification_key)

    def is_empty(self) -> bool:
        return (
            self.symbols() is None
            and self.timeline_year is None
            and self.temperature_kelvin is None
        )

    def describe(self, catalog: "FilterCatalog") -> str | None:
        """Human readable summary for the sidebar, or None when inactive."""
        parts: list[str] = []
        for group in FILTER_GROUPS:
            label = catalog.label_for(group, self.key_for(group))
            if label is not None:
                parts.append(label)

        if self.timeline_year is not None:
            if self.timeline_year <= TIMELINE_MIN_YEAR:
                parts.append(_("Discovery: Antiquity"))
            else:
                parts.append(
                    _("Discovery \u2264 {year}").format(year=self.timeline_year)
                )

        if self.temperature_kelvin is not None:
            parts.append(
                _("State at {celsius} \u00b0C").format(
                    celsius=int(self.temperature_kelvin - 273.15)
                )
            )

        if not parts:
            return None
        return _("Filters applied: {filters}").format(filters=", ".join(parts))


@dataclass(frozen=True, slots=True)
class FilterCatalog:
    """The filter menus and their labels, loaded from the data layer once."""

    property_filters: tuple[ElementFilter, ...]
    classification_filters: tuple[ClassificationFilter, ...]
    core_mass_filters: tuple[CoreMassFilter, ...]

    @classmethod
    def load(cls) -> "FilterCatalog":
        return cls(
            property_filters=get_property_filters(),
            classification_filters=get_classification_filters(),
            core_mass_filters=get_core_mass_filters(),
        )

    def filters_for(self, group: str) -> tuple[ElementFilter, ...]:
        return {
            PROPERTY: self.property_filters,
            CLASSIFICATION: self.classification_filters,
            CORE_MASS: self.core_mass_filters,
        }[group]

    def label_for(self, group: str, key: str | None) -> str | None:
        if key is None:
            return None
        for item in self.filters_for(group):
            if item.key == key:
                return item.label
        return key

    @staticmethod
    def menu_title(group: str) -> str:
        return {
            PROPERTY: _("Properties"),
            CLASSIFICATION: _("Classifications"),
            CORE_MASS: _("Share of Earth's core"),
        }[group]

    @staticmethod
    def clear_label(group: str) -> str:
        return {
            PROPERTY: _("Show all elements"),
            CLASSIFICATION: _("Show all classifications"),
            CORE_MASS: _("Show all elements"),
        }[group]

    @staticmethod
    def idle_tooltip(group: str) -> str:
        return {
            PROPERTY: _("No active property filter. Use the menu to apply one."),
            CLASSIFICATION: _(
                "No active classification filter. Use the menu to apply one."
            ),
            CORE_MASS: _("No active core-abundance filter. Use the menu to apply one."),
        }[group]

    @staticmethod
    def active_tooltip(group: str, label: str) -> str:
        return _("Active {group}: {label}. Click the main button to clear.").format(
            group={
                PROPERTY: _("property filter"),
                CLASSIFICATION: _("classification"),
                CORE_MASS: _("core-abundance filter"),
            }[group],
            label=label,
        )


@dataclass(frozen=True, slots=True)
class SearchResult:
    """One search hit: either an element or a classification."""

    rank: int
    element: Element | None = None
    category: str | None = None

    @property
    def is_element(self) -> bool:
        return self.element is not None


def normalize_query(query: str) -> str:
    return query.strip().casefold()


def search(
    query: str,
    elements: Sequence[Element],
    categories: Iterable[str],
    *,
    is_selectable: Callable[[str], bool] | None = None,
    limit: int = 24,
) -> list[SearchResult]:
    """Ranks elements and classifications against ``query``.

    Results are ordered by match quality (exact symbol or name first) and then
    by atomic number, so repeated activation cycles through the best matches.
    """
    normalized = normalize_query(query)
    if not normalized:
        return []

    ranked: list[tuple[int, int, SearchResult]] = []
    for element in elements:
        if is_selectable is not None and not is_selectable(element.symbol):
            continue
        rank = _rank_element(element, normalized)
        if rank is not None:
            ranked.append((rank, element.atomic_number, SearchResult(rank, element)))

    for index, category in enumerate(categories):
        rank = _rank_category(category, normalized)
        if rank is not None:
            ranked.append((rank, 1000 + index, SearchResult(rank, category=category)))

    ranked.sort(key=lambda item: (item[0], item[1]))
    return [result for _, _, result in ranked[:limit]]


def _rank_element(element: Element, query: str) -> int | None:
    symbol = element.symbol.casefold()
    name = element.name.casefold()
    number = str(element.atomic_number)

    if query == symbol:
        return 0
    if query == name:
        return 1
    if query == number:
        return 2
    if symbol.startswith(query):
        return 3
    if name.startswith(query):
        return 4
    if number.startswith(query):
        return 5
    if query in name:
        return 6
    if query in symbol:
        return 7
    return None


def _rank_category(category: str, query: str) -> int | None:
    key = category.casefold()
    display_name = get_category_display_name(category).casefold()

    if query == key or query == display_name:
        return 2
    if key.startswith(query) or display_name.startswith(query):
        return 5
    if query in key or query in display_name:
        return 8
    return None

