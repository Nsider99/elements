<p align="center">
  <img src="data/icons/hicolor/scalable/apps/io.github.Nsider99.Elements.svg" width="128" height="128" alt="Elements icon">
</p>

<h1 align="center">Elements</h1>

<p align="center">
  A periodic table browser for GNOME. It presents all 118 known chemical elements
  in the familiar layout and lets you explore their properties without leaving the
  table.
</p>

![The periodic table with the detail sidebar](data/screenshots/frontpage-1.png)

## Features

- Filter by property group, classification and share of Earth's core
- Discovery timeline slider that reveals elements year by year
- State-of-aggregation slider showing solid, liquid and gas phases at any temperature
- Detail sidebar with atomic mass, density, melting and boiling points, half-life,
  discovery year and discoverer — a blank value says why it is blank
- Fast search over element names, symbols, atomic numbers and classifications
- Keyboard navigation across the table and several colour schemes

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

## Building the Flatpak bundle

Run these from the root of a clone of this repository — the manifest path is
relative:

```sh
flatpak install flathub org.gnome.Sdk//51 org.gnome.Platform//51
flatpak-builder --user --force-clean --default-branch=stable \
  --install-deps-from=flathub --state-dir=.flatpak-builder \
  --repo=.flatpak-builder/repo .flatpak-builder/build io.github.Nsider99.Elements.json
flatpak build-bundle --runtime-repo=https://flathub.org/repo/flathub.flatpakrepo \
  .flatpak-builder/repo elements-0.1.0.flatpak io.github.Nsider99.Elements stable
flatpak install --user ./elements-0.1.0.flatpak
```

The manifest builds the `v0.1.0` tag of this repository, so tag and push the release
commit before building. The explicit `--default-branch=stable` keeps the ref matching
the released one; otherwise the build lands on a branch named after the app ID.

`--repo` is what creates the ostree repository that `flatpak build-bundle` reads.
`.flatpak-builder/` also keeps a cached checkout of the git source, so after moving a
tag, delete that directory — otherwise the new tag is ignored and the old commit is
rebuilt.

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
