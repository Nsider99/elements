# Elements

A periodic table browser for GNOME. It presents all 118 known chemical elements
in the familiar layout and lets you explore their properties without leaving the
table.

## Features

- Filter by property group, classification and share of Earth's core
- Discovery timeline slider that reveals elements year by year
- State-of-aggregation slider showing solid, liquid and gas phases at any temperature
- Detail sidebar with atomic mass, density, melting and boiling points, half-life,
  discovery year and discoverer — a blank value says why it is blank
- Fast search over element names, symbols, atomic numbers and classifications
- Keyboard navigation across the table and several colour schemes

## Screenshots

![The periodic table with the detail sidebar](data/screenshots/frontpage-1.png)

| Light | Dark |
| --- | --- |
| ![Detail sidebar for oxygen](data/screenshots/table-sidebar-light.png) | ![Detail sidebar in the dark style](data/screenshots/table-sidebar-dark.png) |
| ![State of aggregation at 1609 °C](data/screenshots/state-of-aggregation-light.png) | ![State of aggregation in the dark style](data/screenshots/state-of-aggregation-dark.png) |
| ![Electron shells of rubidium](data/screenshots/electron-shell-light.png) | ![Electron shells in the dark style](data/screenshots/electron-shell-dark.png) |

## Building

Requires GTK 4, libadwaita, PyGObject and meson:

```sh
meson setup build --prefix="$HOME/.local"
meson compile -C build
meson install -C build
```

Then start it with `elements`. To remove it again:

```sh
ninja -C build uninstall
```

## Tests

The pure parts — cursor movement, filter state, colour bucketing, electron
shells and the missing-value reasons — run without a display:

```sh
python3 -m unittest discover -s tests -t tests
```

The desktop file, GSettings schema and AppStream metainfo are validated by the
build:

```sh
meson test -C build
```

## License

GPL-3.0-or-later, see `COPYING`.
