<p align="center">
  <img src="data/icons/hicolor/scalable/apps/io.github.Nsider99.Elements.svg" width="128" height="128" alt="Elements icon">
</p>

<h1 align="center">Elements</h1>

<p align="left">
  A periodic table browser for GNOME. It presents all 118 known chemical elements
  in the familiar layout and lets you explore their properties.
</p>

![The periodic table with the detail sidebar](data/screenshots/frontpage-1.png)

## Features

- Filter by property group, classification and share of Earth's core
- Discovery timeline slider that reveals discovered elements year by year
- State-of-aggregation slider showing solid, liquid and gas phases at any temperature
- Detail sidebar with atomic mass, density, melting and boiling points, half-life,
  discovery year and discoverer.
- Fast search over element names, symbols, atomic numbers and classifications
- Keyboard navigation across the table.
- Dark and light colour theme.

## Install

### Flatpak bundle

Every tagged release publishes a self-contained `.flatpak` on the
[releases page](https://github.com/Nsider99/elements/releases):

```sh
flatpak install --user ./elements-0.1.0.flatpak
flatpak run io.github.Nsider99.Elements
```

The bundle ships only the app: Python, GTK 4 and libadwaita come from the GNOME
runtime it depends on, which Flatpak fetches from Flathub during installation.
Elements itself is not published to Flathub. Remove it again with
`flatpak uninstall io.github.Nsider99.Elements`.

### From source

Requires Python 3, GTK 4, libadwaita ≥ 1.5 and meson — that means Fedora 40+,
Arch or Debian 13+.

```sh
meson setup build --prefix="$HOME/.local"
meson compile -C build
meson install -C build
```

Then start it with `elements`. `ninja -C build uninstall` removes it again.

## Screenshots

| Light | Dark |
| --- | --- |
| ![Detail sidebar for oxygen](data/screenshots/table-sidebar-light.png) | ![Detail sidebar in the dark style](data/screenshots/table-sidebar-dark.png) |
| ![State of aggregation at 1609 °C](data/screenshots/state-of-aggregation-light.png) | ![State of aggregation in the dark style](data/screenshots/state-of-aggregation-dark.png) |
| ![Electron shells of rubidium](data/screenshots/electron-shell-light.png) | ![Electron shells in the dark style](data/screenshots/electron-shell-dark.png) |

## License

GPL-3.0-or-later, see `COPYING`.
