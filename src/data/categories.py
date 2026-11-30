from __future__ import annotations

from dataclasses import dataclass
from gettext import gettext as _

_NOT_AVAILABLE = _("Not available")


@dataclass(frozen=True, slots=True)
class Category:
    """A classification, used for labels, colours and filter menus."""

    key: str
    label: str
    filter_key: str
    is_metal: bool

    @property
    def css_class(self) -> str:
        return "category-" + self.key.lower().replace(" ", "-")


#: Every classification, in the order used by the legend and filter menus.
CATEGORIES: tuple[Category, ...] = (
    Category("Nonmetal", _("Nonmetals"), "classification-nonmetals", False),
    Category("Alkali metal", _("Alkali metals"), "classification-alkali-metals", True),
    Category(
        "Alkaline earth metal",
        _("Alkaline-earth metals"),
        "classification-alkaline-earth-metals",
        True,
    ),
    Category(
        "Transition metal",
        _("Transition metals"),
        "classification-transition-metals",
        True,
    ),
    Category("Metalloid", _("Metalloids"), "classification-metalloids", False),
    Category(
        "Post-transition metal",
        _("Other metals"),
        "classification-other-metals",
        True,
    ),
    Category("Halogen", _("Halogens"), "classification-halogens", False),
    Category("Noble gas", _("Noble gases"), "classification-noble-gases", False),
    Category("Lanthanide", _("Lanthanides"), "classification-lanthanides", True),
    Category("Actinide", _("Actinides"), "classification-actinides", True),
)

_CATEGORIES_BY_KEY: dict[str, Category] = {category.key: category for category in CATEGORIES}


def get_categories() -> tuple[Category, ...]:
    return CATEGORIES


def get_category(key: str) -> Category | None:
    return _CATEGORIES_BY_KEY.get(key)


def get_category_display_name(category: str) -> str:
    entry = _CATEGORIES_BY_KEY.get(category)
    return entry.label if entry is not None else category


def get_category_css_class(category: str) -> str:
    entry = _CATEGORIES_BY_KEY.get(category)
    if entry is not None:
        return entry.css_class
    return "category-" + category.lower().replace(" ", "-")


def is_metal_category(category: str) -> bool:
    entry = _CATEGORIES_BY_KEY.get(category)
    return entry.is_metal if entry is not None else False



@dataclass(frozen=True, slots=True)
class CategoryInfo:
    description: str
    table_region: str
    typical_oxidation_states: str
    valence_pattern: str
    typical_state: str
    electrical_behavior: str
    reactivity: str
    occurrence: str
    common_examples: str
    common_uses: str
    note: str


_CATEGORY_INFO: dict[str, CategoryInfo] = {
    "Alkali metal": CategoryInfo(
        description="Soft metallic elements with one valence electron.",
        table_region="Group 1 (left-most column), excluding hydrogen behavior",
        typical_oxidation_states="+1",
        valence_pattern="Outer shell pattern ns1",
        typical_state="Solid at 20 °C",
        electrical_behavior="Good electrical and thermal conductors",
        reactivity="Extremely reactive; rapid oxidation and vigorous water reactions",
        occurrence="Not found free in nature; present in ionic minerals/salts",
        common_examples="Lithium, Sodium, Potassium",
        common_uses="Batteries, heat-transfer salts, and synthetic reagents",
        note="Handled under oil or inert atmosphere in laboratory settings",
    ),
    "Alkaline earth metal": CategoryInfo(
        description="Group-2 metals with two valence electrons.",
        table_region="Group 2 (second column)",
        typical_oxidation_states="+2",
        valence_pattern="Outer shell pattern ns2",
        typical_state="Solid at 20 °C",
        electrical_behavior="Good conductors in metallic form",
        reactivity="Reactive, but generally less than alkali metals",
        occurrence="Abundant in crust as oxides, sulfates, and carbonates",
        common_examples="Magnesium, Calcium, Barium",
        common_uses="Lightweight alloys, mineral binders, and pyrotechnics",
        note="Calcium and magnesium are major biologically relevant metal ions",
    ),
    "Transition metal": CategoryInfo(
        description="d-block metals with partially filled d subshells.",
        table_region="Groups 3-12 (center block)",
        typical_oxidation_states="Variable (commonly +2 and +3)",
        valence_pattern="Progressive filling of (n-1)d orbitals",
        typical_state="Mostly solids at 20 °C",
        electrical_behavior="Generally high electrical and thermal conductivity",
        reactivity="Wide range; from reactive to relatively noble",
        occurrence="Common in sulfide and oxide ores plus native deposits",
        common_examples="Iron, Copper, Nickel",
        common_uses="Structural alloys, wiring, catalysis, and electrochemistry",
        note="Often form colored ions and catalytically active complexes",
    ),
    "Post-transition metal": CategoryInfo(
        description="Relatively soft p-block metals beyond the d-block.",
        table_region="Metallic region of groups 13-16 in the p-block",
        typical_oxidation_states="Often +1, +2, or +3 (element-dependent)",
        valence_pattern="Valence electrons in ns and np orbitals",
        typical_state="Mostly solids at 20 °C",
        electrical_behavior="Metallic conductors, usually weaker than d-block metals",
        reactivity="Generally lower than alkali and alkaline-earth metals",
        occurrence="Found in common ores with large industrial extraction streams",
        common_examples="Aluminium, Tin, Lead",
        common_uses="Packaging, solder, shielding, and construction materials",
        note="Often lower melting points and greater malleability than d-block metals",
    ),
    "Metalloid": CategoryInfo(
        description="Elements with mixed metallic and nonmetallic behavior.",
        table_region="Along the staircase boundary in the p-block",
        typical_oxidation_states="Variable; both positive and negative states occur",
        valence_pattern="Intermediate valence behavior between metals and nonmetals",
        typical_state="Solid at 20 °C",
        electrical_behavior="Semiconducting or semimetallic behavior",
        reactivity="Intermediate; often forms covalent networks",
        occurrence="Typically present in oxides, sulfides, and silicate minerals",
        common_examples="Boron, Silicon, Germanium",
        common_uses="Semiconductors, photovoltaics, specialty glass, and dopants",
        note="Classification boundaries vary in different chemistry references",
    ),
    "Nonmetal": CategoryInfo(
        description="Elements without typical metallic conductivity and luster.",
        table_region="Upper-right region plus hydrogen",
        typical_oxidation_states="Variable; often negative in simple ionic compounds",
        valence_pattern="Higher valence p-electron fractions than neighboring metals",
        typical_state="Gas or solid at 20 °C",
        electrical_behavior="Generally poor conductors (except graphite allotropes)",
        reactivity="Highly variable; spans reactive and relatively inert chemistry",
        occurrence="Atmosphere, biosphere, hydrosphere, and mineral compounds",
        common_examples="Hydrogen, Carbon, Nitrogen, Sulfur",
        common_uses="Fuels, fertilizers, polymers, and biomolecular chemistry",
        note="Central to organic chemistry and biological structure/function",
    ),
    "Halogen": CategoryInfo(
        description="Group-17 nonmetals with seven valence electrons.",
        table_region="Group 17 on the right side of the table",
        typical_oxidation_states="-1 (positive states for heavier halogens)",
        valence_pattern="Outer shell pattern ns2np5",
        typical_state="Gas, liquid, or solid depending on atomic number",
        electrical_behavior="Poor conductors in elemental form",
        reactivity="Very high; strong oxidizing behavior in elemental forms",
        occurrence="Mainly as halide salts; rare as free elemental species",
        common_examples="Fluorine, Chlorine, Bromine, Iodine",
        common_uses="Disinfection, polymers, pharmaceuticals, and lighting",
        note="Readily form ionic and covalent halides across the periodic table",
    ),
    "Noble gas": CategoryInfo(
        description="Group-18 gases with filled outer electron shells.",
        table_region="Far-right column (group 18)",
        typical_oxidation_states="0 (limited compounds for heavier members)",
        valence_pattern="Closed shells (He 1s2; others ns2np6)",
        typical_state="Gas at 20 °C",
        electrical_behavior="Insulators at ambient conditions; ionize in discharges",
        reactivity="Very low under standard ambient conditions",
        occurrence="Atmosphere (Ar), natural gas fields (He), and trace sources",
        common_examples="Helium, Neon, Argon",
        common_uses="Cryogenics, lighting, shielding atmospheres, and lasers",
        note="Heavier members can form compounds in specialized conditions",
    ),
    "Lanthanide": CategoryInfo(
        description="Period-6 f-block metals commonly called rare earths.",
        table_region="Detached upper f-block row",
        typical_oxidation_states="+3 (with some +2 and +4 cases)",
        valence_pattern="Progressive filling of 4f orbitals",
        typical_state="Solid at 20 °C",
        electrical_behavior="Metallic conductors with similar chemistry across series",
        reactivity="Moderate to high; many oxidize or tarnish in air",
        occurrence="Typically co-located in rare-earth mineral deposits",
        common_examples="Cerium, Neodymium, Europium",
        common_uses="Permanent magnets, phosphors, optics, and catalysts",
        note="Separation is difficult due close similarity in ionic chemistry",
    ),
    "Actinide": CategoryInfo(
        description="Period-7 f-block metals; all members are radioactive.",
        table_region="Detached lower f-block row",
        typical_oxidation_states="Commonly +3, with +4 to +6 for several members",
        valence_pattern="Progressive filling of 5f orbitals",
        typical_state="Solid at 20 °C",
        electrical_behavior="Metallic conductors (limited data for heaviest members)",
        reactivity="Reactive metals with multiple oxidation states",
        occurrence="Some natural (Th/U traces), many synthetic in reactors/labs",
        common_examples="Thorium, Uranium, Plutonium",
        common_uses="Nuclear fuel cycles, isotope production, and radiochemistry",
        note="Radiological controls and long-term waste management are essential",
    ),
}


def get_category_info(category: str) -> CategoryInfo:
    return _CATEGORY_INFO.get(
        category,
        CategoryInfo(
            description="No local category description available.",
            table_region=_NOT_AVAILABLE,
            typical_oxidation_states=_NOT_AVAILABLE,
            valence_pattern=_NOT_AVAILABLE,
            typical_state=_NOT_AVAILABLE,
            electrical_behavior=_NOT_AVAILABLE,
            reactivity=_NOT_AVAILABLE,
            occurrence=_NOT_AVAILABLE,
            common_examples=_NOT_AVAILABLE,
            common_uses=_NOT_AVAILABLE,
            note=_NOT_AVAILABLE,
        ),
    )

