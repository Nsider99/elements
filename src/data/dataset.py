"""Access to the bundled ``chemistry.json`` dataset.

One loader for the whole package: ``elements.py``, ``facts.py`` and
``filters.py`` all read the same parsed records, so the file is parsed once and
never duplicated in Python.
"""

from __future__ import annotations

import json
from functools import lru_cache
from importlib import resources
from typing import Any, Mapping

#: Data file shipped inside the ``elements.data`` package.
DATA_FILE = "chemistry.json"


@lru_cache(maxsize=1)
def get_records() -> Mapping[str, Mapping[str, Any]]:
    """Returns the raw record of every element, keyed by symbol."""
    data_file = resources.files("elements.data").joinpath(DATA_FILE)
    with data_file.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    return payload["elements"]
