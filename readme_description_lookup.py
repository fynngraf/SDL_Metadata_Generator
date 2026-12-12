"""
readme_description_lookup.py

Reads the single ```yaml block of an experiment's README.md. That block is
the only source of the experiment's metadata (name, description, author,
version and any other field, which is passed through into metadata.json)
and of the descriptions of its simulations and datasets:

    simulations:
      "<folder pattern>": "<description>"
    datasets:
      "<file pattern>": "<description>"
      "<folder pattern>/<file pattern>": "<description>"
    file_types:
      "<file pattern>": "<input | output | product | input_parameter>"
      "<folder pattern>/<file pattern>": "<...>"

"file_types" is required and uses the same patterns and rule as
"datasets". Every dataset must match a pattern there, otherwise the run
stops and lists the datasets without a file type. "*" alone is allowed as
a visible default for everything else.

Patterns
- "*" is the only wildcard (any characters, also none); everything else is
  taken literally. Upper/lower case does not matter.
- "simulations": matched against the name of a top-level folder.
- "datasets": matched against the file name, in any folder depth. With
  "<folder pattern>/" in front, the folder directly above the file must
  match as well - only that one folder, no longer paths. Such a pattern
  never matches files directly in the experiment folder.
- A file pattern starting with "." and without "*" is short for "*<ext>":
  ".h5" = "*.h5", ".tar.gz" = "*.tar.gz".

Which description wins
If several patterns match, the most precise one wins: the one with the
most fixed characters ("*" and "/" not counted). On a tie the one listed
first wins. If no pattern matches: "Description of <name>".
    ".h5"                 3 fixed characters
    "output/*"            6
    "*_cell.h5"           8
    "*-surface_cell.h5"  16  -> wins for "run-surface_cell.h5" in "output/"

Placeholders in a description
- "{simulation}": the top-level folder the file is in (for files directly
  in the experiment folder: the experiment folder's name)
- "{parent}": the folder directly above the file (for files directly in
  the experiment folder: the experiment folder's name)
For a simulation both are its own name. Other text in {} stays as it is.

YAML: patterns starting with "*" must be quoted ("*-fault.xdmf"), otherwise
YAML reads them as an alias. Descriptions starting with "{" must be quoted
as well.

Older READMEs ("extensions", "folders", "folders_fallback",
"filename_keywords", "priority", "{folder}") stop the run with a hint how
to convert them - see README_extended.md.
"""

import logging
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

logger = logging.getLogger(__name__)

YAML_BLOCK_PATTERN = re.compile(r"```yaml\s*\n(.*?)```", re.DOTALL)

# Keys with dedicated handling - excluded from extract_meta()'s generic
# pass-through so they don't end up in metadata.json as raw fields.
# "coverage" is handled by coverage_lookup.py.
DESCRIPTION_KEYS = {"simulations", "datasets", "file_types", "coverage"}

# sections of older README versions, and how to convert them
OLD_SECTIONS = {
    "extensions": 'rename it to "datasets:" (the patterns stay valid)',
    "folders": 'move top-level folders to "simulations:", other folders to "datasets:" as "<folder>/*"',
    "folders_fallback": 'move its folders to "datasets:" as "<folder>/*"',
    "filename_keywords": 'write the keywords as patterns under "datasets:", e.g. "*-surface.xdmf"',
}

QUOTE_HINT = 'patterns starting with "*" must be quoted, e.g. "*-fault.xdmf"'

# the file types SDL accepts, exactly as they must appear in metadata.json
# (shown in SDL as Input, Output, Data product, Input parameter)
FILE_TYPES = ("input", "output", "product", "input_parameter")


@dataclass(frozen=True)
class Pattern:
    """One compiled "pattern": "description" entry of "simulations"/"datasets"."""
    key: str                    # as written in the README, for the log
    description: str            # the description, or the file type in "file_types"
    name: re.Pattern            # file name (datasets) or folder name (simulations)
    folder: re.Pattern | None   # folder directly above the file, if given
    precision: int              # fixed characters - the most precise match wins


def load_readme_yaml(readme_path: str) -> dict:
    """
    Reads the README file at readme_path and returns the parsed content of
    its first fenced ```yaml ... ``` block (raw dict, meta fields and
    description keys mixed together). Raises FileNotFoundError / ValueError
    if the README, the yaml block, or the parsed content is invalid - the
    README is the only source of experiment metadata, so there is no
    generic fallback to silently continue with.
    """
    path = Path(readme_path)
    if not path.exists():
        raise FileNotFoundError(f"README not found: {readme_path}")

    text = path.read_text(encoding="utf-8")
    match = YAML_BLOCK_PATTERN.search(text)
    if not match:
        raise ValueError(f"No ```yaml block found in {readme_path}")

    block = match.group(1)
    try:
        data = yaml.safe_load(block) or {}
    except yaml.YAMLError as error:
        # line number of the yaml block's first line inside the README
        first_line = text.count("\n", 0, match.start(1)) + 1
        raise ValueError(_yaml_error_message(error, block, readme_path, first_line)) from error

    if not isinstance(data, dict):
        raise ValueError(
            f"yaml block in {readme_path} did not parse into a mapping "
            f"(got {type(data).__name__})"
        )

    return data


def _yaml_error_message(error: yaml.YAMLError, block: str, readme_path: str, first_line: int) -> str:
    """
    One readable line for a yaml error, with the line number in the README
    and - for an unquoted pattern starting with "*" - a hint to quote it.
    """
    problem = getattr(error, "problem", None) or "invalid yaml"
    mark = getattr(error, "problem_mark", None)
    if mark is None:
        return f"Could not parse yaml block in {readme_path}: {problem}"

    message = f"Could not parse yaml block in {readme_path}, line {first_line + mark.line}: {problem}"
    lines = block.splitlines()
    if mark.line < len(lines) and lines[mark.line].lstrip().startswith("*"):
        message += f" - {QUOTE_HINT}"
    return message


def extract_meta(data: dict) -> dict:
    """Everything in the yaml block except the reserved description keys is experiment metadata."""
    return {k: v for k, v in data.items() if k not in DESCRIPTION_KEYS}


def extract_descriptions(data: dict) -> dict:
    """
    Checks the "simulations" and "datasets" sections and compiles their
    patterns once per run. Raises ValueError for sections or values of
    older README versions, with a hint how to convert them.
    """
    old_sections = [key for key in OLD_SECTIONS if key in data]
    if old_sections:
        hints = "; ".join(f'"{key}:" - {OLD_SECTIONS[key]}' for key in old_sections)
        raise ValueError(f"README uses description sections that no longer exist: {hints} (see README_extended.md)")

    return {
        "simulations": _compile_section(data, "simulations", for_datasets=False),
        "datasets": _compile_section(data, "datasets", for_datasets=True),
    }


def extract_file_types(data: dict) -> list[Pattern]:
    """
    Checks the "file_types" section and compiles its patterns once per run.
    It is required: there is no file type table and no default in the code,
    every dataset must get its file type from the README.
    """
    if data.get("file_types") is None:
        raise ValueError(
            'README.md has no "file_types:" section - every dataset needs a file type '
            "from the README (see README_extended.md)"
        )
    return _compile_section(data, "file_types", for_datasets=True, check_value=_check_file_type)


def _check_description(where: str, description) -> None:
    if not isinstance(description, str):
        hint = ' - "priority" no longer exists, the most precise pattern wins' if isinstance(description, dict) else ""
        raise ValueError(f"The description for {where} must be a text{hint}")
    if "{folder}" in description:
        raise ValueError(f'"{{folder}}" in the description for {where} was renamed to "{{simulation}}"')


def _check_file_type(where: str, file_type) -> None:
    if file_type not in FILE_TYPES:
        raise ValueError(f'File type "{file_type}" for {where} is not allowed - use one of: {", ".join(FILE_TYPES)}')


def _compile_section(data: dict, section: str, for_datasets: bool, check_value=_check_description) -> list[Pattern]:
    entries = data.get(section) or {}
    if not isinstance(entries, dict):
        raise ValueError(f'"{section}:" must contain "pattern": "value" entries')
    return [_compile_pattern(section, str(key).strip(), value, for_datasets, check_value) for key, value in entries.items()]


def _compile_pattern(section: str, key: str, value, for_datasets: bool, check_value) -> Pattern:
    where = f'"{key}" in "{section}:"'
    check_value(where, value)

    parts = key.split("/")
    if not for_datasets and len(parts) > 1:
        raise ValueError(f'Pattern {where} must not contain "/" - simulations are top-level folder names')
    if len(parts) > 2:
        raise ValueError(
            f'Pattern {where} has more than one "/" - only the folder directly above the file can be given, no paths'
        )
    if not all(parts):
        raise ValueError(f"Pattern {where} has an empty folder or file name")

    folder_pattern, name_pattern = parts if len(parts) == 2 else (None, parts[0])
    if for_datasets and name_pattern.startswith(".") and "*" not in name_pattern:
        name_pattern = "*" + name_pattern  # ".h5" is short for "*.h5"

    return Pattern(
        key=key,
        description=value,
        name=_wildcard_regex(name_pattern),
        folder=_wildcard_regex(folder_pattern) if folder_pattern else None,
        precision=len(name_pattern.replace("*", "")) + len((folder_pattern or "").replace("*", "")),
    )


def _wildcard_regex(pattern: str) -> re.Pattern:
    """"*" = any characters (also none), everything else literally, case ignored."""
    return re.compile(re.escape(pattern).replace(r"\*", ".*"), re.IGNORECASE | re.DOTALL)


def _most_precise(patterns: list[Pattern], name: str, parent_folder: str | None = None) -> Pattern | None:
    """The most precise matching pattern; on a tie the one listed first."""
    best = None
    for pattern in patterns:
        if not pattern.name.fullmatch(name):
            continue
        if pattern.folder is not None and (parent_folder is None or not pattern.folder.fullmatch(parent_folder)):
            continue
        if best is None or pattern.precision > best.precision:
            best = pattern
    return best


def _apply_placeholders(text: str, simulation_name: str, parent_name: str) -> str:
    return text.replace("{simulation}", simulation_name).replace("{parent}", parent_name)


def get_simulation_description(descriptions: dict, folder_name: str) -> str:
    """Description for a top-level folder itself (e.g. "J1" as a simulation)."""
    match = _most_precise(descriptions["simulations"], folder_name)
    if match is None:
        logger.debug(f'simulation "{folder_name}": no pattern matches')
        return f"Description of {folder_name}"
    logger.debug(f'simulation "{folder_name}": pattern "{match.key}"')
    return _apply_placeholders(match.description, folder_name, folder_name)


def get_dataset_description(
    descriptions: dict,
    file_name: str,
    parent_folder: str | None,
    simulation_name: str,
    parent_name: str,
) -> str:
    """
    Description for a file (dataset).
    file_name        e.g. "run-fault.xdmf"
    parent_folder    folder directly above the file (e.g. "output"); None for
                     files directly in the experiment folder
    simulation_name  value for "{simulation}"
    parent_name      value for "{parent}"
    """
    match = _most_precise(descriptions["datasets"], file_name, parent_folder)
    shown = f"{parent_folder}/{file_name}" if parent_folder else file_name
    if match is None:
        logger.debug(f'dataset "{shown}": no pattern matches')
        return f"Description of {file_name}"
    logger.debug(f'dataset "{shown}": pattern "{match.key}"')
    return _apply_placeholders(match.description, simulation_name, parent_name)


def get_file_type(file_types: list[Pattern], file_name: str, parent_folder: str | None) -> str | None:
    """
    File type for a file from the README's "file_types" section (same
    patterns and rule as "datasets"); None if no pattern matches - the
    caller collects those and stops the run.
    """
    match = _most_precise(file_types, file_name, parent_folder)
    shown = f"{parent_folder}/{file_name}" if parent_folder else file_name
    if match is None:
        logger.debug(f'file type for "{shown}": no pattern matches')
        return None
    logger.debug(f'file type for "{shown}": pattern "{match.key}" -> {match.description}')
    return match.description
