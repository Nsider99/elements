"""Electron shells of an element, derived from its configuration string.

The dataset stores ground-state configurations in noble-gas shorthand with
Unicode superscripts (``"[Ar] 3d⁶ 4s²"``). Turning one of those into "how many
electrons sit in each shell" is plain arithmetic, so it lives here, away from
GTK, and is covered by tests.
"""

from __future__ import annotations

import re

_SUPERSCRIPT_DIGITS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")

# Shell occupancy of the noble gases, used to expand the shorthand prefix.
NOBLE_GAS_SHELLS: dict[str, tuple[int, ...]] = {
    "He": (2,),
    "Ne": (2, 8),
    "Ar": (2, 8, 8),
    "Kr": (2, 8, 18, 8),
    "Xe": (2, 8, 18, 18, 8),
    "Rn": (2, 8, 18, 32, 18, 8),
}

_SHELL_LABELS = ("K", "L", "M", "N", "O", "P", "Q")
_SUBSHELL = re.compile(r"([1-9])\s*[spdf]\s*([0-9]+)")


def shell_label(index: int) -> str:
    """Name of the 1-based shell: K, L, M, ... with a numeric fallback."""
    if 0 < index <= len(_SHELL_LABELS):
        return _SHELL_LABELS[index - 1]
    return str(index)


def shells(configuration: str) -> tuple[int, ...]:
    """Electrons per shell (K, L, M, ...) for a configuration string.

    Understands the noble-gas prefix and both superscript and plain digit
    counts. Returns an empty tuple when nothing can be parsed, so callers can
    fall back to showing the configuration on its own.
    """
    text = (configuration or "").translate(_SUPERSCRIPT_DIGITS)
    core: tuple[int, ...] = ()

    if text.startswith("["):
        end = text.find("]")
        if end != -1:
            core = NOBLE_GAS_SHELLS.get(text[1:end].strip(), ())
            text = text[end + 1 :]

    counts: dict[int, int] = {}
    for principal, count in _SUBSHELL.findall(text):
        number = int(principal)
        counts[number] = counts.get(number, 0) + int(count)

    if not core and not counts:
        return ()

    outermost = max([len(core), *counts])
    return tuple(
        (core[index - 1] if index <= len(core) else 0) + counts.get(index, 0)
        for index in range(1, outermost + 1)
    )


def electron_count(shell_occupancy: tuple[int, ...]) -> int:
    """Total number of electrons described by a shell occupancy."""
    return sum(shell_occupancy)
