# SDL Metadata Generator — Usage Guide

A Python command-line tool that generates the metadata file required by
[SDL](https://sdl.hpc.cineca.it) for a given experiment. It scans an experiment's
data directory, classifies every file and folder, resolves author
information, and builds the result as one data structure that is written
as a single JSON metadata file — so you don't have to hand-write SDL
metadata for every experiment.

## What it does

For one experiment directory, the generator:

1. Reads the experiment's `README.md` and parses the single embedded
   ` ```yaml ``` ` block from it. That block is the **only** source of
   both the experiment's metadata (name, description, authors, version,
   ...) and its file/folder descriptions — there is no separate config
   file per experiment.
2. Resolves the author IDs listed under `author` in that block against the
   shared `templates/authors.json` database (given/family name +
   identifiers such as ORCID) — see "Authors" below.
3. Walks the experiment directory recursively:
   - Top-level folders become **simulation** entries.
   - Every file becomes a **dataset** entry.
4. Looks up `file_format` (e.g. `YAML`, `TXT`, ...) for each file via
   `templates/file_format_map.json`.
5. Assigns descriptions to simulations/datasets from the `simulations`
   and `datasets` sections of the same YAML block (patterns; the most
   precise one wins); falls back to a generic description if no pattern
   matches. Assigns the `file_type` (input / output / product /
   input_parameter) from the required `file_types` section with the same
   patterns; stops if a file gets no type (see "File types" below).
6. Attaches the optional spatial/temporal `coverage` from the same YAML
   block to the datasets (see "Coverage" below).
7. Builds the complete metadata as one Python dictionary and writes it
   with `json.dump` (UTF-8) to the output file. The output is therefore
   always valid JSON, whatever characters the README contains.

## Requirements

- Python 3.10+ (the codebase uses `str | None` style type hints; the
  script checks the version at start and stops with a clear message on
  older versions)
- Packages: `pyyaml` 6.0 or newer

Download (`git clone`), virtual environment and updates (`git pull`) are
described in README.md under "Install" and "Update". Install it as the
command `sdl_metadata_generator` (recommended), from inside the
repository folder:

```bash
pip install -e .
```

`-e` ("editable") means the command always runs the code of this folder —
changes (e.g. a `git pull`) take effect immediately, and `templates/` is
found next to the script. A normal install without `-e` is not supported.
To also install the test tools: `pip install -e ".[test]"`.

Alternatively, only install the dependencies and call the script with
`python`: `pip install -r requirements.txt`.

## Directory layout

```
pyproject.toml                 # makes "pip install -e ." provide the command
requirements.txt               # dependencies (alternative to pyproject.toml)
requirements-dev.txt           # dependencies + test tools
sdl_metadata_generator.py      # entry point; builds and writes the metadata
file_format_lookup.py          # file extension -> file format
readme_description_lookup.py   # reads the README's yaml block, resolves descriptions and file types
coverage_lookup.py             # validates and converts the optional coverage section
templates/
  authors.json                 # shared author database (author ID -> name/identifiers)
  file_format_map.json         # file extension -> file format
  example_README.md            # ready-to-copy README template for a new experiment
tests/
  check_golden.py              # compares the output against the reference outputs
  conftest.py                  # shared helpers for the pytest tests
  test_*.py                    # pytest tests (see "Tests")
  fixtures/                    # small experiment folders (empty files + real README)
  expected/                    # reference output for each fixture
metadata/                      # generated output lands here (created automatically)
logs/                          # log file lands here, only with --debug (created automatically)
```

The raw experiment data (and its `README.md`) lives separately, wherever
`--path` points to — it is **not** part of this repository.

## Setting up a new experiment

```bash
mkdir -p ../sdl_data/sdl_exp_NewExperiment
# copy/generate the experiment's raw data into that folder
vi ../sdl_data/sdl_exp_NewExperiment/README.md
```

A ready-to-copy template for the README's yaml block is provided in
`templates/example_README.md`. It shows every optional section.

Only a file named exactly `README.md` is read — `README` (no extension)
and `README.txt` are **not** accepted (this was different in earlier
versions of the tool).

### README.md yaml block format

```yaml
name: "NewExperiment"
description: "One or two sentences describing what this experiment is about."
author: ["36", "82"]
version: "1.0.0"
keywords: ["seissol", "example"]

simulations:
  "run1": "Rupture model run1"

datasets:
  ".par": "{simulation}: SeisSol main parameter file"
  "*-fault.xdmf": "{simulation}: fault output"
  "Mesh/*": "Mesh-related output"

file_types:
  "*": "output"
  ".par": "input"
  "Mesh/*": "input"
```

- `name`, `description`, `author`, `version` are **required** — the
  script raises a clear error and stops if any of them is missing or
  empty (an empty string/list counts as missing, not just an absent key).
- `version` is written to the metadata as text. Write it in quotes
  (`version: "1.10"`): without quotes, yaml reads `1.10` as the number
  `1.1`, so decimal numbers are rejected with an error. Whole numbers
  (`version: 2`) are accepted and converted to text.
- Any other top-level key (e.g. `keywords`, `path`) is optional and is
  passed through into the metadata file as-is.
- `authors` and `versions` must **not** be used as keys: the generator
  builds these fields itself and stops with an error if the README
  contains them.
- `simulations` and `datasets` are optional; see "Descriptions" below for
  how they're matched.
- `file_types` is **required**; see "File types" below.
- `coverage` is optional; see "Coverage" below.

## Authors

Authors are **not** written out by hand in the experiment's `README.md`.
Instead, the README only lists **author IDs** under `author`:

```yaml
author: ["36", "78"]
```

IDs are best written as text in quotes. Whole numbers without quotes
(`author: [36, 78]`) and a single ID (`author: "36"`) work too. An ID
listed twice is used only once (with a warning).

Each ID is looked up in the shared `templates/authors.json` database,
which maps an ID to the author's full information:

```json
{
  "36": {
    "givenName": "Iris",
    "familyName": "Christadler",
    "identifiers": [
      { "scheme": "orcid", "value": "0000-0002-9293-0306" }
    ]
  }
}
```

**To add a new author:** add a new entry to `templates/authors.json` with
a free-choice ID (convention so far: incrementing numeric strings), then
reference that ID from any experiment's `README.md`. The `identifiers`
list is optional but should contain an ORCID (`"scheme": "orcid"`)
whenever one is available.

An ID referenced in a README that does **not** exist in `authors.json`
**stops the run** with an error that lists all unknown IDs
(`Author ID(s) not found in authors.json: 99, 12 - ...`). Fix the typo
in the README or add the missing author to `authors.json`, then run
again.

## Descriptions

`simulations` and `datasets` set the `description` field of the
generated simulation and dataset entries. Both are lists of
`"pattern": "description"`:

```yaml
simulations:
  "run*": "Rupture model {simulation}"
datasets:
  ".h5": "{simulation}: SeisSol hdf5 output"
  "*_cell.h5": "{simulation}: volume output (cell-centered)"
  "*-surface_cell.h5": "{simulation}: surface output (cell-centered)"
  ".csv": "{simulation}: SeisSol output"
  "output/*.csv": "{simulation}: result table"
  "seissol_param/*": "{simulation}: input files"
  "README.md": "Overview of the experiment"
```

**Patterns**

- `*` stands for any characters (also none). It is the only wildcard —
  `?` and `[...]` are ordinary characters. Upper/lower case is ignored.
- `simulations`: matched against the name of a top-level folder.
- `datasets`: matched against the **file name**, at any folder depth.
  `<folder>/<file>` additionally requires the folder **directly above**
  the file to match (`output/*.csv`). Only this one folder can be given,
  no longer paths. Such a pattern never matches files directly in the
  experiment folder (e.g. `README.md`).
- `.h5` (starts with `.`, no `*`) is short for `*.h5`; longer extensions
  work too (`.tar.gz`).
- Without `*`, a pattern is an exact name (`README.md`, `run1`).

**Which description wins:** the **most precise** pattern — the one with
the most fixed characters (`*` and `/` not counted). On a tie, the one
listed first; otherwise the order in the README does not matter. If no
pattern matches, the description is `Description of <name>`.

Example for `run1/output/run-surface_cell.h5` with the patterns above:

| Pattern             | Fixed characters |          |
|---------------------|------------------|----------|
| `.h5`               | 3                |          |
| `*_cell.h5`         | 8                |          |
| `*-surface_cell.h5` | 16               | **wins** |

A folder pattern competes in the same way: `seissol_param/*` (13) wins
over `.par` (4), so every file in `seissol_param/` gets its description.
For an exception inside that folder, write a more precise pattern
(`seissol_param/*.par`). With `--debug`, the log shows for every file
which pattern decided its description.

**Placeholders** in a description:

| Placeholder    | file `run1/output/a.h5` | file `submit.sh` in the experiment folder | simulation `run1` |
|----------------|-------------------------|-------------------------------------------|-------------------|
| `{simulation}` | `run1`                  | name of the experiment folder             | `run1`            |
| `{parent}`     | `output`                | name of the experiment folder             | `run1`            |

Other text in `{}` stays as it is.

**Quotes:** put every pattern and description in quotes. It is required
for patterns starting with `*` — yaml otherwise reads them as an alias,
and the run stops with `... line N: ... - patterns starting with "*" must
be quoted` — and for descriptions starting with `{`.

### Converting an older README

Earlier versions used other sections. A README that still uses them
stops the run with a one-line error that says how to convert it:

| Old                                       | New                                                                   |
|-------------------------------------------|-----------------------------------------------------------------------|
| `extensions:`                             | `datasets:` — the extension keys (`.h5`) stay valid                   |
| `{description: ..., priority: true}`      | only the text — `priority` is gone, the most precise pattern wins     |
| `folders:` entries for top-level folders  | `simulations:`                                                        |
| other `folders:` / `folders_fallback:`    | `datasets:` as `"<folder>/*"`                                         |
| `filename_keywords:`                      | patterns in `datasets:`, e.g. `surface_cell` → `"*-surface_cell.h5"`  |
| `{folder}`                                | `{simulation}` (same meaning)                                         |
| file types from `file_type_map.json` / `file_type_path_map.json` | required `file_types:` section (see "File types") |

A README without `file_types:` stops with `README.md has no
"file_types:" section ...`. For comparison, the old tables gave, in this
order: `.csv` → `product`; then a folder (at any depth) whose name
contains a word starting with `input` → `input`, with `output` /
`receiver` / `fault` → `output`; then `.sh`, `.par`, `.yaml`, `.md`,
`.txt` → `input`; everything else → `output`. Write the rules you need as
patterns, e.g. `"*": "output"`, `".par": "input"`, `"input/*": "input"` —
note that a folder pattern only checks the folder directly above the file.

Then run once with `--debug` and check in the log that every file got
the intended pattern — a folder pattern may now win over an extension
that used to have `priority: true`.

## Coverage

The optional `coverage` section adds `spatialCoverage` and/or
`temporalCoverage` to dataset entries. SDL accepts coverage only on
datasets, not on the experiment or the version. Two forms exist:

**Form 1 — one shared coverage**, attached to all datasets (default) or
to one dataset chosen with `target`:

```yaml
coverage:
  temporal: {start: 2004-12-26, end: 2004-12-26}
  spatial:
    centroid: {lat: 3.3, lon: 95.9}
    polygon: "POLYGON((92.0 2.0, 98.0 2.0, 98.0 10.0, 92.0 10.0, 92.0 2.0))"  # optional
  target: all   # optional; or a dataset path / unique file name, e.g. README.md
```

**Form 2 — coverage per dataset**, keyed by the exact dataset path as it
appears in the generated metadata:

```yaml
coverage:
  "run1/output/fault.xdmf":
    temporal: {start: 2004-12-26, end: 2004-12-26}
    spatial: {point: [95.9, 3.3], bbox: [92.0, 2.0, 98.0, 10.0]}
  "run2/output/fault.xdmf":
    spatial: {centroid: {lat: 3.3, lon: 95.9}}
```

- The form is detected automatically: if `coverage` has `temporal`,
  `spatial` or `target` as a direct key, it is form 1, otherwise form 2.
- **All keys are checked.** A misspelled key (`spatail:`, `ende:`,
  `centroid: {lat, lng}`) stops the run with an error naming the key and
  the allowed keys. The only extra key allowed on a coverage entry is
  `place` (free text, ignored).
- `temporal` and `spatial` are each optional, but every coverage entry
  needs at least one of them (`coverage:` with only `target` is an
  error).
- Dates are ISO dates (`YYYY-MM-DD`) or ISO timestamps. A timestamp is
  converted to **UTC** first (no time zone = UTC), then only the date is
  kept: `2011-03-11T23:46:00-05:00` → `2011-03-12`.
- Coordinates: `centroid` takes `lat`/`lon`; `point` is `[lon, lat]`;
  `bbox` is `[minLon, minLat, maxLon, maxLat]`; `polygon` is a WKT
  `POLYGON((lon lat, ...))`. Note the order **lon before lat** in
  `point`, `bbox` and `polygon`.
- `target` (form 1) is `all`, a dataset path (`run1/output/fault.xdmf`)
  or a file name (`README.md`). A file name must match exactly **one**
  dataset — if several runs contain a file with that name, the run stops
  and lists them, so give the path instead. A `target` that matches no
  dataset stops the run as well.
- A dataset path in form 2 that matches no dataset only logs a warning;
  that entry is then not attached anywhere.

## File types

`file_types` sets the `file_type` of every dataset. It is **required**,
and every file must get a type: there is no table and no default in the
script. It uses exactly the same patterns as `datasets` (see
"Descriptions"): file name with `*`, optionally the folder directly above
(`input/*`), the most precise pattern wins, on a tie the one listed first.

```yaml
file_types:
  "*": "output"             # default for every file no other pattern matches
  ".sh": "input"
  ".par": "input"
  ".csv": "product"
  "input/*": "input"        # everything directly in a folder "input" ...
  "input/*.csv": "product"  # ... except its csv files (9 vs 5 characters)
```

The value must be one of the four values SDL accepts (checked by import
tests on 28.11.2026), written exactly like this:

| Value in README / metadata | Shown in SDL as   |
|----------------------------|-------------------|
| `input`                    | Input             |
| `output`                   | Output            |
| `product`                  | Data product      |
| `input_parameter`          | Input parameter   |

Note: the data product type is `product` — SDL **rejects**
`data_product`. Any other value (also `Output`, `Data product`) stops the
run with `File type "..." for "..." in "file_types:" is not allowed - use
one of: input, output, product, input_parameter`. Placeholders such as
`{simulation}` have no meaning here.

**Files without a type:** if no pattern matches a file, the run stops
before anything is written and lists those files (at most 10, then the
number of the rest):

```
ERROR: No file type for 2 dataset(s) - add patterns under "file_types:" in README.md: Makefile, run1/a.zip
```

Add patterns for them — or `"*"` as a default — and run again. With
`--debug`, the log shows for every file which pattern decided its type.

## File format lookup

`file_format` is not hard-coded in the script: it is looked up per file
in the shared table `templates/file_format_map.json` (`--templates_dir`),
e.g. `"h5": "HDF5"`. The "extension" is the part of the file name after
the last dot, lowercased (`u1.bin` → `bin`, `mesh.puml.h5` → `h5`,
`a.tar.gz` → `gz`). A file without a dot (`Makefile`, `job_32829263`)
has **no** extension; it gets the file format `UNKNOWN`.

### Unknown extensions

The script never stops to ask questions, so it also runs in batch jobs
(e.g. SLURM) without a terminal. The table is only **read**, never
changed by the script.

If an extension is missing from `file_format_map.json`, a fallback is
used — the extension in capital letters (`zip` → `ZIP`; `UNKNOWN` for
files without an extension) — and **one** warning at the end of the run
lists all such extensions with the number of files (files without an
extension appear as `(no extension)`):

```
WARNING: Extension(s) not in .../templates/file_format_map.json: .nc (1 file), .zip (3 files) - used fallback (file format = extension in capitals, UNKNOWN without extension). Add them to the table by hand to set the right value.
```

To set proper values, add the extensions to the JSON file by hand,
commit the change and run the script again.

### Missing tables

`authors.json` and `file_format_map.json` must exist in `templates/` (or
`--templates_dir`). If one is missing, the script stops with an error
(`File format table not found: ...`, `Authors table not found: ...`)
instead of creating a replacement.

## Running the script

The script can be started from **any directory**. `templates/`,
`metadata/` and `logs/` are always located next to the script itself,
not in the current working directory:

```bash
user@system:~/sdl_data$ sdl_metadata_generator --path=sdl_exp_309
user@system:~/sdl_data$ python ~/SDL_Metadata_Generator/sdl_metadata_generator.py --path=sdl_exp_309
```

The first form needs `pip install -e .` (see "Requirements"), the second
works without installing. Both read the same experiment and write the same
output file.

### Output file

By default, the output filename is `<exp_id>_metadata.json`, where
`exp_id` is the last path segment of `--path` (e.g. `sdl_exp_309` →
`sdl_exp_309_metadata.json`). Override it with `--output_file`.

The file is written to `metadata/<output_filename>` next to the script
(flat, not per experiment), or to another directory given with
`--output_dir`. The directory is created automatically if it doesn't
exist.

If the output file already exists, the script stops with an error and
writes nothing:

```
ERROR: Output file already exists: <path> - use --force to overwrite it
```

Add `--force` to overwrite it.

### Logging and `--debug`

The script uses Python's `logging` module instead of plain `print()`.

- **Without `--debug`**: only `INFO`-level (and above) messages are shown
  on the console — the normal status output.
- **With `--debug`**:
  - `DEBUG`-level messages are shown too (per-file/per-simulation detail,
    which pattern decided a `file_type` and a description, etc.).
  - The same log output is additionally written to
    `logs/<exp_id>_run.log` (UTF-8, overwritten on every run — no
    history is kept across runs).

## Command-line arguments

| Argument           | Default                    | Required? | Description                                                                 |
|---------------------|------------------------------|--------------------------|-------------------------------------------------------------------------------|
| `--path`            | —                            | **Yes**                  | Path to the experiment's data directory, e.g. `../sdl_data/sdl_exp_309`. Relative paths, `.` and a trailing slash are fine. The last path segment is used as the experiment name (`exp_id`). Without `--path` the script stops with an error. |
| `--output_file`     | `<exp_id>_metadata.json`     | No                        | Name of the generated output file. |
| `--output_dir`      | `metadata/` next to the script | No                      | Directory the output file is written to. |
| `--force`           | off                           | No                        | Overwrite the output file if it already exists. |
| `--debug`           | off                           | No                        | Enables verbose (`DEBUG`-level) logging and a log file under `logs/` next to the script. |
| `--templates_dir`   | `templates/` next to the script | No — **admin/advanced option**, not needed for normal use | Path to the templates directory (holds `authors.json` and the shared maps). Only relevant if that directory is moved or renamed. |

Note: `argparse` treats `--flag=value` and `--flag value` (space instead
of `=`) as equivalent — the `=` is optional, purely a matter of style.
`--debug` takes no value at all (`store_true`) — just add the flag.

Example:

```bash
python sdl_metadata_generator.py --path=../sdl_data/sdl_exp_309 --debug
```

This reads experiment data (and `README.md`) from `../sdl_data/sdl_exp_309`,
derives the experiment name `sdl_exp_309` from the last path segment,
writes the result to `metadata/sdl_exp_309_metadata.json`, and (because of
`--debug`) also writes `logs/sdl_exp_309_run.log`.

## Things to watch out for

- **Errors are shown as one line.** A problem caused by the input — a
  missing README or table, an unknown author ID, invalid coverage, a
  file without a file type, an
  existing output file without `--force` — stops the run with
  `ERROR: <what is wrong>` and exit code 1, without a Python traceback.
  Add `--debug` to see the full traceback as well. Any other error (a
  bug in the script) always shows the traceback.
- **README.md is required.** If no `README.md` is found in the
  experiment's data directory, or it has no embedded ` ```yaml ``` `
  block, or that block is missing a required field (or has an empty
  value for one), the script raises an error and stops — there is no
  silent fallback.
- **Only `README.md` is accepted** — `README` and `README.txt` are not
  read anymore.
- **The README is always included as a dataset entry** in the generated
  metadata file — there's no prompt or way to exclude it.
- **Existing output file:** the script stops unless `--force` is given
  (see "Output file" above).
- **An error never destroys an existing output file.** The metadata is
  first written to `<output file>.tmp` and only then replaces the real
  file, so a failed run leaves the previous output untouched.
- **Every file needs a file type from the README.** The run stops and
  lists the files no `file_types` pattern matches (see "File types").
- **The file format is extension-based**, driven by
  `templates/file_format_map.json`. Add new extensions there rather than
  editing `sdl_metadata_generator.py`.
- **Unknown file extensions get a fallback file format** and are listed
  in a warning at the end of the run — check the warnings after each run
  (see "Unknown extensions" above).
- **Hidden and system files are skipped.** Every file or folder whose
  name starts with `.` (e.g. `.git/`, `.DS_Store`, `.idea/`) — including
  everything inside such a folder — and the system files `desktop.ini`,
  `Thumbs.db` and `__pycache__/` are not added to the metadata. The run
  lists the skipped names once (`Skipped hidden/system files and
  folders: ...`). Symbolic links to files are kept, since they usually
  point to real data (e.g. a shared mesh).
- **The output file itself is never listed as a dataset**, even if
  `--output_dir` points into the experiment folder.
- **Nesting:** only direct top-level folders of the experiment directory
  become `simulation` entries; deeper nested folders are treated purely as
  structural grouping and do not get their own simulation object.
- **The experiment name (`exp_id`) is derived from `--path`'s last path
  segment**, and is used both to locate the raw data (`--path` itself) and
  to build the default output filename and the `logs/` filenames. A
  trailing slash (`../sdl_data/sdl_exp_309/`), `.` (when started inside
  the experiment folder) or `..` are fine — the path is made absolute
  first, so the real folder name is used.

## Tests

All tests run with [pytest](https://docs.pytest.org):

```bash
pip install -e ".[test]"
python -m pytest
```

(`pip install -r requirements-dev.txt` installs the same packages without
the command.)

- `tests/test_golden.py` — every fixture must produce its reference
  output (the same check as `check_golden.py`, see below).
- `tests/test_authors_version.py`, `tests/test_file_classification.py`,
  `tests/test_coverage.py` — single functions (author IDs, version, file
  format, hidden files, coverage input).
- `tests/test_descriptions.py` — description and file type patterns
  (`simulations` / `datasets` / `file_types`, most precise pattern wins,
  placeholders, allowed file types, errors for old README sections).
- `tests/test_structure.py` — the single steps of a run (collecting
  files and folders, building simulations, preparing coverage).
- `tests/test_command_line.py` — the generator run as a command, like a
  user or a SLURM job would run it (another working directory, no
  terminal, `--force`, special characters, unknown extensions, files
  without a file type, ...).

Run them after every change; all must pass before a change is merged.

## Checking changes (reference outputs)

`tests/check_golden.py` guards against unintended changes to the output.
It runs the generator on every folder in `tests/fixtures/` and compares
the result with `tests/expected/<folder name>.json`:

```bash
python tests/check_golden.py
```

- `[OK]` = same content as the reference. Whitespace, key order and line
  endings are ignored, list order is not.
- `[FAIL]` lists the first differences by JSON path, e.g.
  `$.versions[0].version: '1.0.1' -> '1.0.0'` (reference -> new), and
  keeps the new output as `metadata/_check_<name>.json` for inspection.
- Exit code 0 = all fixtures identical, 1 = at least one difference.

The fixtures contain the real folder structure of an experiment with
**empty** files plus its real `README.md` — the generator reads only file
names, not their content. The references describe the intended output.
They were first generated with commit `5245240` and are only updated
when a change is **meant** to alter the output (e.g. `par` -> `PAR`).
To update them: run `check_golden.py`, check that every listed
difference is intended, copy `metadata/_check_<name>.json` over
`tests/expected/<name>.json`, and say why in the commit message.

## Using the generated metadata file in SDL

The metadata file generated by this tool can be used in [SDL](https://sdl.hpc.cineca.it) both
to **create a new experiment** and to **update the metadata of an
existing one**.

**Creating a new experiment:**
1. In SDL, click **Create → Experiment Bulk**.
2. Select the generated metadata file.
3. SDL creates the experiment structure together with its metadata.
4. Afterwards, upload the actual data files via **Upload**.

**Updating an existing experiment's metadata:** re-run the generator
(e.g. after editing the experiment's `README.md`) and re-import the
resulting metadata file via **Edit Bulk**.
