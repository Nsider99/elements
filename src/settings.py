"""Application preferences, backed by GSettings.

The compiled schema is only available once Elements is installed (or when the
build directory is added to ``GSETTINGS_SCHEMA_DIR``). Running from a build
tree, or against an older schema, therefore falls back to an in-memory store
that behaves like ``Gio.Settings`` for the keys this module defines.
"""

from __future__ import annotations

from typing import Union

from gi.repository import Gio, GObject

SCHEMA_ID = "io.github.Nsider99.Elements"

#: Preference keys and their defaults; keep in sync with
#: ``data/io.github.Nsider99.Elements.gschema.xml``.
SHOW_LEGEND = "show-legend"
AUTO_SHOW_SIDEBAR = "auto-show-sidebar"
COLOR_SCHEME = "color-scheme"
ZOOM = "zoom"

#: Values accepted by the ``color-scheme`` key, in preference-dialog order.
COLOR_SCHEME_SYSTEM = "system"
COLOR_SCHEME_LIGHT = "light"
COLOR_SCHEME_DARK = "dark"
COLOR_SCHEME_VALUES = (COLOR_SCHEME_SYSTEM, COLOR_SCHEME_LIGHT, COLOR_SCHEME_DARK)

_DEFAULTS: dict[str, object] = {
    SHOW_LEGEND: True,
    AUTO_SHOW_SIDEBAR: True,
    COLOR_SCHEME: COLOR_SCHEME_SYSTEM,
    ZOOM: 0,
}


class MemorySettings(GObject.Object):
    """In-memory settings used when the compiled schema is unavailable."""

    __gsignals__ = {
        "changed": (GObject.SignalFlags.RUN_FIRST, None, (str,)),
    }

    def __init__(self) -> None:
        super().__init__()
        self._values = dict(_DEFAULTS)

    def get_boolean(self, key: str) -> bool:
        return bool(self._values.get(key, False))

    def set_boolean(self, key: str, value: bool) -> None:
        self._set(key, bool(value))

    def get_string(self, key: str) -> str:
        return str(self._values.get(key, ""))

    def set_string(self, key: str, value: str) -> None:
        self._set(key, str(value))

    def get_int(self, key: str) -> int:
        return int(self._values.get(key, 0))

    def set_int(self, key: str, value: int) -> None:
        self._set(key, int(value))

    def _set(self, key: str, value: object) -> None:
        if self._values.get(key) == value:
            return
        self._values[key] = value
        self.emit("changed", key)

    def bind(self, key: str, target: GObject.Object, prop: str, flags: int = 0) -> None:
        """Two-way binds a boolean property, like ``Gio.Settings.bind``."""
        target.set_property(prop, self.get_boolean(key))

        def _on_notify(obj: GObject.Object, _pspec: GObject.ParamSpec) -> None:
            self.set_boolean(key, obj.get_property(prop))

        target.connect(f"notify::{prop}", _on_notify)


SettingsType = Union[Gio.Settings, MemorySettings]

_settings: SettingsType | None = None


def get_settings() -> SettingsType:
    """Returns the application settings, real or in-memory.

    The instance is cached so the window and the preferences dialog always
    observe the same object, exactly like a shared ``Gio.Settings``.
    """
    global _settings
    if _settings is not None:
        return _settings

    source = Gio.SettingsSchemaSource.get_default()
    schema = source.lookup(SCHEMA_ID, True) if source is not None else None
    if schema is None or not all(schema.has_key(key) for key in _DEFAULTS):
        _settings = MemorySettings()
    else:
        _settings = Gio.Settings.new_full(schema, None, None)
    return _settings
