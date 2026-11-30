"""Typed element facts, loaded from the bundled ``chemistry.json``.

The JSON data file is the single source of truth. Every physical quantity is
stored in a machine-readable form (kelvin, g/cm³, seconds, electron counts)
and the human-readable strings the UI shows are derived here, so a value is
never written down twice.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from gettext import gettext as _
from typing import Any, Mapping

from elements.data.dataset import get_records
from elements.models import Element

_NOT_AVAILABLE = _("Not available locally")
_NOT_ESTABLISHED = _("Not established")

# One-line explanations for values the data set leaves empty. They are phrased
# as the answer to "why is this blank?", so a bare "Unknown" never stands alone.
_NEVER_MEASURED = _(
    "Never measured: it has only ever existed as a few atoms at a time."
)
_NO_CPK = _(
    "Never assigned: it forms no stable molecules, so it was never given a colour."
)
_NO_STABLE_COMPOUNDS = _("Not established: no stable compound of it exists.")
_NO_BULK = _("Not established: only single atoms have ever been studied.")
_TOO_SCARCE = _("Not established: too little of it has ever been isolated.")
_NEVER_OBSERVED = _(
    "Never observed in bulk: it has only ever existed as a few atoms."
)

#: Fields that :meth:`ElementFacts.missing_reason` can explain.
MISSING_REASON_FIELDS: tuple[str, ...] = (
    "melting",
    "boiling",
    "cpk_color",
    "electronegativity",
    "oxidation_states",
    "state_at_20c",
)


def _format_number(value: float, decimals: int = 6) -> str:
    """Formats a float without trailing zeros or exponent notation."""
    text = f"{value:.{decimals}f}".rstrip("0").rstrip(".")
    if text in {"", "-"}:
        return "0"
    return text


def _format_celsius(kelvin: float) -> str:
    return _format_number(kelvin - 273.15)


#: Julian year; keeps half-life conversions consistent across the table.
_SECONDS_PER_YEAR = 31_557_600.0

#: Half-life units, largest first, paired with their length in seconds.
_DURATION_UNITS: tuple[tuple[float, str], ...] = (
    (_SECONDS_PER_YEAR, "y"),
    (86_400.0, "d"),
    (3_600.0, "h"),
    (60.0, "min"),
    (1.0, "s"),
    (1e-3, "ms"),
    (1e-6, "µs"),
)

_SUPERSCRIPT_DIGITS = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def _scientific(value: float) -> str:
    exponent = int(math.floor(math.log10(value)))
    mantissa = value / 10**exponent
    return f"{mantissa:.2f}×10{str(exponent).translate(_SUPERSCRIPT_DIGITS)}"


def format_duration(seconds: float) -> str:
    """Formats a number of seconds using the largest unit that fits."""
    for factor, unit in _DURATION_UNITS:
        if seconds >= factor:
            value = seconds / factor
            if value >= 1000:
                return f"{_scientific(value)} {unit}"
            return f"{value:.3g} {unit}"
    return f"{_scientific(seconds)} s"


@dataclass(frozen=True, slots=True)
class PhaseTransition:
    """A melting or boiling point, always stored in kelvin."""

    kelvin: float | None
    estimated: bool = False
    note: str | None = None
    pressure_atm: float | None = None
    sublimation: bool = False

    @property
    def celsius(self) -> float | None:
        return None if self.kelvin is None else self.kelvin - 273.15

    @property
    def display(self) -> str:
        if self.kelvin is None:
            return _("Unknown")
        text = _format_celsius(self.kelvin)
        if self.estimated:
            text = f"~{text}"
        qualifier = self.note
        if qualifier is None and self.pressure_atm is not None:
            qualifier = _("at {pressure} atm").format(
                pressure=_format_number(self.pressure_atm, 2)
            )
        if qualifier is not None:
            text = f"{text} ({qualifier})"
        return text


@dataclass(frozen=True, slots=True)
class Density:
    """A density at 20 °C, always stored in g/cm³."""

    grams_per_cm3: float | None
    estimated: bool = False
    form: str | None = None

    @property
    def display(self) -> str:
        if self.grams_per_cm3 is None:
            return _NOT_AVAILABLE
        text = f"{_format_number(self.grams_per_cm3, 8)} g/cm³"
        if self.estimated:
            text = f"~{text}"
        if self.form:
            text = f"{text} ({self.form})"
        return text


@dataclass(frozen=True, slots=True)
class ElementContext:
    block: str
    occurrence: str
    stability: str
    discovery_context: str


@dataclass(frozen=True, slots=True)
class ElementFacts:
    """Machine-readable facts for one element plus derived display strings."""

    symbol: str
    category: str
    mass: float | None
    mass_number: int | None
    discovery: str
    discovery_year: int | None
    discoverer: str
    melting: PhaseTransition
    boiling: PhaseTransition
    state_at_stp: str
    density: Density
    half_life_seconds: float | None
    half_life_isotope: str | None
    electron_configuration: str
    oxidation_states: tuple[int, ...]
    electronegativity: float | None
    stable: bool
    occurrence: str
    ancient: bool
    monoisotopic: bool
    cpk_color: str | None

    @property
    def atomic_mass(self) -> str:
        if self.mass_number is not None:
            return f"[{self.mass_number}]"
        if self.mass is None:
            return _NOT_AVAILABLE
        return _format_number(self.mass)

    @property
    def melting_point_c(self) -> str:
        return self.melting.display

    @property
    def boiling_point_c(self) -> str:
        return self.boiling.display

    @property
    def density_20c(self) -> str:
        return self.density.display

    @property
    def melting_kelvin(self) -> float | None:
        return self.melting.kelvin

    @property
    def boiling_kelvin(self) -> float | None:
        return self.boiling.kelvin

    @property
    def sublimation_kelvin(self) -> float | None:
        """Temperature of the solid/gas transition at 1 atm, if there is one."""
        candidates = [
            transition.kelvin
            for transition in (self.melting, self.boiling)
            if transition.sublimation and transition.kelvin is not None
        ]
        return min(candidates) if candidates else None

    @property
    def has_half_life(self) -> bool:
        return self.half_life_seconds is not None

    @property
    def half_life_display(self) -> str:
        if self.half_life_seconds is None:
            return _("Stable")
        text = format_duration(self.half_life_seconds)
        if self.half_life_isotope:
            return f"{text} ({self.half_life_isotope})"
        return text

    @property
    def occurrence_label(self) -> str:
        return {
            "primordial": _("Natural (primordial)"),
            "radioactive": _("Natural (radioactive)"),
            "synthetic": _("Synthetic"),
        }.get(self.occurrence, _NOT_AVAILABLE)

    @property
    def stability_label(self) -> str:
        if self.stable:
            return _("Has stable isotopes")
        if self.occurrence == "synthetic":
            return _("No stable isotopes")
        return _("Radioactive isotopes only")

    @property
    def stability_sort_key(self) -> float:
        """Sorts stable elements last, then by decreasing half-life."""
        if self.stable:
            return float("inf")
        return self.half_life_seconds or 0.0

    @property
    def oxidation_states_display(self) -> str:
        if not self.oxidation_states:
            return _NOT_ESTABLISHED
        return ", ".join(
            f"{state:+d}" if state else "0" for state in self.oxidation_states
        )

    @property
    def electronegativity_display(self) -> str:
        if self.electronegativity is None:
            return _NOT_ESTABLISHED
        return f"{self.electronegativity:.2f} ({_('Pauling')})"

    @property
    def cpk_color_display(self) -> str:
        if self.cpk_color is None:
            return _("Not defined")
        return self.cpk_color

    def missing_reason(self, field: str) -> str | None:
        """Explains why ``field`` is empty, or ``None`` when it has a value.

        ``field`` names one of :data:`MISSING_REASON_FIELDS`. The reason is a
        single sentence so the UI can pair an "Unknown" with the reason behind
        it instead of leaving the reader guessing.
        """
        if field == "melting":
            return None if self.melting.kelvin is not None else _NEVER_MEASURED
        if field == "boiling":
            return None if self.boiling.kelvin is not None else _NEVER_MEASURED
        if field == "cpk_color":
            return None if self.cpk_color is not None else _NO_CPK
        if field == "electronegativity":
            if self.electronegativity is not None:
                return None
            return self._no_compound_reason()
        if field == "oxidation_states":
            return self._no_compound_reason() if not self.oxidation_states else None
        if field == "state_at_20c":
            unobserved = self.state_at_stp.lower().startswith("unknown")
            return _NEVER_OBSERVED if unobserved else None
        return None

    def _no_compound_reason(self) -> str:
        """Why compound-derived properties (electronegativity, states) are absent.

        Noble gases have no chemistry at all; short-lived synthetic elements
        have only ever been handled one atom at a time; the rest exist in
        quantities too small to measure against.
        """
        if self.category == "Noble gas":
            return _NO_STABLE_COMPOUNDS
        seconds = self.half_life_seconds
        if seconds is not None and seconds < _SECONDS_PER_YEAR:
            return _NO_BULK
        return _TOO_SCARCE


def _transition(raw: Mapping[str, Any] | None) -> PhaseTransition:
    if not raw:
        return PhaseTransition(kelvin=None)
    return PhaseTransition(
        kelvin=raw.get("kelvin"),
        estimated=bool(raw.get("estimated", False)),
        note=raw.get("note"),
        pressure_atm=raw.get("pressure_atm"),
        sublimation=bool(raw.get("sublimation", False)),
    )


def _density(raw: Mapping[str, Any] | None) -> Density:
    if not raw:
        return Density(grams_per_cm3=None)
    return Density(
        grams_per_cm3=raw.get("g_cm3"),
        estimated=bool(raw.get("estimated", False)),
        form=raw.get("form"),
    )


def _build_facts(symbol: str, record: Mapping[str, Any]) -> ElementFacts:
    return ElementFacts(
        symbol=symbol,
        category=record.get("category", ""),
        mass=record.get("mass"),
        mass_number=record.get("mass_number"),
        discovery=record.get("discovery", _NOT_AVAILABLE),
        discovery_year=record.get("discovery_year"),
        discoverer=record.get("discoverer", _NOT_AVAILABLE),
        melting=_transition(record.get("melting")),
        boiling=_transition(record.get("boiling")),
        state_at_stp=record.get("state_at_20c", _NOT_AVAILABLE),
        density=_density(record.get("density")),
        half_life_seconds=record.get("half_life_seconds"),
        half_life_isotope=record.get("half_life_isotope"),
        electron_configuration=record.get("electron_configuration", _NOT_AVAILABLE),
        oxidation_states=tuple(record.get("oxidation_states") or ()),
        electronegativity=record.get("electronegativity"),
        stable=bool(record.get("stable", False)),
        occurrence=record.get("occurrence", "primordial"),
        ancient=bool(record.get("ancient", False)),
        monoisotopic=bool(record.get("monoisotopic", False)),
        cpk_color=record.get("cpk_color"),
    )


@lru_cache(maxsize=1)
def _facts_by_symbol() -> dict[str, ElementFacts]:
    return {
        symbol: _build_facts(symbol, record)
        for symbol, record in get_records().items()
    }


def _fallback_facts(element: Element) -> ElementFacts:
    return ElementFacts(
        symbol=element.symbol,
        category=element.category,
        mass=None,
        mass_number=None,
        discovery=_NOT_AVAILABLE,
        discovery_year=None,
        discoverer=_NOT_AVAILABLE,
        melting=PhaseTransition(kelvin=None),
        boiling=PhaseTransition(kelvin=None),
        state_at_stp=_NOT_AVAILABLE,
        density=Density(grams_per_cm3=None),
        half_life_seconds=None,
        half_life_isotope=None,
        electron_configuration=_NOT_AVAILABLE,
        oxidation_states=(),
        electronegativity=None,
        stable=False,
        occurrence="primordial",
        ancient=False,
        monoisotopic=False,
        cpk_color=None,
    )


def get_element_facts(element: Element) -> ElementFacts:
    facts = _facts_by_symbol().get(element.symbol)
    return facts if facts is not None else _fallback_facts(element)


def get_facts_for_symbol(symbol: str) -> ElementFacts | None:
    return _facts_by_symbol().get(symbol)


def get_atomic_mass(symbol: str) -> str:
    facts = get_facts_for_symbol(symbol)
    return facts.atomic_mass if facts is not None else _NOT_AVAILABLE


def get_discovery_year(symbol: str) -> int:
    """Returns the discovery year, 0 for antiquity and 2026 when unknown."""
    facts = get_facts_for_symbol(symbol)
    if facts is None:
        return 2026
    if facts.discovery_year is not None:
        return facts.discovery_year
    return 0 if facts.ancient else 2026


def get_melting_point_kelvin(symbol: str) -> float | None:
    facts = get_facts_for_symbol(symbol)
    return None if facts is None else facts.melting_kelvin


def get_boiling_point_kelvin(symbol: str) -> float | None:
    facts = get_facts_for_symbol(symbol)
    return None if facts is None else facts.boiling_kelvin


def get_state_at_temperature(symbol: str, kelvin: float) -> str:
    """Returns the physical state of an element at the given temperature.

    Melting and boiling points are 1 atm values. Elements that sublime at
    atmospheric pressure (carbon, arsenic) have no liquid phase at 1 atm, so
    they are solid below and gaseous above the sublimation temperature.
    """
    facts = get_facts_for_symbol(symbol)
    if facts is None:
        return "Unknown"

    sublimation_k = facts.sublimation_kelvin
    if sublimation_k is not None:
        return "Gas" if kelvin >= sublimation_k else "Solid"

    melting_k = facts.melting_kelvin
    boiling_k = facts.boiling_kelvin
    if melting_k is None or boiling_k is None:
        return "Unknown"
    if kelvin < melting_k:
        return "Solid"
    if kelvin < boiling_k:
        return "Liquid"
    return "Gas"


def get_element_context(element: Element) -> ElementContext:
    facts = get_element_facts(element)
    return ElementContext(
        block=_block_for(element),
        occurrence=facts.occurrence_label,
        stability=facts.stability_label,
        discovery_context=_discovery_context(facts),
    )


def _discovery_context(facts: ElementFacts) -> str:
    if facts.ancient:
        return _("Known since antiquity")
    if facts.occurrence == "synthetic":
        return _("Laboratory synthesis")
    return _("Classical/modern chemical isolation")


def _block_for(element: Element) -> str:
    if element.category in {"Lanthanide", "Actinide"} or element.group is None:
        return "f-block"
    if element.group <= 2:
        return "s-block"
    if element.group <= 12:
        return "d-block"
    return "p-block"



