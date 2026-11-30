"""Bucketing of numeric properties onto the table's colour ramp."""

from __future__ import annotations

import unittest

import support

support.install()

from elements.coloring import (  # noqa: E402
    BUCKET_COUNT,
    COLOR_CSS_CLASSES,
    COLOR_MODES,
    DEFAULT_MODE,
    NO_DATA_CSS_CLASS,
    bucket_values,
    build_scale,
    format_range,
    mode_title,
    property_values,
)
from elements.data import get_elements  # noqa: E402


class BucketValuesTest(unittest.TestCase):
    def test_lowest_and_highest_values_hit_the_outer_buckets(self) -> None:
        buckets, _ranges = bucket_values({"low": 0.0, "high": 6.0})
        self.assertEqual(buckets["low"], 1)
        self.assertEqual(buckets["high"], BUCKET_COUNT)

    def test_bucket_ranges_cover_the_whole_span(self) -> None:
        _buckets, ranges = bucket_values({str(value): float(value) for value in range(7)})
        self.assertEqual(len(ranges), BUCKET_COUNT)
        self.assertEqual(ranges[0][0], 0.0)
        self.assertEqual(ranges[-1][1], 6.0)
        for lower, upper in zip(ranges, ranges[1:]):
            self.assertEqual(lower[1], upper[0])

    def test_identical_values_share_the_top_bucket(self) -> None:
        buckets, ranges = bucket_values({"a": 2.0, "b": 2.0})
        self.assertEqual(buckets, {"a": BUCKET_COUNT, "b": BUCKET_COUNT})
        self.assertEqual(len(ranges), 1)

    def test_no_values_means_no_buckets(self) -> None:
        self.assertEqual(bucket_values({}), ({}, ()))

    def test_there_is_one_css_class_per_bucket(self) -> None:
        self.assertEqual(len(COLOR_CSS_CLASSES), BUCKET_COUNT)


class ScaleTest(unittest.TestCase):
    def test_classification_has_no_numeric_scale(self) -> None:
        self.assertIsNone(build_scale(DEFAULT_MODE))

    def test_every_mode_has_a_title(self) -> None:
        for mode in COLOR_MODES:
            with self.subTest(mode=mode):
                self.assertTrue(mode_title(mode))

    def test_scale_has_one_legend_step_per_colour(self) -> None:
        for mode in COLOR_MODES:
            scale = build_scale(mode)
            if scale is None:
                continue
            with self.subTest(mode=mode):
                self.assertEqual(len(scale.steps), BUCKET_COUNT)
                self.assertTrue(scale.buckets)

    def test_fluorine_is_the_most_electronegative_element(self) -> None:
        scale = build_scale("electronegativity")
        assert scale is not None
        top_bucket = max(scale.buckets.values())
        self.assertEqual(scale.buckets["F"], top_bucket)
        self.assertEqual(scale.css_class("F"), f"color-{top_bucket}")

    def test_elements_without_a_value_get_the_grey_class(self) -> None:
        scale = build_scale("electronegativity")
        assert scale is not None
        self.assertNotIn("Og", scale.buckets)
        self.assertEqual(scale.css_class("Og"), NO_DATA_CSS_CLASS)

    def test_melting_point_covers_the_whole_table(self) -> None:
        self.assertGreater(len(property_values("melting")), 100)

    def test_atomic_mass_falls_back_to_the_mass_number(self) -> None:
        values = property_values("atomic-mass")
        self.assertEqual(len(values), len(get_elements()))
        self.assertEqual(values["Og"], 294.0)

    def test_format_range_keeps_values_short(self) -> None:
        self.assertEqual(format_range(0.7, 1.24), "0.7 – 1.24")
        self.assertEqual(format_range(1000.0, 3695.0), "1,000 – 3,695")


if __name__ == "__main__":
    unittest.main()
