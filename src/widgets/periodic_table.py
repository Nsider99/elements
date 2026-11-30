from __future__ import annotations

from collections.abc import Iterator
from gettext import gettext as _

from gi.repository import Gdk, GLib, GObject, Gtk

from elements.coloring import (
    COLOR_CSS_CLASSES,
    COLOR_MODES,
    DEFAULT_MODE,
    NO_DATA_CSS_CLASS,
    ColorScale,
    build_scale,
)
from elements.data import (
    CATEGORIES,
    get_category_css_class,
    get_discovery_year,
    get_elements,
    get_state_at_temperature,
)
from elements.models import Element
from elements.navigation import STEPS, next_symbol
from elements.zoom import MAX_LEVEL, clamp_level, factor, percent

_TILE_SIZE = 40
_TILE_SPACING = 5

# How long after a pan a double click is ignored: the press that ends a pan
# would otherwise be counted as the first click of one.
_PAN_SETTLE_MICROSECONDS = 400_000

_STATE_LEGEND_ITEMS: tuple[tuple[str, str, str], ...] = (
    ("Solid", _("Solid"), "state-solid"),
    ("Liquid", _("Liquid"), "state-liquid"),
    ("Gas", _("Gas"), "state-gas"),
    ("Unknown", _("Unknown"), "state-unknown"),
)

_STATE_CSS_CLASSES: tuple[str, ...] = tuple(
    css_class for _key, _label, css_class in _STATE_LEGEND_ITEMS
)

# Every class that can be used as a tile's fill colour. A tile is stripped of
# all of them before its current fill is applied, so switching between the
# classification and a numeric property can never leave a stale colour behind.
_FILL_CSS_CLASSES: frozenset[str] = (
    frozenset(COLOR_CSS_CLASSES)
    | frozenset(category.css_class for category in CATEGORIES)
    | {NO_DATA_CSS_CLASS}
)


class PeriodicTableView(Gtk.ScrolledWindow):
    __gsignals__ = {
        "element-selected": (GObject.SignalFlags.RUN_LAST, None, (object,)),
        "category-selected": (GObject.SignalFlags.RUN_LAST, None, (str,)),
        "element-activated": (GObject.SignalFlags.RUN_LAST, None, (object,)),
        "horizontal-overflow-changed": (GObject.SignalFlags.RUN_LAST, None, (bool,)),
    }

    def __init__(self) -> None:
        super().__init__()

        self.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        self.set_propagate_natural_width(False)
        self.set_min_content_width(320)
        self.set_hexpand(True)
        self.set_vexpand(True)

        self._elements = get_elements()
        self._elements_by_symbol: dict[str, Element] = {element.symbol: element for element in self._elements}
        self._positions_to_symbol: dict[tuple[int, int], str] = {
            (element.display_row, element.display_column): element.symbol for element in self._elements
        }
        self._max_display_row = max(element.display_row for element in self._elements)
        self._max_display_column = max(element.display_column for element in self._elements)

        self._buttons: dict[str, Gtk.Button] = {}
        self._symbol_by_button: dict[Gtk.Widget, str] = {}
        self._category_css_by_symbol: dict[str, str] = {
            element.symbol: get_category_css_class(element.category)
            for element in self._elements
        }
        # Colour classes currently painted on the tiles: the category classes,
        # or the ramp classes when a numeric property is being shown.
        self._coloring = DEFAULT_MODE
        self._color_css_by_symbol: dict[str, str] = dict(self._category_css_by_symbol)
        self._legend_items: dict[str, Gtk.Button] = {}
        self._legend_swatches: dict[str, Gtk.Box] = {}
        self._category_legend_box: Gtk.Box | None = None
        self._category_legend_title: Gtk.Label | None = None
        self._category_legend_flow: Gtk.FlowBox | None = None
        self._state_legend_box: Gtk.Box | None = None
        self._state_legend_title: Gtk.Label | None = None
        self._state_legend_flow: Gtk.FlowBox | None = None
        self._scale_legend_box: Gtk.Box | None = None
        self._scale_legend_title: Gtk.Label | None = None
        self._scale_legend_flow: Gtk.FlowBox | None = None
        self._scale_legend_mode: str | None = None
        
        self._selected_symbol: str | None = None
        self._horizontal_overflow = False
        self._zoom_level = 0
        self._zoom_css_class: str | None = None
        self._panning = False
        self._pan_start_h = 0.0
        self._pan_start_v = 0.0
        self._pan_ended_at = 0
        self._suppress_click = False
        self._legend_enabled = True
        self._active_filter_symbols: frozenset[str] | None = None
        self._active_timeline_symbols: frozenset[str] | None = None
        self._active_temperature_kelvin: float | None = None

        self._discovery_years = {
            element.symbol: get_discovery_year(element.symbol)
            for element in self._elements
        }

        self._grid = Gtk.Grid()
        self._grid.add_css_class("periodic-table-grid")
        self._grid.set_row_spacing(_TILE_SPACING)
        self._grid.set_column_spacing(_TILE_SPACING)
        self._grid.set_row_homogeneous(False)
        self._grid.set_column_homogeneous(False)
        self._grid.set_halign(Gtk.Align.START)

        container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        container.set_hexpand(True)
        container.set_vexpand(True)

        top_spacer = Gtk.Box()
        top_spacer.set_vexpand(True)
        bottom_spacer = Gtk.Box()
        bottom_spacer.set_vexpand(True)

        middle = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        middle.set_halign(Gtk.Align.CENTER)
        middle.append(self._grid)
        middle.append(self._build_legend())

        container.append(top_spacer)
        container.append(middle)
        container.append(bottom_spacer)

        self.set_child(container)
        self._install_click_controller()
        self._install_pan_controller()
        self._connect_adjustment_signals()

        self._build_grid()
        GLib.idle_add(self._refresh_horizontal_overflow)

    def _build_grid(self) -> None:
        self._attach_axes()
        self._attach_f_block_spacer()

        for element in self._elements:
            button = self._build_element_tile(element)
            self._buttons[element.symbol] = button
            self._symbol_by_button[button] = element.symbol
            self._grid.attach(
                button,
                element.display_column + 1,
                element.display_row + 2,
                1,
                1,
            )

        lanthanides_label = Gtk.Label(label="Lanthanides (La-Lu)")
        lanthanides_label.add_css_class("dim-label")
        lanthanides_label.add_css_class("axis-label")
        lanthanides_label.set_halign(Gtk.Align.END)
        lanthanides_label.set_valign(Gtk.Align.CENTER)
        self._grid.attach(lanthanides_label, 0, 10, 1, 1)

        actinides_label = Gtk.Label(label="Actinides (Ac-Lr)")
        actinides_label.add_css_class("dim-label")
        actinides_label.add_css_class("axis-label")
        actinides_label.set_halign(Gtk.Align.END)
        actinides_label.set_valign(Gtk.Align.CENTER)
        self._grid.attach(actinides_label, 0, 11, 1, 1)

    def _attach_axes(self) -> None:
        group_header = self._build_axis_header("Group", "pan-end-symbolic")
        self._grid.attach(group_header, 0, 0, 1, 1)
        
        period_header = self._build_axis_header("Period", "pan-down-symbolic")
        self._grid.attach(period_header, 0, 1, 1, 1)

        for group in range(1, 19):
            label = Gtk.Label(label=str(group))
            label.add_css_class("axis-label")
            label.set_halign(Gtk.Align.CENTER)
            label.set_valign(Gtk.Align.CENTER)
            self._grid.attach(label, group, 0, 1, 1)

        for period in range(1, 8):
            label = Gtk.Label(label=str(period))
            label.add_css_class("axis-label")
            label.set_halign(Gtk.Align.END)
            label.set_valign(Gtk.Align.CENTER)
            self._grid.attach(label, 0, period + 1, 1, 1)

    def _attach_f_block_spacer(self) -> None:
        spacer = Gtk.Box()
        spacer.add_css_class("periodic-spacer")
        spacer.set_size_request(-1, 8)
        self._grid.attach(spacer, 0, 9, 19, 1)

    def _build_axis_header(self, text: str, icon_name: str) -> Gtk.Widget:
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        box.set_halign(Gtk.Align.START)
        box.set_valign(Gtk.Align.CENTER)

        label = Gtk.Label(label=text)
        label.add_css_class("axis-label")
        label.add_css_class("axis-header-label")
        label.set_halign(Gtk.Align.START)
        label.set_valign(Gtk.Align.CENTER)

        icon = Gtk.Image.new_from_icon_name(icon_name)
        icon.set_valign(Gtk.Align.CENTER)
        icon.set_pixel_size(12)
        icon.add_css_class("dim-label")

        box.append(label)
        box.append(icon)
        return box

    def _build_legend(self) -> Gtk.Widget:
        self._legend_panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self._legend_panel.add_css_class("legend-panel")
        self._legend_panel.set_halign(Gtk.Align.START)

        # Category section
        self._category_legend_box, self._category_legend_title, self._category_legend_flow = \
            self._create_legend_section(_("Classification Index"))
        self._legend_panel.append(self._category_legend_box)

        # State section
        self._state_legend_box, self._state_legend_title, self._state_legend_flow = \
            self._create_legend_section(_("State of Aggregation"))
        self._legend_panel.append(self._state_legend_box)

        # Numeric property section, only shown while the table is coloured by one
        self._scale_legend_box, self._scale_legend_title, self._scale_legend_flow = \
            self._create_legend_section(_("Colour Scale"))
        self._scale_legend_box.set_visible(False)
        self._legend_panel.append(self._scale_legend_box)

        self._update_legend_visibility()
        return self._legend_panel

    def _create_legend_section(self, title: str) -> tuple[Gtk.Box, Gtk.Label, Gtk.FlowBox]:
        section = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        
        label = Gtk.Label(label=title)
        label.add_css_class("legend-title")
        label.set_halign(Gtk.Align.START)
        section.append(label)

        flow = Gtk.FlowBox()
        flow.add_css_class("legend-flow")
        flow.set_selection_mode(Gtk.SelectionMode.NONE)
        flow.set_homogeneous(False)
        flow.set_row_spacing(6)
        flow.set_column_spacing(10)
        flow.set_max_children_per_line(5)
        flow.set_halign(Gtk.Align.START)
        section.append(flow)

        return section, label, flow

    def _update_legend_visibility(self) -> None:
        self._legend_panel.set_visible(self._legend_enabled)
        if not self._legend_enabled:
            return

        scale = build_scale(self._coloring)

        # 1. Classification Legend
        # Keep visible if NO temperature filter, OR if a classification filter is active
        show_categories = scale is None and (
            self._active_temperature_kelvin is None or self._active_filter_symbols is not None
        )
        self._category_legend_box.set_visible(show_categories)
        if show_categories and not self._category_legend_flow.get_first_child():
             self._populate_legend_flow(self._category_legend_flow, "category")

        # 2. State Legend
        show_states = self._active_temperature_kelvin is not None and scale is None
        self._state_legend_box.set_visible(show_states)
        if show_states and not self._state_legend_flow.get_first_child():
             self._populate_legend_flow(self._state_legend_flow, "state")

        # 3. Property Legend
        self._populate_scale_legend(scale)
        if self._scale_legend_box is not None:
            self._scale_legend_box.set_visible(scale is not None)

    def _populate_scale_legend(self, scale: ColorScale | None) -> None:
        """Fills the property legend once per mode, not on every filter change."""
        if self._scale_legend_flow is None or self._scale_legend_box is None:
            return

        mode = None if scale is None else scale.mode
        if mode == self._scale_legend_mode:
            return
        self._scale_legend_mode = mode

        flow = self._scale_legend_flow
        while (child := flow.get_first_child()) is not None:
            flow.remove(child)

        if scale is None or self._scale_legend_title is None:
            return

        self._scale_legend_title.set_label(scale.title)
        for css_class, label_text in zip(COLOR_CSS_CLASSES, scale.steps):
            self._add_legend_item(flow, css_class, label_text, css_class, False)
        self._add_legend_item(
            flow, NO_DATA_CSS_CLASS, _("No data"), NO_DATA_CSS_CLASS, False
        )

    def set_legend_visible(self, visible: bool) -> None:
        """Shows or hides the whole legend panel below the table."""
        self._legend_enabled = visible
        self._update_legend_visibility()

    def _populate_legend_flow(self, flow: Gtk.FlowBox, mode: str) -> None:
        # Clear existing children
        while (child := flow.get_first_child()) is not None:
            flow.remove(child)

        if mode == "category":
            for category in CATEGORIES:
                self._add_legend_item(
                    flow, category.key, category.label, category.css_class, True
                )
        else:
            for key, display_label, css_class in _STATE_LEGEND_ITEMS:
                self._add_legend_item(flow, key, display_label, css_class, False)

    def _add_legend_item(self, flow: Gtk.FlowBox, key: str, label_text: str, css_class: str, clickable: bool) -> None:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        row.add_css_class("legend-item")
        row.set_halign(Gtk.Align.START)

        swatch = Gtk.Box()
        swatch.add_css_class("legend-swatch")
        swatch.add_css_class(css_class)

        label = Gtk.Label(label=label_text)
        label.set_halign(Gtk.Align.START)
        label.set_wrap(True)

        row.append(swatch)
        row.append(label)

        button = Gtk.Button()
        button.add_css_class("flat")
        button.add_css_class("legend-button")
        button.set_child(row)
        
        if clickable:
            button.set_tooltip_text(_("Show details for {}").format(label_text))
            button.connect("clicked", self._on_category_clicked, key)
            self._legend_items[key] = button
            self._legend_swatches[key] = swatch
        else:
            button.set_can_focus(False)

        flow.insert(button, -1)
    
    def _build_element_tile(self, element: Element) -> Gtk.Button:
        button = Gtk.Button()
        button.add_css_class("element-button")
        button.add_css_class(self._color_css_by_symbol[element.symbol])
        button.set_tooltip_text(f"{element.name} ({element.symbol})")
        button.set_size_request(_TILE_SIZE, _TILE_SIZE)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        content.set_valign(Gtk.Align.CENTER)
        content.set_halign(Gtk.Align.CENTER)

        atomic_number = Gtk.Label(label=str(element.atomic_number))
        atomic_number.add_css_class("element-number")

        symbol = Gtk.Label(label=element.symbol)
        symbol.add_css_class("element-symbol")

        content.append(atomic_number)
        content.append(symbol)
        button.set_child(content)

        button.connect("clicked", self._on_element_clicked, element)
        return button

    def _connect_adjustment_signals(self) -> None:
        adjustment = self.get_hadjustment()
        adjustment.connect("changed", self._on_adjustment_changed)
        adjustment.connect("notify::page-size", self._on_adjustment_changed)
        adjustment.connect("notify::upper", self._on_adjustment_changed)

    def _on_adjustment_changed(self, *_args: object) -> None:
        self._refresh_horizontal_overflow()

    def _refresh_horizontal_overflow(self) -> bool:
        adjustment = self.get_hadjustment()
        overflow = (adjustment.get_upper() - adjustment.get_page_size()) > 1.0
        self._horizontal_overflow = overflow
        self.emit("horizontal-overflow-changed", overflow)
        return False

    def has_horizontal_overflow(self) -> bool:
        return self._horizontal_overflow

    def _install_click_controller(self) -> None:
        # Captured before the tiles' own buttons see it, so a double click is
        # recognised without disturbing the buttons' single-click behaviour.
        click = Gtk.GestureClick()
        click.set_button(0)
        click.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        click.connect("pressed", self._on_pressed)
        self.add_controller(click)

    def _install_pan_controller(self) -> None:
        """Click and hold to drag the table around, like a map.

        Gestures live in their own groups per widget, so this one keeps the
        press even when it lands on a tile: dragging straight off a tile pans,
        while a press and release without movement stays a plain click.
        """
        drag = Gtk.GestureDrag()
        drag.set_button(Gdk.BUTTON_PRIMARY)
        drag.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        drag.connect("drag-begin", self._on_drag_begin)
        drag.connect("drag-update", self._on_drag_update)
        drag.connect("drag-end", self._on_drag_end)
        # GTK 4 has no drag-cancel; a cancelled gesture emits GtkGesture::cancel.
        drag.connect("cancel", self._on_drag_end)
        self.add_controller(drag)

    def _on_drag_begin(
        self, _gesture: Gtk.GestureDrag, _start_x: float, _start_y: float
    ) -> None:
        self._panning = True
        self._pan_start_h = self.get_hadjustment().get_value()
        self._pan_start_v = self.get_vadjustment().get_value()

    def _on_drag_update(
        self, _gesture: Gtk.GestureDrag, offset_x: float, offset_y: float
    ) -> None:
        if not self._panning:
            return
        if abs(offset_x) > 1.0 or abs(offset_y) > 1.0:
            # The release would otherwise look like a click on the tile the
            # drag started from; the click handlers read this flag and skip it.
            self._suppress_click = True
            self._set_cursor("grabbing")
        # The table follows the pointer, so scrolling back equals the offset.
        self.get_hadjustment().set_value(self._pan_start_h - offset_x)
        self.get_vadjustment().set_value(self._pan_start_v - offset_y)

    def _on_drag_end(self, *_args: object) -> None:
        self._panning = False
        self._set_cursor(None)
        # A press and release without movement is a plain click: it must stay
        # eligible as the first click of a double click.
        if not self._suppress_click:
            return
        self._pan_ended_at = GLib.get_monotonic_time()
        GLib.idle_add(self._clear_suppressed_click)

    def _clear_suppressed_click(self) -> bool:
        self._suppress_click = False
        return False

    def _pan_settling(self) -> bool:
        """True right after a pan, when the release must not start a double click."""
        return (
            GLib.get_monotonic_time() - self._pan_ended_at < _PAN_SETTLE_MICROSECONDS
        )

    def _set_cursor(self, name: str | None) -> None:
        cursor = None if name is None else Gdk.Cursor.new_from_name(name, None)
        self.set_cursor(cursor)

    def _on_pressed(self, gesture: Gtk.GestureClick, n_press: int, x: float, y: float) -> None:
        """A double click on a tile asks for that element's electron shells."""
        if n_press != 2 or gesture.get_current_button() != 1:
            return
        if self._pan_settling():
            return
        symbol = self._element_symbol_at(self.pick(x, y, Gtk.PickFlags.DEFAULT))
        if symbol is None:
            return
        self.emit("element-activated", self._elements_by_symbol[symbol])

    def _ancestors(self, widget: Gtk.Widget | None) -> Iterator[Gtk.Widget]:
        """The widget and its parents, up to but excluding the table itself."""
        while widget is not None and widget is not self:
            yield widget
            widget = widget.get_parent()

    def _element_symbol_at(self, widget: Gtk.Widget | None) -> str | None:
        """Symbol of the element tile that ``widget`` belongs to, if any."""
        for ancestor in self._ancestors(widget):
            symbol = self._symbol_by_button.get(ancestor)
            if symbol is not None:
                return symbol
        return None

    def _legend_category_at(self, widget: Gtk.Widget | None) -> str | None:
        """Category of the legend button that ``widget`` belongs to, if any."""
        for ancestor in self._ancestors(widget):
            for category, button in self._legend_items.items():
                if button is ancestor:
                    return category
        return None

    def _on_element_clicked(self, _button: Gtk.Button, element: Element) -> None:
        if self._suppress_click:
            return
        self.activate_symbol(element.symbol)

    def _on_category_clicked(self, button: Gtk.Button, category: str) -> None:
        if self._suppress_click:
            return
        button.grab_focus()
        self.emit("category-selected", category)

    def select_symbol(self, symbol: str, *, focus: bool = False) -> None:
        if symbol not in self._buttons:
            return
        if not self.is_symbol_selectable(symbol):
            return

        if self._selected_symbol == symbol:
            if focus:
                self._buttons[symbol].grab_focus()
            return

        if self._selected_symbol and self._selected_symbol in self._buttons:
            self._buttons[self._selected_symbol].remove_css_class("selected")

        self._selected_symbol = symbol
        self._buttons[symbol].add_css_class("selected")
        if focus:
            self._buttons[symbol].grab_focus()

    def activate_symbol(self, symbol: str, *, focus: bool = True) -> bool:
        element = self._elements_by_symbol.get(symbol)
        if element is None:
            return False
        if not self.is_symbol_selectable(symbol):
            return False

        self.select_symbol(symbol, focus=focus)
        self.emit("element-selected", element)
        return True

    def get_selected_symbol(self) -> str | None:
        """Returns the symbol of the currently highlighted element, if any."""
        return self._selected_symbol

    def activate_selected(self) -> bool:
        """Activates what the keyboard cursor points at (Enter/Space)."""
        category = self._focused_legend_category()
        if category is not None:
            self.emit("category-selected", category)
            return True

        element = self._cursor_element()
        if element is None:
            return False
        return self.activate_symbol(element.symbol, focus=True)

    def navigate_selection(self, direction: str) -> bool:
        """Moves the selection one cell in ``direction``.

        Arrow keys only ever move through the table: the highlight is the
        cursor, the key is always consumed so focus cannot wander off, and the
        legend below stays a plain Tab/click target.
        """
        if direction not in STEPS:
            return False

        element = self._cursor_element()
        if element is not None:
            target = self._element_in_direction(element, direction)
            if target is not None:
                self.activate_symbol(target.symbol, focus=True)
        return True

    def _cursor_element(self) -> Element | None:
        """Element the arrow keys move away from: focused tile, else selection."""
        focused = self._focused_widget()
        symbol = self._element_symbol_at(focused)
        if symbol is None:
            symbol = self._selected_symbol
        if symbol is None:
            return None
        return self._elements_by_symbol.get(symbol)

    def _element_in_direction(self, element: Element, direction: str) -> Element | None:
        """Next selectable element in ``direction``, or None at the edge."""
        symbol = next_symbol(
            (element.display_row, element.display_column),
            direction,
            self._positions_to_symbol,
            (self._max_display_row, self._max_display_column),
            self.is_symbol_selectable,
        )
        if symbol is None:
            return None
        return self._elements_by_symbol[symbol]

    def _focused_widget(self) -> Gtk.Widget | None:
        root = self.get_root()
        if isinstance(root, Gtk.Window):
            return root.get_focus()
        return None

    def _focused_legend_category(self) -> str | None:
        return self._legend_category_at(self._focused_widget())

    def apply_filter(self, symbols: frozenset[str] | None) -> None:
        self._active_filter_symbols = symbols
        self._update_legend_visibility()
        self._sync_element_states()

    def apply_timeline_filter(self, year: int | None) -> None:
        if year is None:
            self._active_timeline_symbols = None
        else:
            self._active_timeline_symbols = frozenset(
                symbol for symbol, discovery_year in self._discovery_years.items()
                if discovery_year <= year
            )
        self._sync_element_states()

    def apply_temperature_filter(self, kelvin: float | None) -> None:
        self._active_temperature_kelvin = kelvin
        self._update_legend_visibility()
        self._sync_element_states()

    def _sync_element_states(self) -> None:
        for symbol, button in self._buttons.items():
            in_filter = self._active_filter_symbols is None or symbol in self._active_filter_symbols
            in_timeline = self._active_timeline_symbols is None or symbol in self._active_timeline_symbols
            is_match = in_filter and in_timeline
            button.set_sensitive(is_match)

            # Reset styles
            button.remove_css_class("filter-match")
            button.remove_css_class("filter-muted")
            for css_class in _STATE_CSS_CLASSES:
                button.remove_css_class(css_class)
            for css_class in _FILL_CSS_CLASSES:
                button.remove_css_class(css_class)

            # Filters, then the chosen colouring, then the temperature states:
            # the most deliberate choice wins the tile's fill colour.
            if not is_match:
                button.add_css_class("filter-muted")
            elif self._coloring != DEFAULT_MODE:
                button.add_css_class(self._color_css_by_symbol[symbol])
            elif self._active_temperature_kelvin is not None:
                state = get_state_at_temperature(symbol, self._active_temperature_kelvin)
                button.add_css_class(f"state-{state.casefold()}")
            elif self._active_filter_symbols is not None:
                button.add_css_class("filter-match")
            else:
                button.add_css_class(self._color_css_by_symbol[symbol])

        if self._selected_symbol is not None and not self.is_symbol_selectable(self._selected_symbol):
            self._buttons[self._selected_symbol].remove_css_class("selected")
            self._selected_symbol = None

    def set_coloring(self, mode: str) -> None:
        """Colours the tiles by classification or by one numeric property."""
        if mode not in COLOR_MODES or mode == self._coloring:
            return

        scale = build_scale(mode)
        self._coloring = mode
        if scale is None:
            self._color_css_by_symbol = dict(self._category_css_by_symbol)
        else:
            self._color_css_by_symbol = {
                symbol: scale.css_class(symbol) for symbol in self._buttons
            }

        self._update_legend_visibility()
        self._sync_element_states()

    def get_coloring(self) -> str:
        """The colouring mode the table is currently using."""
        return self._coloring

    def get_zoom_level(self) -> int:
        """The current zoom level; 0 is the table's base size."""
        return self._zoom_level

    def set_zoom_level(self, level: int) -> bool:
        """Scales the whole table to ``level``; returns whether it changed."""
        level = clamp_level(level)
        if level == self._zoom_level:
            return False
        self._zoom_level = level
        self._apply_zoom()
        return True

    def zoom_in(self) -> bool:
        return self.set_zoom_level(self._zoom_level + 1)

    def zoom_out(self) -> bool:
        return self.set_zoom_level(self._zoom_level - 1)

    def can_zoom_in(self) -> bool:
        return self._zoom_level < MAX_LEVEL

    def can_zoom_out(self) -> bool:
        return self._zoom_level > 0

    def _apply_zoom(self) -> None:
        """Grows the tiles, their spacing and their text all by one factor."""
        scale = factor(self._zoom_level)
        tile = round(_TILE_SIZE * scale)
        spacing = max(_TILE_SPACING, round(_TILE_SPACING * scale))

        self._grid.set_row_spacing(spacing)
        self._grid.set_column_spacing(spacing)
        for button in self._buttons.values():
            button.set_size_request(tile, tile)

        if self._zoom_css_class is not None:
            self._grid.remove_css_class(self._zoom_css_class)
            self._zoom_css_class = None
        if self._zoom_level:
            self._zoom_css_class = f"zoom-{percent(self._zoom_level)}"
            self._grid.add_css_class(self._zoom_css_class)

        GLib.idle_add(self._refresh_horizontal_overflow)

    def apply_classification_focus(self, category: str | None) -> None:
        for legend_category, button in self._legend_items.items():
            selected = category is not None and legend_category == category
            
            # Use opacity instead of visibility to prevent layout shifts.
            if category is not None and not selected:
                button.set_opacity(0.35)
            else:
                button.set_opacity(1.0)

            swatch = self._legend_swatches[legend_category]
            if selected:
                swatch.add_css_class("legend-swatch-active")
                button.add_css_class("legend-item-active")
            else:
                swatch.remove_css_class("legend-swatch-active")
                button.remove_css_class("legend-item-active")

    def is_symbol_selectable(self, symbol: str) -> bool:
        if symbol not in self._buttons:
            return False
        
        in_filter = self._active_filter_symbols is None or symbol in self._active_filter_symbols
        in_timeline = self._active_timeline_symbols is None or symbol in self._active_timeline_symbols
        
        return in_filter and in_timeline

