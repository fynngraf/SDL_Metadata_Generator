"""
file_type_lookup.py

Determines the "file_type" using two tables in templates/. SDL accepts
exactly these values (checked by import tests on 28.11.2026):

    input            - shown in SDL as "Input"
    output           - "Output"
    product          - "Data product" (NOT "data_product": SDL rejects it)
    input_parameter  - "Input parameter"

Lookup order:

1. file_type_path_map.json (path keywords): checked first. If a keyword
   (e.g. "output") starts one of the words of a folder name between the
   experiment folder and the file, the corresponding file_type is used
   directly (e.g. "J1/output_scen4/..." -> "output").
2. file_type_map.json (extensions): used if no path keyword matched.

Exception: an extension entry can be marked with "override_path": true -
then the extension's file_type always wins, even over a path keyword.
Useful when a file type (e.g. .csv -> product) must never be reclassified
just because it sits in a folder named "output" or "input".

The tables are only read, never written: new entries are added by hand
and committed. A file that matches neither table gets the fallback
"output", and its extension is counted, so that the caller can report all
unknown extensions once at the end. The run never stops to ask questions
- also not in a batch job without a terminal.
"""

import json
import logging
import re
from collections import Counter
from pathlib import Path

DEFAULT_MAP_FILE = "file_type_map.json"
DEFAULT_PATH_MAP_FILE = "file_type_path_map.json"

# file_type for files that match neither table
FALLBACK_TYPE = "output"

# folder names are split into words at "/", "_", "-", "." and spaces
FOLDER_WORD_PATTERN = re.compile(r"[/_.\s-]+")

logger = logging.getLogger(__name__)


def _load_table(map_file: str, description: str) -> dict:
    path = Path(map_file)
    if not path.exists():
        raise FileNotFoundError(f"{description} table not found: {path}")
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_type_map(map_file: str) -> dict:
    return _load_table(map_file, "File type")


def load_path_type_map(map_file: str) -> dict:
    return _load_table(map_file, "File type path keyword")


def _normalize_type_entry(entry) -> tuple[str, bool]:
    """
    Normalizes a file_type_map entry into (type_value, override_path).
    Accepts both the short form (plain string, override_path=False) and
    the long form ({"type": ..., "override_path": true/false}).
    """
    if isinstance(entry, dict):
        return entry.get("type", ""), bool(entry.get("override_path", False))
    return entry, False


def get_file_type_by_path(item_path: str, path_type_map: dict) -> str | None:
    """
    Checks whether a keyword from path_type_map starts one of the words in
    item_path (case-insensitive). Returns the first matching file_type, or
    None if no keyword matches.

    item_path must be the FOLDER path RELATIVE to the experiment folder
    (e.g. "J1/output_scen4"), never the absolute path and never including
    the file name - otherwise parent folders outside the experiment (e.g.
    ".../output_tests/...") or the file name itself would match.

    Folder names are split into words at "/", "_", "-", "." and spaces, and
    a keyword matches a word that STARTS with it:
      "output" matches "output", "outputs", "output_scen4", "normal_output"
      "fault"  does NOT match "default_setup" (no word starts with "fault")

    Note: if multiple keywords match, the one that comes first when
    iterating the dictionary wins - keep the path-keyword dictionary free
    of ambiguous/overlapping keywords to avoid relying on this order.
    """
    words = [word for word in FOLDER_WORD_PATTERN.split(item_path.lower()) if word]
    for keyword, file_type in path_type_map.items():
        if any(word.startswith(keyword.lower()) for word in words):
            return file_type
    return None


def get_file_type(
    file_name: str,
    item_path: str,
    type_map: dict,
    path_type_map: dict,
    unknown_extensions: Counter | None = None,
) -> str:
    """
    Returns the file_type for a file, checked in this order:

    0. file_type_map, but ONLY if that extension is marked with
       "override_path": true - in that case it wins immediately, even
       over a matching path keyword.
    1. Path keywords: e.g. "output" at the start of a word in the file's
       folder path inside the experiment -> "output" (see
       get_file_type_by_path for what item_path must contain).
    2. file_type_map (normal, non-override case): e.g. ".par" -> "input".
    3. Fallback FALLBACK_TYPE ("output"); the extension is counted in
       unknown_extensions (if given; "" = no extension).
    """
    # the part after the last dot; "" for a file without a dot
    extension = Path(file_name).suffix.lower().lstrip(".")

    # 0. Extension override - checked first, on purpose, before the path.
    # Logged at debug level (--debug) so it's traceable which rule
    # decided the file_type.
    if extension in type_map:
        ext_value, ext_override = _normalize_type_entry(type_map[extension])
        if ext_override:
            logger.debug(f"'.{extension}' has override_path=true -> using '{ext_value}' (ignoring path)")
            return ext_value

    # 1. Path keywords
    path_match = get_file_type_by_path(item_path, path_type_map)
    if path_match is not None:
        return path_match

    # 2. Extension table (normal case)
    if extension in type_map:
        ext_value, _ = _normalize_type_entry(type_map[extension])
        return ext_value

    # 3. Not found anywhere -> fallback, reported by the caller
    if unknown_extensions is not None:
        unknown_extensions[extension] += 1
    return FALLBACK_TYPE
