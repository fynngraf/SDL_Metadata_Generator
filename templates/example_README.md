# exp.NewExperiment: Short Title

Free-text description of the experiment for human readers. This part is
NOT parsed by the generator - write whatever is useful for someone
browsing the raw data (background, related publication, contact person,
...).

---

The block below is machine-readable and is used by the SDL Metadata
Generator to build the experiment's metadata.json. `name`, `description`,
`author` and `version` are required; every other top-level key (e.g.
`keywords`, `path`) is passed through into metadata.json as-is, except the
sections `simulations`, `datasets`, `file_types` and `coverage`.
`file_types` is required, the others are optional - remove any of them you
don't need. Write `version` in quotes (`"1.10"`, not `1.10`) and
do not use `authors` or `versions` as keys - the generator builds those
itself. Put every pattern and description in quotes.

```yaml
name: "NewExperiment"
description: "One or two sentences describing what this experiment is about."
author: ["36", "82"]
version: "1.0.0"
keywords: ["seissol", "example"]

simulations:
  # Description of each top-level run/model folder ("*" = any characters).
  "run1": "Rupture model run1"
  "run2": "Rupture model run2"

datasets:
  # Description of each file. The key is a pattern for the file name
  # ("*" = any characters, ".h5" = "*.h5"), optionally with the folder
  # directly above the file in front ("seissol_param/*"). If several
  # patterns match, the most precise one (most characters besides "*")
  # wins - the order of this list does not matter. Note: "seissol_param/*"
  # is more precise than ".par", so all files in seissol_param/ get
  # "Input files"; use "seissol_param/*.par" for an exception.
  # {simulation} = top-level folder, {parent} = folder directly above.
  ".sh": "{simulation}: Slurm batch scheduling script"
  ".par": "{simulation}: SeisSol main parameter file"
  ".yaml": "{simulation}: Additional SeisSol parameter files"
  ".xdmf": "{simulation}: SeisSol xdmf info to use bin data from .h5 files"
  ".h5": "{simulation}: SeisSol hdf5 file"
  "seissol_param/*": "{simulation}: Input files"
  "Mesh/*": "Mesh-related output"
  # SeisSol output files that share an extension but differ in the name:
  # <prefix>_{cell|vertex}.h5 (volume), <prefix>-{surface|fault}_{cell|vertex}.h5,
  # <prefix>-{surface|fault}.xdmf
  "*_cell.h5": "{simulation}: stress field volume output (cell-centered)"
  "*_vertex.h5": "{simulation}: stress field volume output (vertex-centered)"
  "*-surface_cell.h5": "{simulation}: surface output (cell-centered)"
  "*-surface_vertex.h5": "{simulation}: surface output (vertex-centered)"
  "*-fault_cell.h5": "{simulation}: fault output (cell-centered)"
  "*-fault_vertex.h5": "{simulation}: fault output (vertex-centered)"
  "*-surface.xdmf": "{simulation}: surface output"
  "*-fault.xdmf": "{simulation}: fault output"
  "*-receiver-*": "{simulation}: receiver output"
  "*-miniSeissol.csv": "{simulation}: technical output"

file_types:
  # Required: the SDL file type of each file, one of
  #   input, output, product (shown as "Data product"), input_parameter
  # Same patterns and rules as "datasets" (most precise pattern wins).
  # Every file must get a type - otherwise the run stops and lists the
  # files without one. "*" sets a default for all remaining files.
  "*": "output"
  ".sh": "input"
  ".par": "input"
  ".yaml": "input"
  ".md": "input"
  "seissol_param/*": "input"
  ".csv": "product"

coverage:
  # Optional spatial/temporal coverage. By default (no "target" given) it
  # is attached to every generated dataset entry ("all"); give an explicit
  # "target" to attach it to exactly one dataset instead. "temporal" and
  # "spatial" are each optional on their own - remove the whole "coverage"
  # section if you don't need it at all.
  temporal: {start: 2011-03-11, end: 2011-03-11}
  spatial:
    centroid: {lat: 38.3, lon: 142.4}
    polygon: "POLYGON((141.0 35.5, 145.0 35.5, 145.0 40.5, 141.0 40.5, 141.0 35.5))"  # optional
  target: all  # optional, default shown - or a dataset path or unique file name, e.g. README.md
```
