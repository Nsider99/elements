"""Electron shell counts derived from the configuration strings."""

from __future__ import annotations

import unittest

import support

support.install()

from elements.data import get_elements, get_facts_for_symbol  # noqa: E402
from elements.electrons import electron_count, shell_label, shells  # noqa: E402


class ShellParsingTest(unittest.TestCase):
    def test_single_subshell(self) -> None:
        self.assertEqual(shells("1s¹"), (1,))
        self.assertEqual(shells("1s2 2s2 2p6"), (2, 8))

    def test_noble_gas_core_is_added_to_the_shorthand(self) -> None:
        self.assertEqual(shells("[Ar] 3d⁶ 4s²"), (2, 8, 14, 2))
        # Palladium really has an empty fifth shell.
        self.assertEqual(shells("[Kr] 4d¹⁰"), (2, 8, 18, 18))

    def test_plain_digits_parse_like_superscripts(self) -> None:
        self.assertEqual(shells("[Ar] 3d6 4s2"), (2, 8, 14, 2))

    def test_heaviest_element_fills_seven_shells(self) -> None:
        configuration = "[Rn] 5f¹⁴ 6d¹⁰ 7s² 7p⁶"
        self.assertEqual(shells(configuration), (2, 8, 18, 32, 32, 18, 8))

    def test_unparseable_input_yields_no_shells(self) -> None:
        self.assertEqual(shells(""), ())
        self.assertEqual(shells("predicted"), ())

    def test_electron_count_sums_the_shells(self) -> None:
        self.assertEqual(electron_count((2, 8, 14, 2)), 26)

    def test_shell_labels_match_the_spectroscopic_letters(self) -> None:
        self.assertEqual(shell_label(1), "K")
        self.assertEqual(shell_label(7), "Q")
        self.assertEqual(shell_label(8), "8")


class DatasetShellsTest(unittest.TestCase):
    def test_every_element_matches_its_atomic_number(self) -> None:
        for element in get_elements():
            facts = get_facts_for_symbol(element.symbol)
            self.assertIsNotNone(facts, element.symbol)
            assert facts is not None
            with self.subTest(symbol=element.symbol):
                occupancy = shells(facts.electron_configuration)
                self.assertEqual(electron_count(occupancy), element.atomic_number)
                self.assertLessEqual(len(occupancy), 7)


if __name__ == "__main__":
    unittest.main()
