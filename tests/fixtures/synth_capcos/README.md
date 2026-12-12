# synth_capcos – synthetic example experiment

Small synthetic experiment modelled on TA_CapCosSC-HPC (SeisSol runs of a
Sumatra-like megathrust scenario). All data files are empty - it only shows
how the SDL Metadata Generator assigns descriptions.

```yaml
name: "synth_capcos"
description: "Synthetic example experiment with two SeisSol runs, modelled on TA_CapCosSC-HPC."
author: ["36"]
version: "1.0.0"
keywords: ["seissol", "example"]

simulations:
  # patterns for top-level folders: one rule per Phi value
  "Phi03_*": "Simulation results with Phi03 ({simulation})"
  "Phi07_*": "Simulation results with Phi07 ({simulation})"

datasets:
  # extension only - least precise, used when nothing better matches
  ".sh": "{simulation}: Slurm batch scheduling script"
  ".out": "{simulation}: Slurm batch scheduling output (STDOUT)"
  ".err": "{simulation}: Slurm batch scheduling output (STDERR)"
  ".par": "{simulation}: SeisSol main parameter file"
  ".yaml": "{simulation}: SeisSol material/stress parameters"
  ".xdmf": "{simulation}: SeisSol xdmf output to read hdf5"
  ".h5": "{simulation}: SeisSol hdf5 output"
  ".csv": "{simulation}: table in {parent}"

  # same extension, different folder: input/ vs output/
  "input/*.csv": "{simulation}: input table (receiver stations)"
  "output/*.csv": "{simulation}: SeisSol output table"

  # {parent}: one rule for all figure folders, the folder name goes into the text
  "figures_*/*.png": "{simulation}: figure ({parent})"

  # whole folder: every file in mesh/ (beats ".h5", 4 vs 3 characters)
  "mesh/*": "{simulation}: mesh"

  # file name patterns - more precise than the folder rules above
  "*-miniSeissol.csv": "{simulation}: technical output"
  "*_cell.h5": "{simulation}: stress field volume output (cell-centered)"
  "*-surface_cell.h5": "{simulation}: surface output (cell-centered)"
  "*-fault_cell.h5": "{simulation}: fault output (cell-centered)"
  "*-fault.xdmf": "{simulation}: fault output"

  # exact file name
  "README.md": "Overview of the experiment"

file_types:
  # one of: input, output, product (Data product), input_parameter
  # "*" = default for every file no more precise pattern matches
  "*": "output"
  ".sh": "input"
  ".par": "input"
  ".yaml": "input"
  ".md": "input"
  ".csv": "product"
  # whole folder: everything in input/ is input ...
  "input/*": "input"
  # ... except the csv files there (more precise: 9 vs 5 characters)
  "input/*.csv": "product"
```
