"""Main application window for Elements.

Builds the periodic table view, the detail sidebar, the filter bar and the
search popover, and keeps all of them in sync.
"""

from __future__ import annotations

from collections.abc import Callable
from gettext import gettext as _

from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from elements.coloring import COLOR_MODES, DEFAULT_MODE, mode_title
from elements.data import get_categories, get_element_index, get_elements
from elements.filtering import (
    FILTER_GROUPS,
    TIMELINE_MAX_YEAR,
    TIMELINE_MIN_YEAR,
    FilterCatalog,
    FilterSelection,
    SearchResult,
    normalize_query,
    search,
)
from elements.models import Element
from elements.settings import (
    AUTO_SHOW_SIDEBAR,
    SHOW_LEGEND,
    ZOOM,
    SettingsType,
    get_settings,
)
from elements.widgets import ElementSidebar, PeriodicTableView
from elements.widgets.electron_shells import present_electron_shells


class ElementsWindow(Adw.ApplicationWindow):
    _SIDEBAR_MIN_WIDTH = 320
    _SIDEBAR_MAX_WIDTH = 320
    _SIDEBAR_WIDTH_FRACTION = 0.28
    _SIDEBAR_COLLAPSE_BREAKPOINT_SP = 960
    _SCROLL_STEP = 28.0

    def __init__(self, application: Adw.Application) -> None:
        super().__init__(application=application, title="Elements")

        self.set_size_request(360, 420)
        self.set_default_size(1000, 710)

        self._settings = get_settings()
        self._auto_show_sidebar = self._settings.get_boolean(AUTO_SHOW_SIDEBAR)

        self._elements = get_elements()
        self._element_index = get_element_index()
        self._search_categories: tuple[str, ...] = tuple(
            category.key for category in get_categories()
        )

        self._search_query = ""
        self._search_results: tuple[SearchResult, ...] = ()
        self._search_cycle_index = 0
        self._search_entry = Gtk.SearchEntry()
        self._configure_search_entry()
        self._search_button = self._create_search_button()
        self._search_popover = self._create_search_popover()
        self._sidebar_toggle_button = self._create_sidebar_toggle_button()
        self._menu_button = self._create_menu_button()
        self._syncing_sidebar_toggle = False
        self._shells_dialog: Adw.Dialog | None = None

        self._catalog = FilterCatalog.load()
        self._selection = FilterSelection()
        self._filter_buttons: dict[str, Adw.SplitButton] = {}
        for group in FILTER_GROUPS:
            self._filter_buttons[group] = self._create_filter_button(group)
        self._install_filter_actions()
        self._install_coloring_actions()

        self._timeline_toggle_button = Gtk.ToggleButton()
        self._timeline_toggle_button.add_css_class("small-button")
        self._timeline_toggle_button.set_label(_("Discovery Timeline"))
        self._timeline_toggle_button.connect("toggled", self._on_timeline_toggled)

        self._timeline_slider = Gtk.Scale.new_with_range(
            Gtk.Orientation.HORIZONTAL, TIMELINE_MIN_YEAR, TIMELINE_MAX_YEAR, 1
        )
        self._timeline_slider.set_draw_value(True)
        self._timeline_slider.set_value_pos(Gtk.PositionType.TOP)
        self._timeline_slider.set_value(TIMELINE_MIN_YEAR)
        self._timeline_slider.set_hexpand(True)
        self._timeline_slider.set_format_value_func(self._format_timeline_value)
        self._timeline_slider.connect("value-changed", self._on_timeline_slider_changed)

        self._timeline_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self._timeline_container.set_visible(False)
        self._timeline_container.set_margin_start(24)
        self._timeline_container.set_margin_end(24)
        self._timeline_container.set_margin_bottom(10)
        self._timeline_container.append(self._clamp_slider(self._timeline_slider))

        self._state_toggle_button = Gtk.ToggleButton()
        self._state_toggle_button.add_css_class("small-button")
        self._state_toggle_button.set_label(_("State of Aggregation"))
        self._state_toggle_button.connect("toggled", self._on_state_toggled)

        self._state_slider = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 6000, 10)
        self._state_slider.set_draw_value(True)
        self._state_slider.set_value_pos(Gtk.PositionType.TOP)
        self._state_slider.set_value(293.15)
        self._state_slider.set_hexpand(True)
        self._state_slider.set_format_value_func(self._format_state_value)
        self._state_slider.connect("value-changed", self._on_state_slider_changed)

        self._state_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self._state_container.set_visible(False)
        self._state_container.set_margin_start(24)
        self._state_container.set_margin_end(24)
        self._state_container.set_margin_bottom(10)
        self._state_container.append(self._clamp_slider(self._state_slider))

        self._periodic_table = PeriodicTableView()
        self._periodic_table.set_legend_visible(
            self._settings.get_boolean(SHOW_LEGEND)
        )
        self._periodic_table.set_zoom_level(self._settings.get_int(ZOOM))
        self._zoom_controls = self._build_zoom_controls()
        self._sidebar = ElementSidebar()
        self._sidebar.set_header_end_widget(self._search_button)
        self._table_content = self._build_table_content()
        self._uses_overlay_split = hasattr(Adw, "OverlaySplitView")
        # The details sidebar starts closed and is opened on demand: with the
        # header bar toggle, the search popover, or a selection when the
        # "open the details sidebar automatically" preference is on.
        self._is_sidebar_open = False
        self._split_view = self._build_split_view()
        if self._uses_overlay_split:
            self._split_view.connect("notify::show-sidebar", self._on_overlay_sidebar_visibility_changed)
            self._install_sidebar_breakpoint()

        self.set_content(self._split_view)
        self._settings.connect("changed", self._on_settings_changed)
        self._install_sidebar_scroll_forwarding()
        self._install_keyboard_navigation()

        self._periodic_table.connect("element-selected", self._on_element_selected)
        self._periodic_table.connect("category-selected", self._on_category_selected)
        self._periodic_table.connect("element-activated", self._on_element_activated)

        self._sidebar.connect("element-previous", self._on_element_previous)
        self._sidebar.connect("element-next", self._on_element_next)

        hydrogen = self._element_index["H"]
        self._periodic_table.select_symbol(hydrogen.symbol)
        self._sidebar.set_element(hydrogen)
        self._sync_sidebar_state()

    def _configure_search_entry(self) -> None:
        self._search_entry.set_placeholder_text(_("Search element..."))
        self._search_entry.set_width_chars(20)
        self._search_entry.connect("search-changed", self._on_search_changed)
        self._search_entry.connect("activate", self._on_search_activate)

    @staticmethod
    def _clamp_slider(slider: Gtk.Widget) -> Adw.Clamp:
        clamp = Adw.Clamp()
        clamp.set_maximum_size(620)
        clamp.set_child(slider)
        return clamp

    def _create_search_button(self) -> Gtk.Button:
        button = Gtk.Button()
        button.add_css_class("flat")
        button.set_icon_name("system-search-symbolic")
        button.set_tooltip_text(_("Search elements (Ctrl+F)"))
        button.connect("clicked", self._on_search_button_clicked)
        return button

    def _create_search_popover(self) -> Gtk.Popover:
        popover = Gtk.Popover.new()
        popover.set_has_arrow(True)
        popover.set_autohide(True)
        popover.set_position(Gtk.PositionType.BOTTOM)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        content.set_size_request(280, -1)
        content.set_margin_top(10)
        content.set_margin_bottom(10)
        content.set_margin_start(10)
        content.set_margin_end(10)
        content.append(self._search_entry)

        self._search_status_label = Gtk.Label(
            label=_("Type a name, symbol or atomic number")
        )
        self._search_status_label.add_css_class("caption")
        self._search_status_label.add_css_class("dim-label")
        self._search_status_label.set_halign(Gtk.Align.START)
        self._search_status_label.set_xalign(0.0)
        self._search_status_label.set_wrap(True)
        content.append(self._search_status_label)

        popover.set_child(content)
        popover.set_parent(self._search_button)
        return popover

    def _create_menu_button(self) -> Gtk.MenuButton:
        button = Gtk.MenuButton()
        button.add_css_class("flat")
        button.set_icon_name("open-menu-symbolic")
        button.set_tooltip_text(_("Main menu"))
        button.set_primary(True)
        button.set_menu_model(self._build_primary_menu())
        return button

    def _build_primary_menu(self) -> Gio.Menu:
        menu = Gio.Menu()
        menu.append_submenu(_("Colour by"), self._build_coloring_menu())

        app_section = Gio.Menu()
        app_section.append(_("Preferences"), "app.preferences")
        app_section.append(_("Keyboard Shortcuts"), "app.shortcuts")
        app_section.append(_("About Elements"), "app.about")
        menu.append_section(None, app_section)

        quit_section = Gio.Menu()
        quit_section.append(_("Quit"), "app.quit")
        menu.append_section(None, quit_section)
        return menu

    def _build_coloring_menu(self) -> Gio.Menu:
        menu = Gio.Menu()
        for mode in COLOR_MODES:
            item = Gio.MenuItem.new(mode_title(mode), "win.coloring")
            item.set_attribute_value("target", GLib.Variant("s", mode))
            menu.append_item(item)
        return menu

    def _install_coloring_actions(self) -> None:
        action = Gio.SimpleAction.new_stateful(
            "coloring", GLib.VariantType.new("s"), GLib.Variant("s", DEFAULT_MODE)
        )
        action.connect("activate", self._on_coloring_changed)
        self.add_action(action)

    def _on_coloring_changed(
        self, action: Gio.SimpleAction, value: GLib.Variant | None
    ) -> None:
        if value is None:
            return
        action.set_state(value)
        self._periodic_table.set_coloring(value.get_string())

    @staticmethod
    def _format_timeline_value(_scale: Gtk.Scale, value: float) -> str:
        if value <= TIMELINE_MIN_YEAR:
            return _("Antiquity")
        return str(int(value))

    @staticmethod
    def _format_state_value(_scale: Gtk.Scale, value: float) -> str:
        return _("{kelvin} K ({celsius} \u00b0C)").format(
            kelvin=int(value), celsius=int(value - 273.15)
        )

    def _create_sidebar_toggle_button(self) -> Gtk.ToggleButton:
        button = Gtk.ToggleButton()
        button.add_css_class("flat")
        button.set_icon_name("sidebar-show-symbolic")
        button.set_tooltip_text("Show details sidebar")
        button.set_active(False)
        button.set_visible(True)
        button.connect("toggled", self._on_sidebar_toggle_toggled)
        return button

    def _install_filter_actions(self) -> None:
        for group in FILTER_GROUPS:
            apply_action = Gio.SimpleAction.new(
                f"apply-{group}-filter", GLib.VariantType.new("s")
            )
            apply_action.connect("activate", self._on_filter_applied, group)
            self.add_action(apply_action)

            clear_action = Gio.SimpleAction.new(f"clear-{group}-filter", None)
            clear_action.connect("activate", self._on_filter_cleared, group)
            self.add_action(clear_action)

    def _create_filter_button(self, group: str) -> Adw.SplitButton:
        button = Adw.SplitButton()
        button.set_label(FilterCatalog.menu_title(group))
        button.add_css_class("small-button")
        button.add_css_class("filter-button")
        button.connect("clicked", self._on_filter_button_clicked, group)
        button.set_tooltip_text(FilterCatalog.idle_tooltip(group))
        button.set_menu_model(self._build_filter_menu(group))
        return button

    def _build_filter_menu(self, group: str) -> Gio.Menu:
        menu = Gio.Menu()
        menu.append(FilterCatalog.clear_label(group), f"win.clear-{group}-filter")
        for filter_item in self._catalog.filters_for(group):
            item = Gio.MenuItem.new(filter_item.label, f"win.apply-{group}-filter")
            item.set_attribute_value("target", GLib.Variant("s", filter_item.key))
            menu.append_item(item)
        return menu

    def _install_sidebar_scroll_forwarding(self) -> None:
        scroll = Gtk.EventControllerScroll.new(
            Gtk.EventControllerScrollFlags.VERTICAL
            | Gtk.EventControllerScrollFlags.HORIZONTAL
        )
        scroll.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        scroll.connect("scroll", self._on_window_scroll)
        self.add_controller(scroll)

    def _build_table_content(self) -> Gtk.Widget:
        toolbar = Adw.ToolbarView()

        header_bar = Adw.HeaderBar()
        header_bar.set_title_widget(Adw.WindowTitle(title=_("Elements")))
        header_bar.pack_start(self._sidebar_toggle_button)
        header_bar.pack_end(self._menu_button)
        toolbar.add_top_bar(header_bar)
        toolbar.add_top_bar(self._build_filter_top_bar())

        toolbar.set_content(self._build_table_area())
        return toolbar

    def _build_table_area(self) -> Gtk.Widget:
        """The table with the zoom control floating in its bottom right corner."""
        overlay = Gtk.Overlay()
        overlay.set_child(self._periodic_table)
        overlay.add_overlay(self._zoom_controls)
        return overlay

    def _build_zoom_controls(self) -> Gtk.Widget:
        controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        controls.add_css_class("zoom-controls")
        controls.set_halign(Gtk.Align.END)
        controls.set_valign(Gtk.Align.END)
        controls.set_margin_end(12)
        controls.set_margin_bottom(12)

        self._zoom_out_button = self._create_zoom_button(
            "\u2212", _("Zoom out"), self._on_zoom_out_clicked
        )
        self._zoom_in_button = self._create_zoom_button(
            "+", _("Zoom in"), self._on_zoom_in_clicked
        )

        controls.append(self._zoom_out_button)
        controls.append(self._zoom_in_button)
        self._update_zoom_buttons()
        return controls

    def _create_zoom_button(
        self,
        label: str,
        tooltip: str,
        handler: Callable[[Gtk.Button], None],
    ) -> Gtk.Button:
        button = Gtk.Button(label=label)
        button.add_css_class("flat")
        button.set_tooltip_text(tooltip)
        button.connect("clicked", handler)
        return button

    def _on_zoom_in_clicked(self, _button: Gtk.Button) -> None:
        self._set_zoom_level(self._periodic_table.get_zoom_level() + 1)

    def _on_zoom_out_clicked(self, _button: Gtk.Button) -> None:
        self._set_zoom_level(self._periodic_table.get_zoom_level() - 1)

    def _set_zoom_level(self, level: int) -> None:
        """Zooms the table and remembers the level for the next run."""
        if self._periodic_table.set_zoom_level(level):
            self._settings.set_int(ZOOM, self._periodic_table.get_zoom_level())
        self._update_zoom_buttons()

    def _update_zoom_buttons(self) -> None:
        # The base size is the smallest, so zooming out stops there.
        self._zoom_in_button.set_sensitive(self._periodic_table.can_zoom_in())
        self._zoom_out_button.set_sensitive(self._periodic_table.can_zoom_out())

    def _build_filter_top_bar(self) -> Gtk.Widget:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row.add_css_class("filter-top-row")
        row.set_halign(Gtk.Align.CENTER)
        row.set_margin_top(6)
        row.set_margin_bottom(6)
        row.set_margin_start(12)
        row.set_margin_end(12)

        for group in FILTER_GROUPS:
            row.append(self._filter_buttons[group])

        separator = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
        separator.set_margin_top(6)
        separator.set_margin_bottom(6)
        row.append(separator)

        row.append(self._timeline_toggle_button)
        row.append(self._state_toggle_button)

        # Wrap the row in a ScrolledWindow so it doesn't block narrowing the window
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        scrolled.set_propagate_natural_width(False)
        scrolled.set_min_content_width(100)
        scrolled.set_child(row)

        container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        container.append(scrolled)
        container.append(self._timeline_container)
        container.append(self._state_container)
        return container

    def _install_keyboard_navigation(self) -> None:
        controller = Gtk.EventControllerKey.new()
        controller.connect("key-pressed", self._on_key_pressed)
        self.add_controller(controller)

    def _focus_needs_arrow_keys(self) -> bool:
        """True when the focused widget handles arrow keys itself.

        Text fields and sliders use the arrows for editing, so the table must
        leave those keys alone; everywhere else they move the cursor.
        """
        widget = self.get_focus()
        while widget is not None and widget is not self:
            if isinstance(widget, (Gtk.Editable, Gtk.Range)):
                return True
            widget = widget.get_parent()
        return False

    def _build_split_view(self) -> Gtk.Widget:
        if self._uses_overlay_split:
            split_view = Adw.OverlaySplitView()
            split_view.set_content(self._table_content)
            split_view.set_sidebar(self._sidebar)
            split_view.set_sidebar_position(Gtk.PackType.START)
            split_view.set_min_sidebar_width(self._SIDEBAR_MIN_WIDTH)
            split_view.set_max_sidebar_width(self._SIDEBAR_MAX_WIDTH)
            split_view.set_sidebar_width_fraction(self._SIDEBAR_WIDTH_FRACTION)
            split_view.set_collapsed(False)
            split_view.set_show_sidebar(self._is_sidebar_open)
            split_view.set_enable_hide_gesture(True)
            split_view.set_enable_show_gesture(True)
            return split_view

        fallback = Gtk.Paned.new(Gtk.Orientation.HORIZONTAL)
        fallback.set_start_child(self._table_content)
        fallback.set_end_child(self._sidebar)
        fallback.set_resize_start_child(True)
        fallback.set_shrink_start_child(False)
        fallback.set_resize_end_child(False)
        fallback.set_position(860)
        return fallback

    def _install_sidebar_breakpoint(self) -> None:
        if not hasattr(Adw, "Breakpoint") or not hasattr(Adw, "breakpoint_condition_parse"):
            return
        if not hasattr(self, "add_breakpoint"):
            return

        condition = Adw.breakpoint_condition_parse(
            f"max-width: {self._SIDEBAR_COLLAPSE_BREAKPOINT_SP}sp"
        )
        if condition is None:
            return

        breakpoint = Adw.Breakpoint.new(condition)
        breakpoint.add_setter(self._split_view, "collapsed", True)
        self.add_breakpoint(breakpoint)

    def _sync_sidebar_state(self) -> bool:
        if self._uses_overlay_split:
            self._split_view.set_show_sidebar(self._is_sidebar_open)
        else:
            self._sidebar.set_visible(self._is_sidebar_open)
        self._set_sidebar_toggle_active(self._is_sidebar_open)
        self._update_sidebar_toggle_tooltip()
        return False

    def _on_element_selected(self, _widget: PeriodicTableView, element: Element) -> None:
        self._sidebar.set_element(element)
        if self._auto_show_sidebar and not self._is_sidebar_open:
            self._is_sidebar_open = True
            self._sync_sidebar_state()

    def _on_category_selected(self, _widget: PeriodicTableView, category: str) -> None:
        self._sidebar.set_category(category)
        if self._auto_show_sidebar and not self._is_sidebar_open:
            self._is_sidebar_open = True
            self._sync_sidebar_state()

    def _on_element_activated(self, _widget: PeriodicTableView, element: Element) -> None:
        """A double click on a tile opens its electron shells."""
        if self._shells_dialog is not None:
            self._shells_dialog.close()
            self._shells_dialog = None

        dialog = present_electron_shells(element, self)
        dialog.connect("closed", self._on_shells_dialog_closed)
        self._shells_dialog = dialog

    def _on_shells_dialog_closed(self, _dialog: Adw.Dialog) -> None:
        self._shells_dialog = None

    def _on_sidebar_toggle_toggled(self, button: Gtk.ToggleButton) -> None:
        if self._syncing_sidebar_toggle:
            return
        self._is_sidebar_open = button.get_active()
        self._sync_sidebar_state()

    def _set_sidebar_toggle_active(self, active: bool) -> None:
        if self._sidebar_toggle_button.get_active() == active:
            return
        self._syncing_sidebar_toggle = True
        self._sidebar_toggle_button.set_active(active)
        self._syncing_sidebar_toggle = False

    def _update_sidebar_toggle_tooltip(self) -> None:
        if self._is_sidebar_open:
            self._sidebar_toggle_button.set_tooltip_text("Hide details sidebar")
        else:
            self._sidebar_toggle_button.set_tooltip_text("Show details sidebar")

    def _on_overlay_sidebar_visibility_changed(
        self,
        split_view: Adw.OverlaySplitView,
        _pspec: object,
    ) -> None:
        visible = split_view.get_show_sidebar()
        if visible == self._is_sidebar_open:
            return
        self._is_sidebar_open = visible
        self._set_sidebar_toggle_active(visible)
        self._update_sidebar_toggle_tooltip()

    def _on_element_previous(self, _sidebar: ElementSidebar) -> None:
        self._navigate_element(-1)

    def _on_element_next(self, _sidebar: ElementSidebar) -> None:
        self._navigate_element(1)

    def _navigate_element(self, delta: int) -> None:
        current_symbol = self._periodic_table.get_selected_symbol()
        if not current_symbol:
            return

        current_element = self._element_index.get(current_symbol)
        if not current_element:
            return

        # Atomic numbers are 1-based, list is 0-based but sorted by atomic number
        # element at index i has atomic number i+1
        current_index = current_element.atomic_number - 1
        num_elements = len(self._elements)

        # Build a list of indices to try, starting from next/prev and wrapping around
        # We need to find the first one that is selectable (not filtered out)
        
        for i in range(1, num_elements):
            # Calculate target index with wrapping
            target_index = (current_index + (delta * i)) % num_elements
            target_element = self._elements[target_index]
            
            if self._periodic_table.activate_symbol(target_element.symbol, focus=False):
                break

    def _on_search_changed(self, entry: Gtk.SearchEntry) -> None:
        self._select_search_query(entry.get_text())
        if self._search_results:
            self._preview_search_result(self._search_results[0])

    def _on_search_activate(self, entry: Gtk.SearchEntry) -> None:
        self._select_search_query(entry.get_text())
        if not self._search_results:
            self._search_popover.popdown()
            return

        target_index = min(self._search_cycle_index, len(self._search_results) - 1)
        self._activate_search_result(self._search_results[target_index])
        if len(self._search_results) > 1:
            self._search_cycle_index = (target_index + 1) % len(self._search_results)
        self._search_popover.popdown()

    def _select_search_query(self, text: str) -> None:
        query = normalize_query(text)
        if query == self._search_query:
            return
        self._search_query = query
        self._search_cycle_index = 0
        self._search_results = tuple(
            search(
                query,
                self._elements,
                self._search_categories,
                is_selectable=self._periodic_table.is_symbol_selectable,
            )
        )
        self._report_search_results()

    def _report_search_results(self) -> None:
        count = len(self._search_results)
        if not self._search_query:
            text = _("Type a name, symbol or atomic number")
        elif count == 0:
            text = _("No matching elements")
        elif count == 1:
            text = _("1 result · press Enter to select")
        else:
            text = _("{count} results · press Enter to cycle").format(count=count)
        self._search_status_label.set_label(text)

    def _preview_search_result(self, result: SearchResult) -> None:
        if result.element is not None:
            self._periodic_table.select_symbol(result.element.symbol)
        elif result.category is not None and self._is_sidebar_open:
            self._sidebar.set_category(result.category)

    def _activate_search_result(self, result: SearchResult) -> None:
        if result.element is not None:
            self._periodic_table.activate_symbol(result.element.symbol, focus=True)
            return
        if result.category is not None:
            self._sidebar.set_category(result.category)
            self._is_sidebar_open = True
            self._sync_sidebar_state()

    def _on_key_pressed(
        self,
        _controller: Gtk.EventControllerKey,
        keyval: int,
        _keycode: int,
        state: Gdk.ModifierType,
    ) -> bool:
        if (state & Gdk.ModifierType.CONTROL_MASK) and keyval in (
            Gdk.KEY_f,
            Gdk.KEY_F,
            Gdk.KEY_k,
            Gdk.KEY_K,
        ):
            self._focus_search_entry()
            return True

        if keyval == Gdk.KEY_F9:
            self._is_sidebar_open = not self._is_sidebar_open
            self._sync_sidebar_state()
            return True

        if self._search_entry.has_focus():
            if keyval == Gdk.KEY_Escape:
                if self._search_entry.get_text():
                    self._search_entry.set_text("")
                else:
                    self._search_popover.popdown()
                return True
            return False

        direction_by_key = {
            Gdk.KEY_Left: "left",
            Gdk.KEY_KP_Left: "left",
            Gdk.KEY_Right: "right",
            Gdk.KEY_KP_Right: "right",
            Gdk.KEY_Up: "up",
            Gdk.KEY_KP_Up: "up",
            Gdk.KEY_Down: "down",
            Gdk.KEY_KP_Down: "down",
        }
        direction = direction_by_key.get(keyval)
        if direction is not None:
            if self._focus_needs_arrow_keys():
                return False
            return self._periodic_table.navigate_selection(direction)

        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space):
            if self._focus_needs_arrow_keys():
                return False
            return self._periodic_table.activate_selected()

        return False

    def _focus_search_entry(self) -> None:
        # The search popover is anchored to a button inside the sidebar, so the
        # sidebar has to be on screen before the popover can be shown.
        if not self._is_sidebar_open:
            self._is_sidebar_open = True
            self._sync_sidebar_state()
        self._report_search_results()
        self._search_popover.popup()
        self._search_entry.grab_focus()
        self._search_entry.select_region(0, -1)

    def _on_search_button_clicked(self, _button: Gtk.Button) -> None:
        self._focus_search_entry()

    def _on_filter_applied(
        self,
        _action: Gio.SimpleAction,
        value: GLib.Variant | None,
        group: str,
    ) -> None:
        if value is None:
            return
        self._set_selection(self._selection.with_key(group, value.get_string()))

    def _on_filter_cleared(
        self,
        _action: Gio.SimpleAction,
        _value: GLib.Variant | None,
        group: str,
    ) -> None:
        self._set_selection(self._selection.with_key(group, None))

    def _on_filter_button_clicked(self, _button: Adw.SplitButton, group: str) -> None:
        self._set_selection(self._selection.with_key(group, None))

    def _set_selection(self, selection: FilterSelection) -> None:
        self._selection = selection
        self._periodic_table.apply_filter(selection.symbols())
        self._periodic_table.apply_classification_focus(selection.focus_category())
        self._update_filter_ui()

    def _update_filter_ui(self) -> None:
        for group in FILTER_GROUPS:
            button = self._filter_buttons[group]
            label = self._catalog.label_for(group, self._selection.key_for(group))
            if label is None:
                button.set_tooltip_text(FilterCatalog.idle_tooltip(group))
                button.remove_css_class("active-filter")
            else:
                button.set_tooltip_text(FilterCatalog.active_tooltip(group, label))
                button.add_css_class("active-filter")
        self._sidebar.set_active_filters(self._selection.describe(self._catalog))

    def _on_settings_changed(self, settings: SettingsType, key: str) -> None:
        if key == SHOW_LEGEND:
            self._periodic_table.set_legend_visible(settings.get_boolean(key))
        elif key == AUTO_SHOW_SIDEBAR:
            self._auto_show_sidebar = settings.get_boolean(key)

    def _on_timeline_toggled(self, button: Gtk.ToggleButton) -> None:
        is_active = button.get_active()

        if is_active and self._state_toggle_button.get_active():
            self._state_toggle_button.set_active(False)

        if is_active:
            button.add_css_class("suggested-action")
        else:
            button.remove_css_class("suggested-action")

        self._timeline_container.set_visible(is_active)
        self._set_timeline(int(self._timeline_slider.get_value()) if is_active else None)

    def _on_timeline_slider_changed(self, slider: Gtk.Scale) -> None:
        if not self._timeline_toggle_button.get_active():
            return
        self._set_timeline(int(slider.get_value()))

    def _set_timeline(self, year: int | None) -> None:
        self._selection = self._selection.with_timeline(year)
        self._periodic_table.apply_timeline_filter(year)
        self._sidebar.set_active_filters(self._selection.describe(self._catalog))

    def _on_state_toggled(self, button: Gtk.ToggleButton) -> None:
        is_active = button.get_active()

        if is_active and self._timeline_toggle_button.get_active():
            self._timeline_toggle_button.set_active(False)

        if is_active:
            button.add_css_class("suggested-action")
        else:
            button.remove_css_class("suggested-action")

        self._state_container.set_visible(is_active)
        self._set_temperature(self._state_slider.get_value() if is_active else None)

    def _on_state_slider_changed(self, slider: Gtk.Scale) -> None:
        if not self._state_toggle_button.get_active():
            return
        self._set_temperature(slider.get_value())

    def _set_temperature(self, kelvin: float | None) -> None:
        self._selection = self._selection.with_temperature(kelvin)
        self._periodic_table.apply_temperature_filter(kelvin)
        self._sidebar.set_active_filters(self._selection.describe(self._catalog))

    def _on_window_scroll(self, _controller: Gtk.EventControllerScroll, dx: float, dy: float) -> bool:
        handled = False

        if abs(dx) > 0.0:
            h_adj = self._periodic_table.get_hadjustment()
            h_max = max(0.0, h_adj.get_upper() - h_adj.get_page_size())
            if h_max > 0.0:
                step = max(h_adj.get_step_increment(), self._SCROLL_STEP)
                target = min(max(h_adj.get_value() + dx * step, 0.0), h_max)
                if abs(target - h_adj.get_value()) >= 0.1:
                    h_adj.set_value(target)
                    handled = True

        if abs(dy) > 0.0 and self._is_sidebar_visible() and not self._table_can_scroll_vertically():
            adjustment = self._sidebar.get_vadjustment()
            max_value = max(0.0, adjustment.get_upper() - adjustment.get_page_size())
            if max_value > 0.0:
                delta = dy * max(adjustment.get_step_increment(), self._SCROLL_STEP)
                target_value = min(max(adjustment.get_value() + delta, 0.0), max_value)
                if abs(target_value - adjustment.get_value()) >= 0.1:
                    adjustment.set_value(target_value)
                    handled = True

        return handled

    def _is_sidebar_visible(self) -> bool:
        if self._uses_overlay_split:
            return self._split_view.get_show_sidebar()
        return self._sidebar.get_visible()

    def _table_can_scroll_vertically(self) -> bool:
        adjustment = self._periodic_table.get_vadjustment()
        return (adjustment.get_upper() - adjustment.get_page_size()) > 1.0
