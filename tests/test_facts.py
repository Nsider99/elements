"""Reasons for values the data set does not have (no CPK colour, no melting point)."""

from __future__ import annotations

import unittest

import support

support.install()

from elements.data import (  # noqa: E402
    MISSING_REASON_FIELDS,
    get_elements,
    get_facts_for_symbol,
)


class MissingReasonTest(unittest.TestCase):
    def test_fields_cover_the_blank_properties(self) -> None:
        self.assertEqual(
            set(MISSING_REASON_FIELDS),
            {
                "melting",
                "boiling",
                "cpk_color",
                "electronegativity",
                "oxidation_states",
                "state_at_20c",
            },
        )

    def test_known_values_have_no_reason(self) -> None:
        hydrogen = get_facts_for_symbol("H")
        assert hydrogen is not None
        for field in MISSING_REASON_FIELDS:
            self.assertIsNone(hydrogen.missing_reason(field), field)

    def test_superheavy_element_explains_every_gap(self) -> None:
        darmstadtium = get_facts_for_symbol("Ds")
        assert darmstadtium is not None
        for field in MISSING_REASON_FIELDS:
            reason = darmstadtium.missing_reason(field)
            self.assertIsNotNone(reason, field)
            self.assertTrue(reason.endswith("."), field)

    def test_cpk_reason_is_about_molecules(self) -> None:
        nihonium = get_facts_for_symbol("Nh")
        assert nihonium is not None
        self.assertIn("stable molecules", nihonium.missing_reason("cpk_color"))

    def test_melting_reason_is_about_atom_by_atom_samples(self) -> None:
        meitnerium = get_facts_for_symbol("Mt")
        assert meitnerium is not None
        self.assertIn("few atoms", meitnerium.missing_reason("melting"))

    def test_noble_gases_blame_missing_compounds(self) -> None:
        argon = get_facts_for_symbol("Ar")
        assert argon is not None
        self.assertIn("no stable compound", argon.missing_reason("electronegativity"))

    def test_single_atom_elements_blame_single_atom_studies(self) -> None:
        copernicium = get_facts_for_symbol("Cn")
        assert copernicium is not None
        reason = copernicium.missing_reason("oxidation_states")
        self.assertIn("single atoms", reason)

    def test_scarce_natural_element_gets_its_own_wording(self) -> None:
        promethium = get_facts_for_symbol("Pm")
        assert promethium is not None
        self.assertIn("isolated", promethium.missing_reason("electronegativity"))

    def test_predicted_state_is_flagged_as_unobserved(self) -> None:
        nihonium = get_facts_for_symbol("Nh")
        assert nihonium is not None
        self.assertIn("few atoms", nihonium.missing_reason("state_at_20c"))

    def test_every_blank_value_in_the_data_has_a_reason(self) -> None:
        """No element may show "Unknown"/"Not defined" without an explanation."""
        for element in get_elements():
            facts = get_facts_for_symbol(element.symbol)
            assert facts is not None
            expected = [
                field
                for field in MISSING_REASON_FIELDS
                if field == "melting" and facts.melting.kelvin is None
                or field == "boiling" and facts.boiling.kelvin is None
                or field == "cpk_color" and facts.cpk_color is None
                or field == "electronegativity" and facts.electronegativity is None
                or field == "oxidation_states" and not facts.oxidation_states
                or field == "state_at_20c"
                and facts.state_at_stp.lower().startswith("unknown")
            ]
            for field in expected:
                self.assertIsNotNone(
                    facts.missing_reason(field), f"{element.symbol}/{field}"
                )


if __name__ == "__main__":
    unittest.main()
