import sys

# checked before anything else: the code uses Python 3.10 features
# (e.g. "str | None" type hints) that fail with an unclear error on older versions
if sys.version_info < (3, 10):
    sys.exit(f"ERROR: Python 3.10 or newer is required, this is Python {sys.version.split()[0]}")

import argparse
import json
import logging
import os
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from file_format_lookup import get_file_format, load_format_map, DEFAULT_MAP_FILE as DEFAULT_FORMAT_MAP_FILE
from file_type_lookup import (
    get_file_type,
    load_type_map,
    load_path_type_map,
    DEFAULT_MAP_FILE as DEFAULT_TYPE_MAP_FILE,
    DEFAULT_PATH_MAP_FILE as DEFAULT_TYPE_PATH_MAP_FILE,
)
from readme_description_lookup import (
    load_readme_yaml,
    extract_meta,
    extract_descriptions,
    get_simulation_description,
    get_dataset_description,
)
from coverage_lookup import (
    extract_coverage,
    get_coverage_target,
    resolve_coverage_target,
    build_api_coverage,
    is_per_dataset_coverage,
    build_per_dataset_coverage,
)
logger = logging.getLogger(__name__)

# folder of this script - templates/, metadata/ and logs/ are located
# relative to it, so the script works from any working directory
SCRIPT_DIR = Path(__file__).resolve().parent

# load author database
def load_authors(templates_dir: str) -> dict:
    authors_file = Path(templates_dir) / "authors.json"

    if not authors_file.exists():
        raise FileNotFoundError(f"Authors table not found: {authors_file}")

    with open(authors_file, "r", encoding="utf-8") as f:
        return json.load(f)

# normalize the README's "author" value to a list of unique ID strings
# (yaml reads unquoted IDs like 36 as numbers, but authors.json keys are text)
def normalize_author_ids(author_ids) -> list:
    if not isinstance(author_ids, list):
        author_ids = [author_ids]

    normalized = []
    for author_id in author_ids:
        # bool is a subclass of int in Python, so it is excluded explicitly
        if isinstance(author_id, int) and not isinstance(author_id, bool):
            author_id = str(author_id)
        if not isinstance(author_id, str):
            raise ValueError(
                f"Author ID {author_id!r} in the README is not valid - "
                f'write IDs as text, e.g. author: ["36", "82"]'
            )
        if author_id in normalized:
            logger.warning(f"Author ID {author_id} is listed more than once - using it only once")
            continue
        normalized.append(author_id)

    return normalized


# resolve author IDs to full author info; an unknown ID stops the run
def resolve_authors(author_ids: list, authors_db: dict) -> list:
    unknown = [author_id for author_id in author_ids if author_id not in authors_db]
    if unknown:
        raise ValueError(
            f"Author ID(s) not found in authors.json: {', '.join(unknown)} - "
            f"check the README or add the author(s) to authors.json"
        )
    return [authors_db[author_id] for author_id in author_ids]


# normalize the README's "version" value to text
# (yaml reads an unquoted 1.10 as the number 1.1 - that cannot be undone,
# so decimal numbers are rejected instead of being converted)
def normalize_version(version) -> str:
    if isinstance(version, int) and not isinstance(version, bool):
        return str(version)
    if isinstance(version, str):
        return version
    raise ValueError(
        f"version {version!r} in the README is not valid - write it as text in quotes, "
        f'e.g. version: "1.10" (without quotes, yaml reads 1.10 as the number 1.1)'
    )


# build one author entry; only the fields SDL expects are taken from authors.json
def build_author(author: dict) -> dict:
    return {
        "givenName": author["givenName"],
        "familyName": author["familyName"],
        "identifiers": [
            {"scheme": identifier["scheme"], "value": identifier["value"]}
            for identifier in author.get("identifiers", [])
        ],
    }

# build one simulation entry (a top-level folder) as a plain dict
def build_simulation(name: str, path: str, dataset_paths: list, description) -> dict:
    return {
        "datasetPaths": dataset_paths,
        # str() keeps the output of the old Jinja templates for non-text README values
        "description": str(description),
        "name": name,
        "path": f"{path}/",
    }


# build one dataset entry (a file) as a plain dict; coverage keys are merged in if given
def build_dataset(name: str, path: str, file_format: str, file_type: str, description, coverage: dict | None = None) -> dict:
    dataset = {
        "description": str(description),
        "fileFormat": file_format,
        "name": name,
        "path": path,
        "type": file_type,
    }
    if coverage:
        dataset.update(coverage)
    return dataset

# README keys with dedicated handling (author -> "authors", version -> inside
# "versions"); every OTHER key of the yaml block is passed through as an
# additional top-level field (e.g. "keywords")
RESERVED_META_KEYS = {"name", "description", "author", "version"}
# top-level fields the generator builds itself - a README key with one of
# these names would clash with them
GENERATED_KEYS = {"authors", "versions"}


# build the complete experiment metadata as one plain dict
def build_experiment(meta: dict, authors: list, simulations: list, datasets: list) -> dict:
    extra_fields = {key: value for key, value in meta.items() if key not in RESERVED_META_KEYS}

    clashes = GENERATED_KEYS & extra_fields.keys()
    if clashes:
        raise ValueError(
            f"README yaml block must not contain the key(s) {', '.join(sorted(clashes))} - "
            f"these fields are generated"
        )

    return {
        "name": meta["name"],
        "description": meta["description"],
        **extra_fields,
        "authors": [build_author(author) for author in authors],
        "versions": [
            {
                "version": meta["version"],
                "simulations": simulations,
                "datasets": datasets,
            }
        ],
    }


# write the metadata as JSON - first to a temporary file, so that an error
# never leaves an empty or half-written output file behind
def write_output(experiment: dict, output_file: Path) -> None:
    output_file.parent.mkdir(parents=True, exist_ok=True)
    tmp_file = output_file.with_name(output_file.name + ".tmp")
    try:
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(experiment, f, indent=4, ensure_ascii=False)
            f.write("\n")
    except Exception:
        tmp_file.unlink(missing_ok=True)
        raise
    tmp_file.replace(output_file)


# one warning per table listing all extensions that were missing from it
def report_unknown_extensions(unknown_extensions: Counter, map_file: str, fallback: str) -> None:
    if not unknown_extensions:
        return
    listing = ", ".join(
        f"{'.' + ext if ext else '(no extension)'} ({count} file{'s' if count > 1 else ''})"
        for ext, count in sorted(unknown_extensions.items())
    )
    logger.warning(
        f"Extension(s) not in {map_file}: {listing} - used fallback ({fallback}). "
        f"Add them to the table by hand to set the right value."
    )


# hidden files/folders (name starting with ".", e.g. .git, .DS_Store, .idea)
# and these system files are never part of the experiment data
EXCLUDED_NAMES = {"desktop.ini", "thumbs.db", "__pycache__"}


# True if a file/folder (path relative to the experiment folder) or one of
# its parent folders is hidden or a system file
def is_excluded(relative_path: Path) -> bool:
    return any(part.startswith(".") or part.lower() in EXCLUDED_NAMES for part in relative_path.parts)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Generate metadata.json for experiments"
    )
    parser.add_argument(
        "--path",
        required=True,
        help="Path to the experiment's data directory, e.g. ../sdl_data/sdl_exp_309. "
             "The last path segment is used as the experiment name."
    )
    parser.add_argument(
        "--output_file",
        default=None,
        help="Name of the output file (default: <exp_id>_metadata.json)"
    )
    parser.add_argument(
        "--output_dir",
        default=str(SCRIPT_DIR / "metadata"),
        help="Directory for the output file (default: metadata/ next to this script)"
    )
    parser.add_argument(
        "--templates_dir",
        default=str(SCRIPT_DIR / "templates"),
        help="Path to the templates directory (default: templates/ next to this script)"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite the output file if it already exists"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable verbose debug logging"
    )
    return parser.parse_args()


# ---------------------------------------------------------------------------
# The steps of a run. main() at the end calls them one after the other.
# ---------------------------------------------------------------------------

# the three lookup tables of templates/, plus the extensions that were
# missing from them during this run (reported once at the end)
@dataclass
class Tables:
    format_map: dict
    type_map: dict
    path_type_map: dict
    format_map_file: str
    type_map_file: str
    unknown_formats: Counter = field(default_factory=Counter)
    unknown_types: Counter = field(default_factory=Counter)


# the README's optional coverage section, prepared for attaching it to datasets:
# form 1 = one shared coverage for "target", form 2 = one coverage per dataset path
@dataclass
class CoveragePlan:
    shared: dict | None = None
    target: str = "all"
    target_paths: set = field(default_factory=set)
    per_dataset: dict | None = None
    applied_paths: set = field(default_factory=set)

    def resolve_target(self, dataset_paths: list) -> None:
        """Form 1: find the datasets "target" refers to (stops on no / several matches)."""
        if self.shared is not None:
            self.target_paths = resolve_coverage_target(self.target, dataset_paths)

    def coverage_for(self, dataset_path: str) -> dict | None:
        """The coverage to attach to one dataset, or None."""
        if self.per_dataset is not None:
            entry_coverage = self.per_dataset.get(dataset_path)
            if entry_coverage:
                self.applied_paths.add(dataset_path)
                logger.debug(f"Attaching per-dataset coverage to dataset: {dataset_path}")
                return entry_coverage
        elif dataset_path in self.target_paths:
            logger.debug(f"Attaching coverage to dataset: {dataset_path}")
            return self.shared
        return None


# experiment folder, experiment name and output file from the command line
def resolve_paths(args) -> tuple[Path, str, Path]:
    # absolute and normalized, so that "./", "../x" or a trailing slash still
    # give the real folder name (symlinks are kept as given, not resolved)
    input_path = Path(os.path.abspath(args.path))                           # e.g. /home/user/sdl_data/sdl_exp_309
    exp_id = input_path.name                                                # e.g. "sdl_exp_309"
    output_filename = args.output_file or f"{exp_id}_metadata.json"         # e.g. "sdl_exp_309_metadata.json"
    output_file = Path(args.output_dir) / output_filename                   # e.g. <script folder>/metadata/sdl_exp_309_metadata.json
    return input_path, exp_id, output_file


# console output, and with --debug additionally logs/<exp_id>_run.log
def setup_logging(exp_id: str, debug: bool) -> None:
    handlers = [logging.StreamHandler()]
    if debug:
        log_file = SCRIPT_DIR / "logs" / f"{exp_id}_run.log"
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, mode="w", encoding="utf-8"))
    logging.basicConfig(level=logging.DEBUG if debug else logging.INFO, format="%(levelname)s: %(message)s", handlers=handlers)


# log the paths of this run and stop early if they cannot work
def check_paths(input_path: Path, output_file: Path, force: bool) -> None:
    logger.info(f'Experiment : {input_path.name}')
    logger.info(f'Input Path : {input_path}')
    logger.info(f'Output File : {output_file}')

    if not input_path.is_dir():
        raise FileNotFoundError(f"Input path is not an existing directory: {input_path}")
    if output_file.exists() and not force:
        raise FileExistsError(f"Output file already exists: {output_file} - use --force to overwrite it")


# read the yaml block of the experiment's README.md - the single source of the
# experiment's metadata (name, description, author, version, ...), of the
# descriptions for folders and files, and of the optional coverage
def read_readme(input_path: Path) -> tuple[dict, dict, dict | None]:
    readme_path = input_path / "README.md"
    if not readme_path.exists():
        raise FileNotFoundError(f"No README.md found in {input_path} - a README with a yaml " f"block (name, description, author, version, ...) is required")

    logger.info(f"Reading experiment metadata and descriptions from: {readme_path}")
    readme_data = load_readme_yaml(str(readme_path))
    meta = extract_meta(readme_data)
    descriptions = extract_descriptions(readme_data)

    required_fields = {"name", "description", "author", "version"}
    # None, "" and [] count as missing - but not 0 (e.g. version: 0)
    missing_fields = {f for f in required_fields if meta.get(f) in (None, "", [])}
    if missing_fields:
        raise ValueError(
            f"README yaml block in {readme_path} is missing required field(s): "
            f"{', '.join(sorted(missing_fields))}"
        )
    meta["version"] = normalize_version(meta["version"])
    logger.debug(f'metadata : {meta}')

    return meta, descriptions, extract_coverage(readme_data)


# check the README's coverage section and decide which form it is
# (see coverage_lookup.py for both forms); entirely optional
def prepare_coverage(raw_coverage: dict | None) -> CoveragePlan:
    plan = CoveragePlan()
    if raw_coverage is None:
        return plan
    if is_per_dataset_coverage(raw_coverage):
        plan.per_dataset = build_per_dataset_coverage(raw_coverage)
    else:
        plan.target = get_coverage_target(raw_coverage)
        plan.shared = build_api_coverage(raw_coverage)
    return plan


# load the shared lookup tables once (stored centrally in templates_dir, like
# authors.json). They are only read, never written - new extensions are added
# to the JSON files by hand.
def load_tables(templates_dir: str) -> Tables:
    format_map_file = str(Path(templates_dir) / DEFAULT_FORMAT_MAP_FILE)
    type_map_file = str(Path(templates_dir) / DEFAULT_TYPE_MAP_FILE)
    type_path_map_file = str(Path(templates_dir) / DEFAULT_TYPE_PATH_MAP_FILE)
    return Tables(
        format_map=load_format_map(format_map_file),
        type_map=load_type_map(type_map_file),                  # file_type by extension
        path_type_map=load_path_type_map(type_path_map_file),   # file_type by path keyword, checked first
        format_map_file=format_map_file,
        type_map_file=type_map_file,
    )


# all entries of the experiment folder that become SDL objects, as paths
# relative to the experiment folder, sorted:
# - folders: only the TOP-LEVEL folders (e.g. J1-J5, Mesh) become
#   "simulation" objects; deeper folders (seissol_param, mesh0, ...) only
#   group files and would otherwise look like duplicate SDL objects
# - files: every file (including README.md) becomes a "dataset"
# Hidden/system entries and the output file itself (in case --output_dir
# points into the experiment folder) are left out.
def collect_items(input_path: Path, output_file: Path) -> tuple[list[Path], list[Path]]:
    output_file_abs = Path(os.path.abspath(output_file))
    folders, files = [], []
    skipped_names = set()
    for item in sorted(input_path.rglob('*')):
        relative_path = item.relative_to(input_path)
        if is_excluded(relative_path):
            # report the hidden entry itself (e.g. ".git"), not everything inside it
            if is_excluded(Path(item.name)):
                skipped_names.add(item.name)
            continue
        if item == output_file_abs:
            continue
        if item.is_dir():
            if len(relative_path.parts) == 1:
                folders.append(relative_path)
        elif item.is_file():
            files.append(relative_path)
    if skipped_names:
        logger.info(f"Skipped hidden/system files and folders: {', '.join(sorted(skipped_names))}")
    return folders, files


# one dataset entry per file - in a single pass over all files
def build_datasets(files: list[Path], exp_id: str, descriptions: dict, tables: Tables, coverage: CoveragePlan) -> list[dict]:
    datasets = []
    for relative_path in files:
        file_name = relative_path.name
        logger.debug(f"Generate dataset for: {file_name}")

        # full relative path including the file name, e.g. "J1/seissol_param/job.sh"
        # or "README.md" for files directly in the experiment folder
        dataset_path = relative_path.as_posix()
        # top-level folder the file lives under (e.g. "J1"); None for files
        # directly in the experiment folder
        top_level_name = relative_path.parts[0] if len(relative_path.parts) > 1 else None
        # folder directly above the file, for "<folder>/<file>" patterns in
        # "datasets:"; None for files directly in the experiment folder - they
        # have no parent folder inside the experiment (review item C8)
        folder_name = relative_path.parent.name or None

        file_format = get_file_format(file_name, tables.format_map, tables.unknown_formats)
        file_type = get_file_type(
            file_name,
            # folder path inside the experiment only, e.g. "J1/output"
            item_path=relative_path.parent.as_posix(),
            type_map=tables.type_map,
            path_type_map=tables.path_type_map,
            unknown_extensions=tables.unknown_types,
        )
        # "{simulation}" / "{parent}" in a description: files directly in the
        # experiment folder have neither, so the experiment folder's name is
        # used instead (otherwise the placeholder would stay as text)
        description = get_dataset_description(
            descriptions,
            file_name,
            parent_folder=folder_name,
            simulation_name=top_level_name or exp_id,
            parent_name=folder_name or exp_id,
        )

        datasets.append(build_dataset(
            file_name, dataset_path, file_format, file_type, description, coverage.coverage_for(dataset_path)
        ))
    return datasets


# one simulation entry per top-level folder, listing the paths of all
# datasets below it ("datasetPaths" - SDL appears to create implicit
# duplicate objects per simulation if it is left empty)
def build_simulations(folders: list[Path], datasets: list[dict], descriptions: dict) -> list[dict]:
    simulations = []
    for folder in folders:
        name = folder.name
        logger.debug(f"Generate simulation for: {name}")
        dataset_paths = [d["path"] for d in datasets if d["path"].startswith(f"{name}/")]
        description = get_simulation_description(descriptions, name)
        simulations.append(build_simulation(name, folder.as_posix(), dataset_paths, description))
    return simulations


# warnings collected during the run, shown once at the end
def report_warnings(tables: Tables, coverage: CoveragePlan) -> None:
    if coverage.per_dataset is not None:
        missing = sorted(set(coverage.per_dataset) - coverage.applied_paths)
        if missing:
            preview = ", ".join(missing[:5]) + (", ..." if len(missing) > 5 else "")
            logger.warning(
                f"coverage entries for {len(missing)} dataset path(s) were not found among the "
                f"generated datasets and were not attached: {preview}"
            )
    report_unknown_extensions(tables.unknown_formats, tables.format_map_file, "file format = extension in capitals, UNKNOWN without extension")
    report_unknown_extensions(tables.unknown_types, tables.type_map_file, "file type = output")


def main():
    args = parse_args()
    input_path, exp_id, output_file = resolve_paths(args)
    setup_logging(exp_id, args.debug)
    check_paths(input_path, output_file, args.force)

    meta, descriptions, raw_coverage = read_readme(input_path)
    coverage = prepare_coverage(raw_coverage)

    authors_db = load_authors(args.templates_dir)
    authors = resolve_authors(normalize_author_ids(meta['author']), authors_db)
    logger.debug(f'authors : {authors}')

    tables = load_tables(args.templates_dir)

    folders, files = collect_items(input_path, output_file)
    coverage.resolve_target([f.as_posix() for f in files])

    # datasets first: the simulations take their "datasetPaths" from them
    datasets = build_datasets(files, exp_id, descriptions, tables, coverage)
    simulations = build_simulations(folders, datasets, descriptions)

    report_warnings(tables, coverage)

    # build the complete metadata and write it as JSON
    experiment = build_experiment(meta, authors, simulations, datasets)
    write_output(experiment, output_file)
    logger.info(f"finished, metadata written to: {output_file}")


# errors caused by the input (README, tables, paths, existing output) are
# shown as one readable line; with --debug the full Python traceback is
# shown as well, and any other error (a bug) always shows it
USER_ERRORS = (ValueError, FileNotFoundError, FileExistsError)

# entry point of the "sdl_metadata_generator" command (see pyproject.toml)
# and of "python sdl_metadata_generator.py"
def cli():
    try:
        main()
    except USER_ERRORS as error:
        if "--debug" in sys.argv:
            raise
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    cli()