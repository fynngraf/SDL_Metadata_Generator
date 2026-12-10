# SDL Metadata Generator — Quickstart

Generates a metadata file for SDL from an experiment's data folder + its `README.md`.

## Install

Requires Python 3.10+ and git. Once, in a Linux/macOS terminal:

```bash
git clone https://github.com/fynngraf/SDL_Metadata_Generator.git
cd SDL_Metadata_Generator
python -m venv .venv
source .venv/bin/activate       
pip install -e .
```

## Update

The clone does not update itself - run `git pull` in the repository
folder before generating. No reinstall needed: `pip install -e .` keeps
the command linked to this folder.

## Experiment README.md

Place a `README.md` inside the experiment's data folder (`--path`),
containing this yaml block:

```yaml
name: "MyExperiment"
description: "Short description."
author: ["36", "82"]        # IDs from templates/authors.json
version: "1.0.0"

simulations:
  "run1": "Description of run1"

datasets:
  ".par": "{simulation}: SeisSol parameter file"
  "*-fault.xdmf": "{simulation}: fault output"
```

- `name`, `description`, `author`, `version` are required.
- `simulations`/`datasets` are optional: patterns with `*`, the most precise one wins; `{simulation}` = top-level folder, `{parent}` = folder directly above the file. Put every pattern in quotes. Older READMEs (`folders`, `extensions`, ...) stop with a hint how to convert them — see `README_extended.md`.
- Optional `coverage:` section sets spatial/temporal coverage, by default on every dataset (`target: all`) — see `README_extended.md`.
- Only a file named exactly `README.md` is read (no `README` / `README.txt`).

## Run

Can be started from any directory:

```bash
user@system:~/sdl_data$ sdl_metadata_generator --path=sdl_exp_309
```

Without installing: `python <path to>/sdl_metadata_generator.py --path=...`.

- `--path` (required): path to the experiment's data folder. Last segment = experiment name.
- `--output_file` (optional, default `<exp_id>_metadata.json`): output filename.
- `--output_dir` (optional, default `metadata/` next to the script): output directory.
- `--force` (optional flag): overwrite an existing output file.
- `--debug` (optional flag): verbose logging + log file in `logs/` — see `README_extended.md`.

Output is written to `metadata/<output filename>` next to the script (or
`--output_dir`). If it already exists, the script stops — add `--force`
to overwrite it. The script never asks questions; unknown file extensions
get fallback values and are listed in a warning at the end.

## Use the result in SDL

- **New experiment:** SDL → Create → Experiment Bulk → select the generated metadata file → then upload data via Upload.
- **Update existing:** re-run the generator → re-import via Edit Bulk.

Full details (README format, authors, descriptions, coverage, `--debug`, admin options): see `README_extended.md`.
