# main.py
#
# Copyright 2026 Nikos
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
#
# SPDX-License-Identifier: GPL-3.0-or-later

import sys
import gi

from gettext import gettext as _

gi.require_version('Gtk', '4.0')
gi.require_version('Adw', '1')

from gi.repository import Gtk, Gdk, Gio, Adw
from .preferences import PreferencesDialog, apply_color_scheme
from .settings import COLOR_SCHEME, get_settings
from .window import ElementsWindow


class ElementsApplication(Adw.Application):
    """The main application singleton class."""

    def __init__(self, version):
        super().__init__(application_id='io.github.Nsider99.Elements',
                         flags=Gio.ApplicationFlags.DEFAULT_FLAGS,
                         resource_base_path='/io/github/Nsider99/Elements')
        self._version = version
        self._settings = get_settings()
        self._preferences_dialog = None
        self.create_action('quit', lambda *_: self.quit(), ['<control>q'])
        self.create_action('about', self.on_about_action)
        self.create_action('shortcuts', self.on_shortcuts_action, ['<control>question'])
        self.create_action('preferences', self.on_preferences_action, ['<control>comma'])

    def do_startup(self):
        """Load the application stylesheet before the first window is built."""
        # Chain up explicitly: for GApplication vfuncs PyGObject does not bind
        # ``self`` when chaining through ``super()``.
        Adw.Application.do_startup(self)

        provider = Gtk.CssProvider()
        provider.load_from_resource('/io/github/Nsider99/Elements/styles.css')
        display = Gdk.Display.get_default()
        if display is not None:
            Gtk.StyleContext.add_provider_for_display(
                display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )

        # Apply the stored theme before the first window is created and keep it
        # in sync afterwards (the preferences dialog only writes the key).
        apply_color_scheme(self._settings)
        self._settings.connect("changed", self._on_settings_changed)

    def _on_settings_changed(self, _settings, key: str) -> None:
        if key == COLOR_SCHEME:
            apply_color_scheme(self._settings)

    def do_activate(self):
        """Called when the application is activated.

        We raise the application's main window, creating it if
        necessary.
        """
        win = self.props.active_window
        if not win:
            win = ElementsWindow(application=self)
        win.present()

    def on_about_action(self, *args):
        """Callback for the app.about action."""
        about = Adw.AboutDialog(application_name='Elements',
                                application_icon='io.github.Nsider99.Elements',
                                developer_name='Nikos',
                                version=self._version,
                                # Translators: Replace "translator-credits" with your name/username, and optionally an email or URL.
                                translator_credits = _('translator-credits'),
                                developers=['Nikos'],
                                copyright='© 2026 Nikos')
        about.present(self.props.active_window)

    def on_shortcuts_action(self, *args):
        """Callback for the app.shortcuts action."""
        builder = Gtk.Builder()
        builder.add_from_resource('/io/github/Nsider99/Elements/shortcuts-dialog.ui')
        dialog = builder.get_object('shortcuts_dialog')
        if dialog is not None:
            dialog.present(self.props.active_window)

    def on_preferences_action(self, *args):
        """Callback for the app.preferences action."""
        window = self.props.active_window
        if window is None:
            return

        if self._preferences_dialog is None:
            self._preferences_dialog = PreferencesDialog(self._settings)
            self._preferences_dialog.connect(
                'closed', self._on_preferences_dialog_closed)
        self._preferences_dialog.present(window)

    def _on_preferences_dialog_closed(self, _dialog):
        self._preferences_dialog = None

    def create_action(self, name, callback, shortcuts=None):
        """Add an application action.

        Args:
            name: the name of the action
            callback: the function to be called when the action is
              activated
            shortcuts: an optional list of accelerators
        """
        action = Gio.SimpleAction.new(name, None)
        action.connect("activate", callback)
        self.add_action(action)
        if shortcuts:
            self.set_accels_for_action(f"app.{name}", shortcuts)


def main(version):
    """The application's entry point."""
    app = ElementsApplication(version)
    return app.run(sys.argv)
