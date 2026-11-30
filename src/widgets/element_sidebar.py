from __future__ import annotations

from gettext import gettext as _
from urllib.parse import quote

from gi.repository import Adw, Gdk, Gio, GLib, GObject, Gtk

from elements.data import (
    get_atomic_mass,
    get_category_display_name,
    get_category_info,
    get_element_context,
    get_element_facts,
)
from elements.models import Element
from elements.widgets.electron_shells import present_electron_shells
from elements.widgets.fitting_label import FittingLabel

_ELEMENT_ROW_TITLES: tuple[str, ...] = (
    "Date discovered",
    "Discoverer",
    "Atomic mass (u)",
    "Chemical block",
    "Natural occurrence",
    "Isotopic stability",
    "Half-life",
    "Electron configuration",
    "Oxidation states",
    "Electronegativity",
    "Melting point (°C)",
    "Boiling point (°C)",
    "State at 20 °C (1013.25 hPa)",
    "Density (20 °C)",
    "CPK Color",
)

_CATEGORY_ROW_TITLES: tuple[str, ...] = (
    "Description",
    "Typical oxidation states",
    "Typical state at 20 °C",
    "Electrical behavior",
    "Reactivity profile",
    "Occurrence",
    "Common examples",
    "Common uses",
    "Notes",
)

_ELEMENT_NON_DIALOG_ROWS = {0, 1}

#: Row title -> the ``ElementFacts`` field it shows, so a blank value can say
#: why it is blank (see :meth:`ElementFacts.missing_reason`).
_MISSING_REASON_FIELDS: dict[str, str] = {
    "Oxidation states": "oxidation_states",
    "Electronegativity": "electronegativity",
    "Melting point (°C)": "melting",
    "Boiling point (°C)": "boiling",
    "State at 20 °C (1013.25 hPa)": "state_at_20c",
    "CPK Color": "cpk_color",
}

_ELEMENT_DETAIL_EXPLANATIONS: dict[str, str] = {
    "Atomic mass (u)": (
        "Atomic mass is the weighted average mass of an element's naturally occurring isotopes, "
        "expressed in unified atomic mass units (u)."
    ),
    "Chemical block": (
        "The block (s, p, d, f) tells you which electron orbital family is being filled "
        "by the differentiating electron in the ground-state configuration."
    ),
    "Natural occurrence": (
        "This indicates whether the element exists naturally in primordial abundance, occurs "
        "naturally mostly as radioactive material, or is synthetic."
    ),
    "Isotopic stability": (
        "This field summarizes whether at least one stable isotope is known. If not, all isotopes "
        "decay and the element is radioactive."
    ),
    "Electron configuration": (
        "Ground-state arrangement of the electrons, written in noble-gas shorthand: the bracket "
        "stands for the closed shells of the preceding noble gas."
    ),
    "Oxidation states": (
        "Common oxidation numbers observed for this element in compounds. Positive values mean "
        "electrons are given up, negative values mean they are gained."
    ),
    "Electronegativity": (
        "Pauling electronegativity: how strongly an atom attracts the electrons of a chemical "
        "bond. Fluorine is the most electronegative element."
    ),
    "Melting point (°C)": (
        "Melting point is the temperature where solid and liquid phases are in equilibrium "
        "at approximately 1 atmosphere pressure."
    ),
    "Boiling point (°C)": (
        "Boiling point is the temperature where vapor pressure equals external pressure "
        "at approximately 1 atmosphere."
    ),
    "State at 20 °C (1013.25 hPa)": (
        "Physical state (solid, liquid, gas) at near-room conditions: 20 °C and standard pressure."
    ),
    "Density (20 °C)": (
        "Mass per unit volume at 20 °C. Gases are shown with very low density relative to solids/liquids."
    ),
    "CPK Color": (
        "CPK colours are the standard atom colours used in molecular models: each element keeps "
        "the same colour, so an atom stays recognisable in any molecule."
    ),
    "Half-life": (
        "Half-life is the time required for half of a radioactive isotope sample to decay."
    ),
}

_CATEGORY_DETAIL_EXPLANATIONS: dict[str, str] = {
    "Description": "Short chemistry-focused summary of the category.",
    "Region in table": "Where the category generally appears in the periodic table layout.",
    "Typical oxidation states": "Most common ionic/oxidation states observed in compounds.",
    "Valence electron trend": "How outer-shell electrons are arranged across that category.",
    "Typical state at 20 °C": "Most common physical state under near-room conditions.",
    "Electrical behavior": "Typical conduction behavior (metallic, semiconducting, insulating).",
    "Reactivity profile": "General chemical reactivity tendency for the category.",
    "Occurrence": "How these elements are found in nature or produced synthetically.",
    "Common examples": "Representative elements belonging to the category.",
    "Common uses": "Typical practical/industrial uses for category members.",
    "Notes": "Extra context that does not fit the other detail fields.",
}

_DETAIL_WIKI_ARTICLES: dict[str, str] = {
    "Atomic mass (u)": "Atomic_weight",
    "Chemical block": "Block_(periodic_table)",
    "Natural occurrence": "Abundance_of_the_chemical_elements",
    "Isotopic stability": "Stable_nuclide",
    "Electron configuration": "Electron_configuration",
    "Oxidation states": "Oxidation_state",
    "Electronegativity": "Electronegativity",
    "Melting point (°C)": "Melting_point",
    "Boiling point (°C)": "Boiling_point",
    "State at 20 °C (1013.25 hPa)": "State_of_matter",
    "Density (20 °C)": "Density",
    "CPK Color": "CPK_coloring",
    "Half-life": "Half-life",
    "Region in table": "Group_(periodic_table)",
    "Typical oxidation states": "Oxidation_state",
    "Valence electron trend": "Valence_electron",
    "Typical state at 20 °C": "State_of_matter",
    "Electrical behavior": "Electrical_resistivity_and_conductivity",
    "Reactivity profile": "Chemical_reactivity",
    "Occurrence": "Abundance_of_the_chemical_elements",
}


class ElementSidebar(Gtk.Box):
    __gsignals__ = {
        "element-previous": (GObject.SignalFlags.RUN_LAST, None, ()),
        "element-next": (GObject.SignalFlags.RUN_LAST, None, ()),
    }

    _DIALOG_WIDTH = 440
    _DIALOG_TEXT_WIDTH = 360
    _SWATCH_SIZE = 16
    _SWATCH_BORDER_RGBA = (0.5, 0.5, 0.5, 0.4)

    def __init__(self) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL)

        self._wikipedia_url = "https://en.wikipedia.org/wiki/Periodic_table"
        self._current_mode = "element"
        self._current_context_name = "Element"
        self._active_titles: tuple[str, ...] = _ELEMENT_ROW_TITLES
        self._active_values: tuple[str, ...] = tuple("" for _ in _ELEMENT_ROW_TITLES)
        self._missing_reasons: dict[str, str] = {}
        self._active_detail_dialog: Adw.Dialog | None = None
        self._active_shells_dialog: Adw.Dialog | None = None
        self._current_element: Element | None = None
        self._header_end_widget: Gtk.Widget | None = None
        self._row_swatches: list[Gtk.DrawingArea] = []
        self._row_swatch_colors: dict[int, Gdk.RGBA] = {}

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        content.set_margin_top(8)
        content.set_margin_bottom(20)
        content.set_margin_start(16)
        content.set_margin_end(16)

        # The header stays pinned; only the details below it scroll.
        sidebar_header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        sidebar_header.add_css_class("toolbar")
        sidebar_header.add_css_class("sidebar-header")
        sidebar_header.set_margin_start(12)
        sidebar_header.set_margin_end(12)
        sidebar_header.set_margin_top(6)
        sidebar_header.set_size_request(-1, 40)
        self._sidebar_header = sidebar_header
        self._sidebar_title = Gtk.Label(label="Element Details")
        self._sidebar_title.add_css_class("heading")
        self._sidebar_title.set_halign(Gtk.Align.START)
        self._sidebar_title.set_valign(Gtk.Align.CENTER)
        self._sidebar_title.set_hexpand(True)
        sidebar_header.append(self._sidebar_title)
        self.append(sidebar_header)

        # Header group for title and subtitles to keep them close
        header_group = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        content.append(header_group)

        self._name_container = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._name_container.set_halign(Gtk.Align.FILL)
        self._name_container.set_hexpand(True)

        self._prev_button = Gtk.Button()
        self._prev_button.set_icon_name("go-previous-symbolic")
        self._prev_button.add_css_class("flat")
        self._prev_button.add_css_class("circular")
        self._prev_button.set_tooltip_text("Previous element")
        self._prev_button.connect("clicked", lambda *_: self.emit("element-previous"))
        self._name_container.append(self._prev_button)

        # Only the name is coloured by category; the arrows stay neutral.
        self._title_pill = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._title_pill.add_css_class("sidebar-title-pill")
        self._title_pill.set_halign(Gtk.Align.FILL)
        self._title_pill.set_hexpand(True)

        self._name_label = FittingLabel()
        self._name_label.add_css_class("title-3")
        # Filling the pill, instead of centring the widget, gives the label the
        # full pill width as its allocation. A centred label would only get its
        # own (already scaled down) natural width, so the fit would measure a
        # width that shrinks with the text and shrink it a little more on every
        # allocation. The text is centred inside the label instead.
        self._name_label.set_halign(Gtk.Align.FILL)
        self._name_label.set_xalign(0.5)
        self._name_label.set_hexpand(True)
        self._name_label.set_max_width_chars(22)
        self._name_label.set_justify(Gtk.Justification.CENTER)
        self._title_pill.append(self._name_label)
        self._name_container.append(self._title_pill)

        self._next_button = Gtk.Button()
        self._next_button.set_icon_name("go-next-symbolic")
        self._next_button.add_css_class("flat")
        self._next_button.add_css_class("circular")
        self._next_button.set_tooltip_text("Next element")
        self._next_button.connect("clicked", lambda *_: self.emit("element-next"))
        self._name_container.append(self._next_button)

        header_group.append(self._name_container)

        subtitle_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        subtitle_box.set_halign(Gtk.Align.START)
        header_group.append(subtitle_box)

        # Group and period, as a plain caption above the atomic number.
        self._group_period_label = Gtk.Label()
        self._group_period_label.add_css_class("dim-label")
        self._group_period_label.set_halign(Gtk.Align.START)
        self._group_period_label.set_visible(False)
        subtitle_box.append(self._group_period_label)

        self._atomic_label = Gtk.Label()
        self._atomic_label.add_css_class("caption")
        self._atomic_label.add_css_class("dim-label")
        self._atomic_label.set_halign(Gtk.Align.START)
        subtitle_box.append(self._atomic_label)

        self._filters_label = Gtk.Label()
        self._filters_label.add_css_class("caption")
        self._filters_label.add_css_class("accent")
        self._filters_label.set_halign(Gtk.Align.START)
        self._filters_label.set_visible(False)
        subtitle_box.append(self._filters_label)

        details_group = Adw.PreferencesGroup(title="Details")
        self._detail_rows = tuple(Adw.ActionRow() for _ in _ELEMENT_ROW_TITLES)
        self._row_open_icons: list[Gtk.Image] = []
        for index, row in enumerate(self._detail_rows):
            row.set_activatable(False)
            row.set_title_lines(2)
            row.set_subtitle_lines(3)
            row.connect("activated", self._on_detail_row_activated, index)

            swatch = self._create_color_swatch(index)
            row.add_suffix(swatch)
            self._row_swatches.append(swatch)

            icon = Gtk.Image.new_from_icon_name("go-next-symbolic")
            icon.add_css_class("dim-label")
            row.add_suffix(icon)
            self._row_open_icons.append(icon)

            details_group.add(row)
        content.append(details_group)

        self._shells_button = Gtk.Button(label=_("Show electron shells"))
        self._shells_button.add_css_class("pill")
        self._shells_button.set_hexpand(True)
        self._shells_button.set_visible(False)
        self._shells_button.connect("clicked", self._on_shells_clicked)
        content.append(self._shells_button)

        self._wikipedia_button = Gtk.Button(label="Open on Wikipedia")
        self._wikipedia_button.add_css_class("pill")
        self._wikipedia_button.set_hexpand(True)
        self._wikipedia_button.connect("clicked", self._on_wikipedia_clicked)
        content.append(self._wikipedia_button)

        self._scroll = Gtk.ScrolledWindow()
        self._scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self._scroll.set_vexpand(True)
        self._scroll.set_child(content)
        self.append(self._scroll)

        self._set_row_titles(_ELEMENT_ROW_TITLES)
        self._set_row_interactions()

    def get_vadjustment(self) -> Gtk.Adjustment:
        """Exposes the details' vertical adjustment, as a ScrolledWindow would."""
        return self._scroll.get_vadjustment()

    def set_header_end_widget(self, widget: Gtk.Widget | None) -> None:
        if self._header_end_widget is widget:
            return

        if self._header_end_widget is not None:
            self._sidebar_header.remove(self._header_end_widget)
            self._header_end_widget = None

        if widget is None:
            return

        parent = widget.get_parent()
        if parent is not None and hasattr(parent, "remove"):
            parent.remove(widget)

        widget.set_halign(Gtk.Align.END)
        widget.set_valign(Gtk.Align.CENTER)
        self._sidebar_header.append(widget)
        self._header_end_widget = widget

    def set_active_filters(self, text: str | None) -> None:
        if text:
            self._filters_label.set_label(text)
            self._filters_label.set_visible(True)
        else:
            self._filters_label.set_visible(False)

    def set_element(self, element: Element) -> None:
        facts = get_element_facts(element)
        context = get_element_context(element)
        atomic_mass = get_atomic_mass(element.symbol)
        has_half_life = facts.has_half_life

        self._current_element = element
        self._shells_button.set_visible(True)
        self._shells_button.set_tooltip_text(
            _("Show the electron shells of {}").format(element.name)
        )

        self._current_mode = "element"
        self._current_context_name = element.name
        self._sidebar_title.set_label("Element Details")
        self._name_label.set_label(f"{element.name} ({element.symbol})")
        
        self._atomic_label.set_label(f"Atomic Number: {element.atomic_number}")
        self._atomic_label.set_visible(True)
        
        self._update_group_period(element)

        rows: list[tuple[str, str]] = [
            ("Date discovered", facts.discovery),
            ("Discoverer", facts.discoverer),
            ("Atomic mass (u)", atomic_mass),
            ("Chemical block", context.block),
            ("Natural occurrence", context.occurrence),
            ("Isotopic stability", context.stability),
        ]
        if has_half_life:
            rows.append(("Half-life", facts.half_life_display))
        rows.extend(
            (
                ("Electron configuration", facts.electron_configuration),
                ("Oxidation states", facts.oxidation_states_display),
                ("Electronegativity", facts.electronegativity_display),
                ("Melting point (°C)", facts.melting_point_c),
                ("Boiling point (°C)", facts.boiling_point_c),
                ("State at 20 °C (1013.25 hPa)", facts.state_at_stp),
                ("Density (20 °C)", facts.density_20c),
                ("CPK Color", facts.cpk_color_display),
            )
        )

        self._active_titles = tuple(title for title, _value in rows)
        self._active_values = tuple(value for _title, value in rows)
        self._missing_reasons = {
            title: reason
            for title, field in _MISSING_REASON_FIELDS.items()
            if (reason := facts.missing_reason(field)) is not None
        }
        self._set_row_titles(self._active_titles)
        self._set_row_values(self._active_values)
        self._set_row_interactions()

        page_name = quote(element.name.replace(" ", "_"))
        self._wikipedia_url = f"https://en.wikipedia.org/wiki/{page_name}"
        self._wikipedia_button.set_tooltip_text(f"Open {element.name} on Wikipedia")
        
        self._prev_button.set_visible(True)
        self._next_button.set_visible(True)
        self._update_title_style(element.category)

    def _update_group_period(self, element: Element) -> None:
        """Shows the element's group and period as a caption.

        The f-block elements (lanthanides and actinides) have no group in the
        18-column layout, so only the period is shown for them.
        """
        if element.group is None:
            text = _("Period {period}").format(period=element.period)
        else:
            text = _("Group {group} · Period {period}").format(
                group=element.group, period=element.period
            )
        self._group_period_label.set_label(text)
        self._group_period_label.set_visible(True)

    def set_category(self, category: str) -> None:
        info = get_category_info(category)
        display_name = get_category_display_name(category)

        self._current_mode = "category"
        self._current_context_name = display_name
        self._sidebar_title.set_label("Category Details")
        self._name_label.set_label(display_name)
        self._atomic_label.set_visible(False)
        self._group_period_label.set_visible(False)
        self._shells_button.set_visible(False)
        self._active_titles = _CATEGORY_ROW_TITLES
        self._active_values = (
            info.description,
            info.typical_oxidation_states,
            info.typical_state,
            info.electrical_behavior,
            info.reactivity,
            info.occurrence,
            info.common_examples,
            info.common_uses,
            info.note,
        )
        self._missing_reasons = {}
        self._set_row_titles(self._active_titles)
        self._set_row_values(self._active_values)
        self._set_row_interactions()

        self._wikipedia_url = f"https://en.wikipedia.org/wiki/{quote(category.replace(' ', '_'))}"
        self._wikipedia_button.set_tooltip_text(f"Open {category} on Wikipedia")
        
        self._prev_button.set_visible(False)
        self._next_button.set_visible(False)
        self._update_title_style(category)
        self._reset_scroll_position()

    def _set_row_titles(self, titles: tuple[str, ...]) -> None:
        for index, row in enumerate(self._detail_rows):
            if index < len(titles):
                row.set_visible(True)
                row.set_title(titles[index])
            else:
                row.set_visible(False)

    def _set_row_values(self, values: tuple[str, ...]) -> None:
        for index, row in enumerate(self._detail_rows):
            if index < len(values):
                row.set_subtitle(values[index])
                # Hovering an "Unknown" tells you why nothing is known.
                row.set_tooltip_text(
                    self._missing_reasons.get(self._active_titles[index])
                )
            else:
                row.set_subtitle("")
                row.set_tooltip_text(None)
        self._update_swatches()

    def _create_color_swatch(self, index: int) -> Gtk.DrawingArea:
        """A small colour chip, hidden until its row holds a CPK colour."""
        swatch = Gtk.DrawingArea()
        swatch.set_content_width(self._SWATCH_SIZE)
        swatch.set_content_height(self._SWATCH_SIZE)
        swatch.set_valign(Gtk.Align.CENTER)
        swatch.set_visible(False)
        swatch.set_draw_func(self._draw_swatch, index)
        return swatch

    def _draw_swatch(
        self, _area: Gtk.DrawingArea, cr, width: int, height: int, index: int
    ) -> None:
        """Paints the row's CPK colour (``cr`` is a cairo context)."""
        color = self._row_swatch_colors.get(index)
        if color is None:
            return
        cr.set_source_rgba(color.red, color.green, color.blue, color.alpha)
        cr.rectangle(0.0, 0.0, width, height)
        cr.fill()
        cr.set_source_rgba(*self._SWATCH_BORDER_RGBA)
        cr.set_line_width(1.0)
        cr.rectangle(0.5, 0.5, width - 1.0, height - 1.0)
        cr.stroke()

    def _update_swatches(self) -> None:
        """Shows the colour chip on the CPK Color row only."""
        try:
            cpk_index = self._active_titles.index("CPK Color")
        except ValueError:
            cpk_index = -1

        for index, swatch in enumerate(self._row_swatches):
            shows_color = False
            if index == cpk_index:
                color = Gdk.RGBA()
                if color.parse(self._active_values[index]):
                    self._row_swatch_colors[index] = color
                    shows_color = True
            swatch.set_visible(shows_color)
            if shows_color:
                swatch.queue_draw()

    def _set_row_interactions(self) -> None:
        for index, row in enumerate(self._detail_rows):
            interactive = self._is_row_interactive(index)
            row.set_activatable(interactive)
            self._row_open_icons[index].set_visible(interactive)

    def _is_row_interactive(self, index: int) -> bool:
        if self._current_mode == "category":
            return False
        return index not in _ELEMENT_NON_DIALOG_ROWS

    def _on_detail_row_activated(self, _row: Adw.ActionRow, index: int) -> None:
        if not self._is_row_interactive(index):
            return

        title = self._active_titles[index]
        value = self._active_values[index]
        explanation = self._detail_explanation(title)
        detail_wiki_url = self._detail_wikipedia_url(title)
        self._present_detail_dialog(title, value, explanation, detail_wiki_url)

    def _detail_explanation(self, title: str) -> str:
        if self._current_mode == "category":
            return _CATEGORY_DETAIL_EXPLANATIONS.get(title, "Local details for this field are not available.")
        return _ELEMENT_DETAIL_EXPLANATIONS.get(title, "Local details for this field are not available.")

    def _on_shells_clicked(self, _button: Gtk.Button) -> None:
        element = self._current_element
        if element is None:
            return

        if self._active_shells_dialog is not None:
            self._active_shells_dialog.close()
            self._active_shells_dialog = None

        dialog = present_electron_shells(element, self)
        dialog.connect("closed", self._on_shells_dialog_closed)
        self._active_shells_dialog = dialog

    def _on_shells_dialog_closed(self, _dialog: Adw.Dialog) -> None:
        self._active_shells_dialog = None

    def _on_wikipedia_clicked(self, _button: Gtk.Button) -> None:
        self._open_wikipedia()

    def _open_wikipedia(self) -> None:
        self._open_uri(self._wikipedia_url)

    def _detail_wikipedia_url(self, title: str) -> str:
        article = _DETAIL_WIKI_ARTICLES.get(title)
        if article is None:
            return self._wikipedia_url
        return f"https://en.wikipedia.org/wiki/{quote(article)}"

    def _present_detail_dialog(
        self,
        title: str,
        value: str,
        explanation: str,
        detail_wiki_url: str,
    ) -> None:
        """Shows one field's value and explanation in a centred, modal dialog."""
        if self._active_detail_dialog is not None:
            self._active_detail_dialog.close()
            self._active_detail_dialog = None

        dialog = Adw.Dialog()
        dialog.set_title(title)
        dialog.set_content_width(self._DIALOG_WIDTH)
        if hasattr(dialog, "set_follows_content_size"):
            dialog.set_follows_content_size(True)
        dialog.connect("closed", self._on_detail_dialog_closed)

        header = Adw.HeaderBar()
        header.set_title_widget(Adw.WindowTitle(title=title))

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        content.set_margin_top(12)
        content.set_margin_bottom(24)
        content.set_margin_start(24)
        content.set_margin_end(24)

        sentence = self._get_smart_dialog_title(title, value)

        value_label = Gtk.Label(label=sentence)
        value_label.add_css_class("title-2")
        value_label.set_wrap(True)
        value_label.set_wrap_mode(Gtk.WrapMode.WORD)
        value_label.set_justify(Gtk.Justification.CENTER)

        explanation_label = Gtk.Label(label=explanation)
        explanation_label.add_css_class("dim-label")
        explanation_label.set_wrap(True)
        explanation_label.set_wrap_mode(Gtk.WrapMode.WORD)
        explanation_label.set_justify(Gtk.Justification.CENTER)
        explanation_label.set_max_width_chars(40)

        inner_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        inner_box.append(value_label)

        reason = self._missing_reasons.get(title)
        if reason is not None:
            reason_label = Gtk.Label(label=reason)
            reason_label.add_css_class("dim-label")
            reason_label.set_wrap(True)
            reason_label.set_wrap_mode(Gtk.WrapMode.WORD)
            reason_label.set_justify(Gtk.Justification.CENTER)
            reason_label.set_max_width_chars(40)
            inner_box.append(reason_label)

        inner_box.append(explanation_label)

        clamp = Adw.Clamp()
        clamp.set_maximum_size(self._DIALOG_TEXT_WIDTH)
        clamp.set_child(inner_box)
        content.append(clamp)

        wiki_button = Gtk.Button(label=f"Open {self._clean_title(title)} on Wikipedia")
        wiki_button.add_css_class("pill")
        wiki_button.add_css_class("suggested-action")
        wiki_button.set_halign(Gtk.Align.CENTER)
        wiki_button.connect("clicked", self._on_detail_wiki_clicked, detail_wiki_url, dialog)

        buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        buttons.set_halign(Gtk.Align.CENTER)
        buttons.set_margin_top(6)
        buttons.append(wiki_button)
        content.append(buttons)

        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(header)
        toolbar.set_content(content)
        dialog.set_child(toolbar)

        parent = self.get_root()
        dialog.present(parent if isinstance(parent, Gtk.Window) else None)
        self._active_detail_dialog = dialog

    @staticmethod
    def _clean_title(title: str) -> str:
        """Drops the unit suffix, so buttons read "Open Density on Wikipedia"."""
        return title.split(" (")[0]

    def _get_smart_dialog_title(self, title: str, value: str) -> str:
        name = self._current_context_name
        
        # Helper to handle possession
        def get_owner(n: str) -> str:
            return n + "'" if n.endswith("s") else n + "'s"

        if self._current_mode == "element":
            if title == "Atomic mass (u)":
                return f"{name} has an atomic mass of {value} u."

            if title == "Chemical block":
                # e.g. "s" -> "Hydrogen is an s-block element."
                article = "an" if value in ("s", "f") else "a"
                return f"{name} is {article} {value}-block element."
            
            elif title == "Natural occurrence":
                # e.g. "primordial" -> "Hydrogen is a natural element."
                if "primordial" in value.lower():
                    return f"{name} is a natural element."
                elif "synthetic" in value.lower():
                    return f"{name} is a synthetic element."
                elif "decay" in value.lower():
                     return f"{name} occurs from decay."
                return f"{name} is {value}."

            elif title == "Isotopic stability":
                # e.g. "Has stable isotopes" -> "Hydrogen has stable isotopes."
                if value.lower().startswith("has"):
                    return f"{name} has stable isotopes."
                return f"{name} has no stable isotopes."

            elif title.startswith("Melting point"):
                # e.g. "Hydrogen melts at -259.16 °C."
                if title in self._missing_reasons:
                    return f"{name}'s melting point is unknown."
                return f"{name} melts at {value} °C."

            elif title.startswith("Boiling point"):
                # e.g. "Hydrogen boils at -252.87 °C."
                if title in self._missing_reasons:
                    return f"{name}'s boiling point is unknown."
                return f"{name} boils at {value} °C."

            elif title == "Oxidation states":
                if title in self._missing_reasons:
                    return f"{name} has no established oxidation states."
                return f"{name} commonly shows the oxidation states {value}."

            elif title == "Electronegativity":
                if title in self._missing_reasons:
                    return f"{name}'s electronegativity is not established."
                return f"{name} has an electronegativity of {value}."

            elif title.startswith("State at 20"):
                # e.g. "Gas", or "Unknown (predicted solid)".
                if value.lower().startswith("unknown"):
                    if "(" not in value:
                        return f"{name}'s state at 20 °C is unknown."
                    predicted = value.split("(", 1)[1].rstrip(")")
                    return f"{name}'s state at 20 °C is unknown; {predicted}."
                return f"{name} is a {value.lower()} at 20 °C."

            elif title == "CPK Color":
                if title in self._missing_reasons:
                    return f"{name} has no CPK color defined."
                return f"{name}'s CPK color is {value}."

            
        # Fallback for generic or category fields
        clean_title = title.split(" (")[0].lower()
        return f"{get_owner(name)} {clean_title} is {value}."

    def _on_detail_wiki_clicked(
        self,
        _button: Gtk.Button,
        detail_wiki_url: str,
        dialog: Adw.Dialog,
    ) -> None:
        self._open_uri(detail_wiki_url)
        dialog.close()

    def _on_detail_dialog_closed(self, dialog: Adw.Dialog) -> None:
        if self._active_detail_dialog is dialog:
            self._active_detail_dialog = None

    def _open_uri(self, uri: str) -> None:
        try:
            Gio.AppInfo.launch_default_for_uri(uri, None)
        except GLib.Error:
            return

    def _reset_scroll_position(self) -> None:
        """Jumps the details back to the top.

        Only the category view uses this: switching between elements keeps the
        reader's scroll position. The idle re-apply covers the case where the
        new rows are sized in the same frame as the scroll happens.
        """
        adjustment = self.get_vadjustment()
        lower = adjustment.get_lower()
        adjustment.set_value(lower)

        def _apply_again() -> bool:
            adjustment.set_value(lower)
            return False

        GLib.idle_add(_apply_again)

    def _update_title_style(self, category: str) -> None:
        for css_class in self._title_pill.get_css_classes():
            if css_class.startswith("category-"):
                self._title_pill.remove_css_class(css_class)

        category_slug = category.lower().replace(" ", "-")
        self._title_pill.add_css_class(f"category-{category_slug}")
