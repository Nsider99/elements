"""The filter snapshot shared by the toolbar, the table and the sidebar."""

from __future__ import annotations

import unittest

import support

support.install()

from elements.filtering import FILTER_GROUPS, FilterSelection  # noqa: E402


class FilterSelectionTest(unittest.TestCase):
    def test_default_selection_has_nothing_active(self) -> None:
        selection = FilterSelection()
        self.assertIsNone(selection.symbols())
        self.assertIsNone(selection.focus_category())
        self.assertTrue(selection.is_empty())

    def test_key_for_round_trips_every_group(self) -> None:
        for group in FILTER_GROUPS:
            selection = FilterSelection().with_key(group, "any-key")
            self.assertEqual(selection.key_for(group), "any-key")
            self.assertFalse(selection.is_empty())

    def test_clearing_a_group_leaves_it_empty(self) -> None:
        for group in FILTER_GROUPS:
            selection = FilterSelection().with_key(group, "any-key").with_key(group, None)
            self.assertIsNone(selection.key_for(group))
            self.assertTrue(selection.is_empty())

    def test_changes_replace_the_snapshot(self) -> None:
        selection = FilterSelection()
        other = selection.with_timeline(1900)
        self.assertIsNone(selection.timeline_year)
        self.assertEqual(other.timeline_year, 1900)
        self.assertIsNot(selection, other)

    def test_sliders_do_not_touch_menu_filters(self) -> None:
        selection = FilterSelection().with_timeline(1900).with_temperature(300.0)
        self.assertIsNone(selection.symbols())
        self.assertEqual(selection.temperature_kelvin, 300.0)


if __name__ == "__main__":
    unittest.main()
