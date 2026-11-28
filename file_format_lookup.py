"""
file_format_lookup.py

Determines the "file_format" (e.g. HDF5, XDMF, YAML) of a file from its
extension, using the table templates/file_format_map.json.

The table is only read, never written: new extensions are added by hand
and committed. An extension that is missing from the table gets a fallback
value (the extension in capital letters) and is counted, so that the
caller can report all unknown extensions once at the end. The run never
stops to ask questions - also not in a batch job without a terminal.
"""

import json
from collections import Counter
from pathlib import Path

DEFAULT_MAP_FILE = "file_format_map.json"


def load_format_map(map_file: str) -> dict:
    path = Path(map_file)
    if not path.exists():
        raise FileNotFoundError(f"File format table not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def get_file_format(file_name: str, format_map: dict, unknown_extensions: Counter | None = None) -> str:
    """
    Returns the file_format for a file based on its extension.

    If the extension is not in format_map, the extension in capital
    letters is returned as a fallback (e.g. "zip" -> "ZIP"), and the
    extension is counted in unknown_extensions (if given).
    """
    extension = file_name.split(".")[-1].lower()

    if extension in format_map:
        return format_map[extension]

    if unknown_extensions is not None:
        unknown_extensions[extension] += 1
    return extension.upper()
