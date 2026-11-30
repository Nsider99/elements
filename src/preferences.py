"""The preferences dialog."""

from __future__ import annotations

from gettext import gettext as _

from gi.repository import Adw, Gio, Gtk

from elements.settings import (
    AUTO_SHOW_SIDEBAR,
    COLOR_SCHEME,
    COLOR_SCHEME_DARK,
    COLOR_SCHEME_LIGHT,
    COLOR_SCHEME_SYSTEM,
    COLOR_SCHEME_VALUES,
    SHOW_LEGEND,
    SettingsType,
)

_COLOR_SCHEMES = {
    COLOR_SCHEME_SYSTEM: Adw.ColorScheme.DEFAULT,
    COLOR_SCHEME_LIGHT: Adw.ColorScheme.FORCE_LIGHT,
    COLOR_SCHEME_DARK: Adw.ColorScheme.FORCE_DARK,
}


def apply_color_scheme(settings: SettingsType) -> None:
    """Applies the stored theme to every window and dialog.

    Runs at startup and whenever the key changes, so the appearance also
    follows edits made outside the dialog (for example with dconf-editor).
    """
    scheme = _COLOR_SCHEMES.get(
        settings.get_string(COLOR_SCHEME), Adw.ColorScheme.DEFAULT
    )
    Adw.StyleManager.get_default().set_color_scheme(scheme)


class PreferencesDialog(Adw.PreferencesDialog):
    """Application preferences: theme, legend and navigation options."""

    def __init__(self, settings: SettingsType) -> None:
        super().__init__()

        self.set_title(_("Preferences"))
        self._settings = settings

        appearance = Adw.PreferencesGroup()
        appearance.add(self._color_scheme_row())
        appearance.add(
            self._switch_row(
                title=_("Show legend"),
                subtitle=_(
                    "Display the classification and state legend below the table"
                ),
                key=SHOW_LEGEND,
            )
        )

        navigation = Adw.PreferencesGroup(title=_("Navigation"))
        navigation.add(
            self._switch_row(
                title=_("Open the details sidebar automatically"),
                subtitle=_(
                    "Show element details as soon as a table entry is selected"
                ),
                key=AUTO_SHOW_SIDEBAR,
            )
        )

        page = Adw.PreferencesPage()
        page.add(appearance)
        page.add(navigation)
        self.add(page)

    def _color_scheme_row(self) -> Adw.ComboRow:
        row = Adw.ComboRow(
            title=_("Theme"),
            subtitle=_("Use a light or dark appearance, or follow the system"),
            model=Gtk.StringList.new(
                [_("Follow the system"), _("Light"), _("Dark")]
            ),
        )
        current = self._settings.get_string(COLOR_SCHEME)
        if current in COLOR_SCHEME_VALUES:
            row.set_selected(COLOR_SCHEME_VALUES.index(current))
        row.connect("notify::selected", self._on_color_scheme_selected)
        return row

    def _on_color_scheme_selected(self, row: Adw.ComboRow, _pspec: object) -> None:
        index = row.get_selected()
        if 0 <= index < len(COLOR_SCHEME_VALUES):
            self._settings.set_string(COLOR_SCHEME, COLOR_SCHEME_VALUES[index])

    def _switch_row(self, *, title: str, subtitle: str, key: str) -> Adw.SwitchRow:
        row = Adw.SwitchRow(title=title, subtitle=subtitle)
        self._settings.bind(key, row, "active", Gio.SettingsBindFlags.DEFAULT)
        return row
