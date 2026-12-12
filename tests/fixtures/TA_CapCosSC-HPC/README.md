# Exp.266 TA_CapCosSC-HPC

Geo-INQUIRE TA Project CapCosSC-HPC (C2-TA2-531-1-2, Elizabeth Madden, San José State University). Result datasets for a suite of megathrust earthquake scenarios based on the 2004 Sumatra-Andaman earthquake. Initial conditions for these scenarios vary in the amount of pore fluid pressure and how it is distributed with depth, the relative magnitudes of the principal stresses, and initial stress heterogeneity. As a result, the modeled earthquakes vary in magnitude, average stress drop magnitude, the distribution of stress drop along the main fault, and locations of peak slip and slip rate. Generated with SeisSol on Leonardo@CINECA.

Authors:
  Elizabeth Madden
  Thomas Ulrich
  Christadler Iris
  Gabriel Alice-Agnes

Organization:
  LMU
  San José State University (add)
  
Project:
  Geo-INQUIRE (is funding)
    
Creator:
  Iris
    
Collaborators:
  Betsy (editor)
  Fynn (editor)
    
Keywords:
  seissol, geo-inquire, ta, capcossc-hpc, leonardo, numerical simulation
    
2004 Sumatra-Andaman EQ
spatial+temporal coverage might already be in the data (SDL is down)
 
spatial coverage:
  centroid: 
  
temporal coverage:
  start: 
  end: 

License:
  CC-BY-4.0


---

The block below is machine-readable and is used by the SDL Metadata
Generator to build the experiment's metadata.json. `name`, `description`,
`author` and `version` are required; every other top-level key (e.g.
`keywords`, `path`) is passed through into metadata.json as-is, except the
optional sections `simulations`, `datasets` and `coverage`.

```yaml
name: "TA_CapCosSC-HPC"
description: "Geo-INQUIRE TA Project CapCosSC-HPC (C2-TA2-531-1-2, Elizabeth Madden, San José State University). Result datasets for a suite of megathrust earthquake scenarios based on the 2004 Sumatra-Andaman earthquake. Initial conditions for these scenarios vary in the amount of pore fluid pressure and how it is distributed with depth, the relative magnitudes of the principal stresses, and initial stress heterogeneity. As a result, the modeled earthquakes vary in magnitude, average stress drop magnitude, the distribution of stress drop along the main fault, and locations of peak slip and slip rate. Generated with SeisSol on Leonardo@CINECA."
author: ["68", "81", "36", "82"]
version: "1.0.0"
keywords: ["seissol", "geo-inquire", "ta", "capcossc-hpc", "leonardo", "numerical simulation"]

simulations:
  # description of each top-level folder (patterns with "*" allowed)
  "Phi03_scen4_32829263": "Simulation Results for Scenario4 with Phi03"
  "Phi03_scen6_32911609": "Simulation Results for Scenario6 with Phi03"
  "Phi07_Scen4_32606199": "Simulation Results for Scenario4 with Phi07"
  "Phi07_Scen6_32765192": "Simulation Results for Scenario6 with Phi07"

datasets:
  # description of each file - the most precise matching pattern wins,
  # so ".h5" is only used for .h5 files no longer pattern below matches
  ".sh": "{simulation}: Slurm batch scheduling script"
  ".err": "{simulation}: Slurm batch scheduling output (STDERR)"
  ".out": "{simulation}: Slurm batch scheduling output (STDOUT)"
  ".par": "{simulation}: SeisSol main parameter file (draws in .yaml files)"
  ".yaml": "{simulation}: Additional SeisSol parameter files"
  ".xdmf": "{simulation}: SeisSol xdmf output to read hdf5"
  ".h5": "{simulation}: SeisSol hdf5 output"
  ".csv": "{simulation}: SeisSol output"
  # SeisSol output: <prefix>_{cell|vertex}.h5 (volume),
  # <prefix>-{surface|fault}_{cell|vertex}.h5, <prefix>-{surface|fault}.xdmf
  "*_cell.h5": "{simulation}: stress field volume output (cell-centered)"
  "*_vertex.h5": "{simulation}: stress field volume output (vertex-centered)"
  "*-surface_cell.h5": "{simulation}: surface output (cell-centered)"
  "*-surface_vertex.h5": "{simulation}: surface output (vertex-centered)"
  "*-fault_cell.h5": "{simulation}: fault output (cell-centered)"
  "*-fault_vertex.h5": "{simulation}: fault output (vertex-centered)"
  "*-fault.h5": "{simulation}: fault output"
  "*-surface.xdmf": "{simulation}: surface output"
  "*-fault.xdmf": "{simulation}: fault output"
  "*-receiver-*": "{simulation}: receiver output"
  "*-miniSeissol.csv": "{simulation}: technical output"


file_types:
  # file type of each file - same patterns as "datasets"; one of:
  # input, output, product (Data product), input_parameter
  ".sh": "input"
  ".par": "input"
  ".yaml": "input"
  ".md": "input"
  ".err": "output"
  ".out": "output"
  ".xdmf": "output"
  ".h5": "output"
  ".csv": "product"

coverage:
  # Optional spatial/temporal coverage. By default (no "target" given) it
  # is attached to every generated dataset entry ("all"); give an explicit
  # "target" to attach it to exactly one dataset instead. "temporal" and
  # "spatial" are each optional on their own - remove the whole "coverage"
  # section if you don't need it at all.
  temporal: {start: 2004-12-26, end: 2004-12-26}
  spatial:
    centroid: {lat: 3.3, lon: 96.0}
    #polygon: "POLYGON((141.0 35.5, 145.0 35.5, 145.0 40.5, 141.0 40.5, 141.0 35.5))"  # optional
  target: all  # optional, default shown - or a specific dataset filename, e.g. README.md
```