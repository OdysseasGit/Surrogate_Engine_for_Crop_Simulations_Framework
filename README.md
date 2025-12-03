# SECS4M Freva Plugin

Freva plugin wrapper for the **SECS4M** (Surrogate Engine for Crop Simulations for Maize) model.  
It provides a reproducible way to run the SECS4M surrogate crop model inside the Freva framework using ERA5 and E-OBS input data.

This repository contains:

- The Freva plugin definition (`Secs4MPlugin`)
- The small runner script that reads a JSON config and calls the SECS4M pipeline
- Helper scripts / Slurm templates to run the plugin on the DKRZ/XCES environment

---

## Overview

The plugin:

1. Receives user parameters from Freva (year, experiment, input files, output directory).
2. Writes a temporary JSON configuration file.
3. Spawns a **local conda environment** (`plugin_env`) to run the SECS4M core.
4. Calls `compute_secs4m.py`, which:
   - Loads the JSON config.
   - Calls `pipeline.feed_secs4m(...)` with the given year, experiment, input filepaths and output directory.
5. Writes the model output (NetCDF) into the Freva-managed result directory.

Typical use cases:

- Run SECS4M for a single year using **ERA5** daily forcing.
- Run SECS4M using **E-OBS** gridded observations as input.
- Submit many years / experiments on a cluster using Slurm.

---

## Repository Structure

The key components are:

- `secs4m_wrapper.py`  
  Freva plugin wrapper. Defines the `Secs4MPlugin` class, parameter interface, environment setup, and call into the SECS4M core.

- `src/compute_secs4m.py`  
  Small command-line script that:
  - Reads a JSON config file.
  - Extracts `year`, `experiment_name`, `filepaths`, `predictions_dir`.
  - Calls `pipeline.feed_secs4m(...)` and prints the resulting output file.

- `pipeline.py`  
  Provides the `feed_secs4m` function that runs the actual SECS4M pipeline (pre-processing, inference, post-processing).  
  *(Not shown here in detail, but expected to live alongside `compute_secs4m.py`.)*

- `plugin_env/`  
  Local conda environment used by the plugin (Python, TensorFlow / PyTorch, xarray, etc.).  
  This directory is *not* meant to be tracked by git.

- `README.md`  
  This file.

Additional files/scripts (recommended):

- `run_secs4m.slurm`  
  Slurm batch script template to run the plugin on DKRZ with ERA5/E-OBS input.
- `.gitignore`  
  To avoid committing large data (NetCDF files, logs, envs, etc.).

---

## Freva Plugin Interface

The plugin is implemented as:

```python
class Secs4MPlugin(plugin.PluginAbstract):
    """Freva wrapper for the SECS4M pipeline (using local conda env)."""
```

### Parameters

Defined via `__parameters__`:

- `year` (`Integer`, mandatory)  
  Year to emulate (e.g. `1995`).

- `experiment_name` (`String`, mandatory, default: `"era5"`)  
  Name of the dataset/experiment, e.g.:
  - `"era5"`
  - `"eobs"`

- `pr_file` (`File`, mandatory)  
  Path to daily precipitation NetCDF (variable `pr`).

- `tasmin_file` (`File`, mandatory)  
  Path to daily minimum temperature NetCDF (`tasmin`).

- `tasmax_file` (`File`, mandatory)  
  Path to daily maximum temperature NetCDF (`tasmax`).

- `outputdir` (`Directory`, mandatory, default: `$USER_OUTPUT_DIR`)  
  Base output directory for the SECS4M result NetCDF.  
  Freva will create a run-specific subdirectory inside this base (e.g. `.../predictions_era5/943678/`).

---

## How It Works Internally

1. **Freva → plugin**

   Freva passes a `config_dict` to `Secs4MPlugin.run_tool(...)`, containing the values for the parameters above.

2. **Plugin → JSON config**

   The plugin collects:

   - `year`
   - `experiment_name`
   - `filepaths = [pr_file, tasmin_file, tasmax_file]`
   - `predictions_dir = outputdir`

   and writes a temporary JSON file like:

   ```json
   {
     "year": 2001,
     "experiment_name": "era5",
     "filepaths": [
       "/path/to/pr.nc",
       "/path/to/tasmin.nc",
       "/path/to/tasmax.nc"
     ],
     "predictions_dir": "/base/outputdir/943678"
   }
   ```

3. **Environment setup**

   The plugin constructs a local environment:

   - Locates `plugin_env` next to the wrapper.
   - Prepends `plugin_env/bin` to `PATH` so that `python` refers to the local env.
   - Prepends `plugin_env/lib` to `LD_LIBRARY_PATH` so compiled libs (e.g. TF) are found.

4. **Call SECS4M core**

   The plugin then runs:

   ```bash
   python src/compute_secs4m.py /path/to/tmp_config.json
   ```

5. **SECS4M pipeline**

   `compute_secs4m.py`:

   - Loads the JSON.
   - Calls `feed_secs4m(...)`.
   - Prints the location of the created result file.

6. **Freva output**

   Finally, the plugin returns `self.prepare_output(outputdir)`, making the run’s result directory visible to Freva’s result browser.

---

## Environment & Dependencies

This setup assumes a Freva-enabled environment (e.g. DKRZ with XCES modules). Typical usage:

```bash
module load clint xces
```

and a local conda env:

```bash
# from /work/.../SECS4M_PLUGIN
conda create -p plugin_env python=3.11  # example
conda activate ./plugin_env
# install required Python packages for SECS4M here
```

> **Note:** Exact package versions are project-specific and should be documented in an `environment.yml` or `requirements.txt` if available.

---

## Freva Integration

To make the plugin visible to Freva, set:

```bash
export EVALUATION_SYSTEM_PLUGINS=/work/bb1152/b381971/SECS4M_PLUGIN,secs4m_wrapper
```

where:

- `/work/bb1152/b381971/SECS4M_PLUGIN` is the directory containing `secs4m_wrapper.py`.
- `secs4m_wrapper` is the module name (filename without `.py`) which defines `Secs4MPlugin`.

You can then list the plugin via Freva:

```bash
freva plugin Secs4MPlugin --help
```

---

## Usage Examples

### 1. Command-line (ERA5)

Interactive example:

```bash
module load clint xces
export EVALUATION_SYSTEM_PLUGINS=/work/bb1152/b381971/SECS4M_PLUGIN,secs4m_wrapper

freva plugin Secs4MPlugin \
  year=2001 \
  experiment_name=era5 \
  pr_file=/work/bm1159/XCES/data4xces/reanalysis/reanalysis/ECMWF/IFS/ERA5/day/atmos/pr/r1i1p1/pr_day_reanalysis_era5_r1i1p1_20010101-20011231.nc \
  tasmin_file=/work/bm1159/XCES/data4xces/reanalysis/reanalysis/ECMWF/IFS/ERA5/day/atmos/tasmin/r1i1p1/tasmin_day_reanalysis_era5_r1i1p1_20010101-20011231.nc \
  tasmax_file=/work/bm1159/XCES/data4xces/reanalysis/reanalysis/ECMWF/IFS/ERA5/day/atmos/tasmax/r1i1p1/tasmax_day_reanalysis_era5_r1i1p1_20010101-20011231.nc \
  outputdir=/work/bb1152/b381971/SECS4M_PLUGIN/predictions_era5
```

Freva will create a run-specific subdirectory under `predictions_era5/` where the output NetCDF is stored.

### 2. Command-line (E-OBS)

```bash
module load clint xces
export EVALUATION_SYSTEM_PLUGINS=/work/bb1152/b381971/SECS4M_PLUGIN,secs4m_wrapper

freva plugin Secs4MPlugin \
  year=2001 \
  experiment_name=eobs \
  pr_file=/work/bb1152/b381971/EOBS/rr_ens_mean_0.25deg_reg_v31.0e_T12.nc \
  tasmin_file=/work/bb1152/b381971/EOBS/tn_ens_mean_0.25deg_reg_v31.0e_T12.nc \
  tasmax_file=/work/bb1152/b381971/EOBS/tx_ens_mean_0.25deg_reg_v31.0e_T12.nc \
  outputdir=/work/bb1152/b381971/SECS4M_PLUGIN/predictions_eobs
```

(In this case the input files are full-period E-OBS datasets; `year` controls the simulation year to emulate.)

### 3. Slurm Batch Example

A typical Slurm script (`run_secs4m.slurm`) can look like:

```bash
#!/bin/bash
#SBATCH --job-name=secs4m
#SBATCH --time=02:00:00
#SBATCH --partition=shared
#SBATCH --account=bb1152
#SBATCH --output=secs4m_%j.out
#SBATCH --error=secs4m_%j.err

set -eo pipefail

YEAR=2001
EXPERIMENT="era5"  # or "eobs"

module load clint xces
export EVALUATION_SYSTEM_PLUGINS=/work/bb1152/b381971/SECS4M_PLUGIN,secs4m_wrapper

# Choose input files based on experiment
if [[ "${EXPERIMENT}" == "era5" ]]; then
  PR_FILE="/work/bm1159/XCES/data4xces/reanalysis/reanalysis/ECMWF/IFS/ERA5/day/atmos/pr/r1i1p1/pr_day_reanalysis_era5_r1i1p1_${YEAR}0101-${YEAR}1231.nc"
  TASMIN_FILE="/work/bm1159/XCES/data4xces/reanalysis/reanalysis/ECMWF/IFS/ERA5/day/atmos/tasmin/r1i1p1/tasmin_day_reanalysis_era5_r1i1p1_${YEAR}0101-${YEAR}1231.nc"
  TASMAX_FILE="/work/bm1159/XCES/data4xces/reanalysis/reanalysis/ECMWF/IFS/ERA5/day/atmos/tasmax/r1i1p1/tasmax_day_reanalysis_era5_r1i1p1_${YEAR}0101-${YEAR}1231.nc"
elif [[ "${EXPERIMENT}" == "eobs" ]]; then
  PR_FILE="/work/bb1152/b381971/EOBS/rr_ens_mean_0.25deg_reg_v31.0e_T12.nc"
  TASMIN_FILE="/work/bb1152/b381971/EOBS/tn_ens_mean_0.25deg_reg_v31.0e_T12.nc"
  TASMAX_FILE="/work/bb1152/b381971/EOBS/tx_ens_mean_0.25deg_reg_v31.0e_T12.nc"
else
  echo "Unsupported EXPERIMENT='${EXPERIMENT}'" >&2
  exit 1
fi

OUT_BASE="/work/bb1152/b381971/SECS4M_PLUGIN"
OUTPUTDIR="${OUT_BASE}/predictions_${EXPERIMENT}"
mkdir -p "${OUTPUTDIR}"

freva plugin Secs4MPlugin \
  year="${YEAR}" \
  experiment_name="${EXPERIMENT}" \
  pr_file="${PR_FILE}" \
  tasmin_file="${TASMIN_FILE}" \
  tasmax_file="${TASMAX_FILE}" \
  outputdir="${OUTPUTDIR}"
```

Submit with:

```bash
sbatch run_secs4m.slurm
```

---

## Output

Each Freva run produces:

- A run-specific directory under `outputdir`, typically named by an internal Freva run ID (e.g. `943678/`).
- One or more NetCDF files containing SECS4M output (e.g. total weight of storage organs / yield and related fields).

The plugin does not impose a specific filename pattern; the SECS4M pipeline determines the final output filenames.

---

## .gitignore Recommendations

To keep the repository lightweight, you should ignore:

- Local conda env:
  - `plugin_env/`
- Python artefacts:
  - `__pycache__/`, `*.pyc`
- Logs:
  - `logs/`, `*.out`, `*.err`
- Data / outputs:
  - `predictions_*/`
  - `*.nc`

Example `.gitignore` snippet:

```gitignore
plugin_env/
__pycache__/
*.pyc
logs/
*.out
*.err
predictions_*/
*.nc
```

---

## License

In NetCDF metadata, the project uses:

> GPL-3.0-or-later; see https://opensource.org/licenses/GPL-3.0

Unless otherwise stated, this repository is intended to be distributed under the **GNU General Public License v3.0 or later (GPL-3.0-or-later)**.

---

## Contact

Plugin developer:

- **Odysseas Vlachopoulos**  
- Email: `odysseas.vlachopoulos@zeu.uni-giessen.de`

For questions about the Freva integration, SECS4M pipeline, or running the plugin on DKRZ/XCES, please use the project’s issue tracker in this GitLab repository.
