"""Movement rules for the table cursor: pure, so no display is needed."""

from __future__ import annotations

import unittest

import support

support.install()

from elements.navigation import STEPS, next_symbol  # noqa: E402  (after install())

# A three by two table with a gap at (0, 1) and one hidden element.
POSITIONS: dict[tuple[int, int], str] = {
    (0, 0): "H",
    (0, 2): "He",
    (1, 0): "Li",
    (1, 1): "Be",
    (1, 2): "B",
}
BOUNDS = (1, 2)
HIDDEN = "Be"


def selectable(symbol: str) -> bool:
    return symbol != HIDDEN


def move(position: tuple[int, int], direction: str) -> str | None:
    return next_symbol(position, direction, POSITIONS, BOUNDS, selectable)


class NextSymbolTest(unittest.TestCase):
    def test_every_arrow_direction_has_a_step(self) -> None:
        self.assertEqual(set(STEPS), {"left", "right", "up", "down"})

    def test_unknown_direction_moves_nothing(self) -> None:
        self.assertIsNone(move((0, 0), "escape"))

    def test_moves_one_cell(self) -> None:
        self.assertEqual(move((0, 2), "left"), "H")
        self.assertEqual(move((0, 2), "down"), "B")

    def test_skips_empty_cells(self) -> None:
        self.assertEqual(move((0, 0), "right"), "He")
        self.assertEqual(move((1, 2), "up"), "He")

    def test_skips_elements_hidden_by_a_filter(self) -> None:
        self.assertEqual(move((1, 0), "right"), "B")

    def test_stops_at_the_edges_without_wrapping(self) -> None:
        self.assertIsNone(move((0, 2), "right"))
        self.assertIsNone(move((0, 0), "left"))
        self.assertIsNone(move((0, 0), "up"))
        self.assertIsNone(move((1, 2), "down"))
        self.assertIsNone(move((0, 1), "down"))


if __name__ == "__main__":
    unittest.main()
