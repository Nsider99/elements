"""Dialog showing the electron shells of one element.

The diagram is drawn with Cairo: a nucleus surrounded by concentric shells with
one dot per electron, which makes the periodic trend visible at a glance.
"""

from __future__ import annotations

import math
from gettext import gettext as _

from gi.repository import Adw, Gtk

from elements.data import get_element_facts
from elements.electrons import electron_count, shell_label, shells
from elements.models import Element


class ShellDiagram(Gtk.DrawingArea):
    """Concentric shells with their electrons drawn as dots."""

    _SIZE = 260
    _NUCLEUS_RADIUS = 9.0
    _ELECTRON_RADIUS = 3.2
    _EDGE_MARGIN = 16.0

    # Fixed colours so the diagram reads the same in light and dark themes.
    _RING_RGBA = (0.55, 0.55, 0.6, 0.5)
    _NUCLEUS_RGBA = (0.76, 0.11, 0.16, 1.0)
    _ELECTRON_RGBA = (0.21, 0.52, 0.89, 1.0)

    def __init__(self) -> None:
        super().__init__()
        self._shells: tuple[int, ...] = ()
        self.set_content_width(self._SIZE)
        self.set_content_height(self._SIZE)
        self.set_draw_func(self._draw)

    def set_shells(self, shells: tuple[int, ...]) -> None:
        self._shells = shells
        self.queue_draw()

    def get_shells(self) -> tuple[int, ...]:
        return self._shells

    def _draw(self, _area: Gtk.DrawingArea, cr, width: int, height: int) -> None:
        """Paints nucleus, shells and electrons (``cr`` is a cairo context)."""
        center_x = width / 2.0
        center_y = height / 2.0
        outer_radius = max(1.0, min(width, height) / 2.0 - self._EDGE_MARGIN)

        cr.set_source_rgba(*self._NUCLEUS_RGBA)
        cr.arc(center_x, center_y, self._NUCLEUS_RADIUS, 0.0, 2.0 * math.pi)
        cr.fill()

        shell_total = len(self._shells)
        if shell_total == 0:
            return

        spacing = outer_radius / shell_total
        cr.set_line_width(1.2)
        for index, electrons in enumerate(self._shells, start=1):
            radius = spacing * index
            cr.set_source_rgba(*self._RING_RGBA)
            cr.arc(center_x, center_y, radius, 0.0, 2.0 * math.pi)
            cr.stroke()

            if electrons <= 0:
                continue

            cr.set_source_rgba(*self._ELECTRON_RGBA)
            for position in range(electrons):
                angle = 2.0 * math.pi * position / electrons - math.pi / 2.0
                cr.arc(
                    center_x + radius * math.cos(angle),
                    center_y + radius * math.sin(angle),
                    self._ELECTRON_RADIUS,
                    0.0,
                    2.0 * math.pi,
                )
                cr.fill()


class ElectronShellsDialog(Adw.Dialog):
    """Shows the shell diagram plus the configuration it was derived from."""

    _CONTENT_WIDTH = 420

    def __init__(self, element: Element) -> None:
        super().__init__()
        facts = get_element_facts(element)
        configuration = facts.electron_configuration
        occupancy = shells(configuration)
        title = _("Electron shells")
        self.set_title(title)
        self.set_content_width(self._CONTENT_WIDTH)
        if hasattr(self, "set_follows_content_size"):
            self.set_follows_content_size(True)

        header = Adw.HeaderBar()
        header.set_title_widget(
            Adw.WindowTitle(title=title, subtitle=f"{element.name} ({element.symbol})")
        )

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        content.set_margin_top(18)
        content.set_margin_bottom(24)
        content.set_margin_start(24)
        content.set_margin_end(24)

        diagram = ShellDiagram()
        diagram.set_halign(Gtk.Align.CENTER)
        content.append(diagram)

        if occupancy:
            diagram.set_shells(occupancy)
            counts = Gtk.Label(
                label=" · ".join(
                    f"{shell_label(index)} {electrons}"
                    for index, electrons in enumerate(occupancy, start=1)
                )
            )
            counts.add_css_class("dim-label")
            counts.set_wrap(True)
            counts.set_justify(Gtk.Justification.CENTER)
            content.append(counts)

            total = electron_count(occupancy)
            total_label = Gtk.Label(
                label=_("{electrons} electrons in {shells} shells").format(
                    electrons=total, shells=len(occupancy)
                )
            )
            total_label.add_css_class("caption")
            total_label.add_css_class("dim-label")
            content.append(total_label)

        configuration_group = Adw.PreferencesGroup(
            title=_("Ground-state configuration")
        )
        configuration_row = Adw.ActionRow(title=_("Noble-gas shorthand"))
        configuration_row.set_subtitle(configuration or _("Not available"))
        configuration_row.add_css_class("property")
        configuration_group.add(configuration_row)
        content.append(configuration_group)

        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(header)
        toolbar.set_content(content)
        self.set_child(toolbar)


def present_electron_shells(element: Element, parent: Gtk.Widget) -> ElectronShellsDialog:
    """Presents the shells dialog for ``element`` on top of ``parent``."""
    dialog = ElectronShellsDialog(element)
    dialog.present(parent)
    return dialog
