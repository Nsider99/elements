"""Zoom geometry: pure arithmetic, so no display is needed."""

from __future__ import annotations

import unittest

import support

support.install()

from elements.zoom import (  # noqa: E402  (after install())
    BASE_PERCENT,
    MAX_LEVEL,
    clamp_level,
    factor,
    percent,
)


class ZoomLevelTest(unittest.TestCase):
    def test_base_level_is_the_table_size(self) -> None:
        self.assertEqual(percent(0), BASE_PERCENT)
        self.assertEqual(factor(0), 1.0)

    def test_every_level_is_larger_than_the_one_below(self) -> None:
        factors = [factor(level) for level in range(MAX_LEVEL + 1)]
        self.assertEqual(factors, sorted(factors))
        self.assertEqual(len(set(factors)), len(factors))

    def test_maximum_level_doubles_the_table(self) -> None:
        self.assertEqual(percent(MAX_LEVEL), 200)
        self.assertEqual(factor(MAX_LEVEL), 2.0)

    def test_zooming_out_stops_at_the_base_size(self) -> None:
        self.assertEqual(clamp_level(-1), 0)
        self.assertEqual(clamp_level(-6), 0)

    def test_zooming_in_stops_at_the_highest_level(self) -> None:
        self.assertEqual(clamp_level(MAX_LEVEL + 1), MAX_LEVEL)
        self.assertEqual(clamp_level(99), MAX_LEVEL)

    def test_percent_and_factor_agree(self) -> None:
        for level in range(MAX_LEVEL + 1):
            self.assertAlmostEqual(factor(level), percent(level) / 100)

    def test_css_classes_match_the_levels(self) -> None:
        # styles.css scales the fonts for exactly these classes.
        classes = [f"zoom-{percent(level)}" for level in range(1, MAX_LEVEL + 1)]
        self.assertEqual(classes, ["zoom-125", "zoom-150", "zoom-175", "zoom-200"])


if __name__ == "__main__":
    unittest.main()
