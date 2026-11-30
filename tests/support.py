"""Imports the application package straight from ``src``, without installing it.

meson installs the sources as ``elements/``; in the checkout they live in
``src/``, so the tests load them through an explicit spec instead of guessing
at ``sys.path`` entries.
"""

from __future__ import annotations

import importlib.util
import pathlib
import sys

SRC = pathlib.Path(__file__).resolve().parents[1] / "src"


def install() -> None:
    if "elements" in sys.modules:
        return
    spec = importlib.util.spec_from_file_location(
        "elements",
        SRC / "__init__.py",
        submodule_search_locations=[str(SRC)],
    )
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load the elements package from {SRC}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["elements"] = module
    spec.loader.exec_module(module)
