<!--
SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos

SPDX-License-Identifier: CC-BY-SA-4.0
-->

# SECSF

[![CI](https://gitlab.dkrz.de/bm1159/plugins4freva/secsf/badges/main/pipeline.svg)](https://gitlab.dkrz.de/bm1159/plugins4freva/secsf/-/pipelines?page=1&scope=all&ref=main)
[![Code coverage](https://gitlab.dkrz.de/bm1159/plugins4freva/secsf/badges/main/coverage.svg)](https://gitlab.dkrz.de/bm1159/plugins4freva/secsf/-/graphs/main/charts)
[![Docs](https://img.shields.io/badge/docs-Passed-green.svg)](https://bm1159.gitlab-pages.dkrz.de/plugins4freva/secsf/docs/)
<!-- [![Functional](https://img.shields.io/badge/Functional-Test-brown.svg)](https://bm1159.gitlab-pages.dkrz.de/plugins4freva/secsf/func_test/) -->
[![Production](https://img.shields.io/badge/Production-Test-ff33fc.svg)](https://bm1159.gitlab-pages.dkrz.de/plugins4freva/secsf/prod_test/)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
[![Imports: isort](https://img.shields.io/badge/%20imports-isort-%231674b1?style=flat&labelColor=ef8336)](https://pycqa.github.io/isort/)
[![PEP8](https://img.shields.io/badge/code%20style-pep8-orange.svg)](https://www.python.org/dev/peps/pep-0008/)
<!-- [![Checked with mypy](http://www.mypy-lang.org/static/mypy_badge.svg)](http://mypy-lang.org/) -->
[![REUSE status](https://api.reuse.software/badge/gitlab.dkrz.de/bm1159/plugins4freva/secsf)](https://api.reuse.software/info/gitlab.dkrz.de/bm1159/plugins4freva/secsf)

This repository contains a **FREVA plugin** that runs the **SECSF** surrogate crop model (maize) using **daily ERA5** or **daily E-OBS** forcing data selected from the **FREVA Databrowser (Solr)**. The plugin is designed to be executed via the **DKRZ ClimXtreme FREVA portal** (dropdowns backed by Solr facets) and is also runnable via the FREVA CLI.

## What this plugin does

1. **Input selection via Solr facets**
   Users select `project`, `product`, `experiment`, and `year` (plus optional cache/output choices). The plugin resolves the required forcing files via `freva.databrowser(...)` (Solr-backed search).
2. **Preprocessing into run cache**
   The plugin creates a preprocessing folder inside the FREVA cache and writes preprocessed forcing files there.
3. **Model inference + postprocessing**
   Runs the SECSF TensorFlow model, creates a NetCDF output, and adds CF-friendly metadata.
4. **Index results back into the Databrowser**
   The plugin can ingest the produced NetCDF into Solr so results are searchable in the Databrowser.

## Repository layout

- `secsf_wrapper.py`
  FREVA plugin wrapper (Solr facet parameters, databrowser file resolution, environment wiring, and output indexing).
- `src/secsf/compute_secs.py`
  Runner script: reads `out.json`, calls `pipeline.feed_secs(...)`, and writes back the produced output path.
- `src/secsf/pipeline.py`
  The SECSF pipeline: preprocessing call, lag-feature construction, TF inference, masking, NetCDF writing.
- `src/secsf/module_guardrail_preprocess_era5_plugin.py`
  ERA5 preprocessing.
- `src/secsf/module_guardrail_preprocess_eobs_plugin.py`
  E-OBS preprocessing.
- `src/secsf/module_add_metadata_plugin.py`
  Adds global and variable-level metadata to output NetCDF.
- `plugin-env.yml` + `Makefile`
  Reproducible conda/mamba environment build for `./plugin_env`.
- `src/secsf/config.yml`
  Absolute paths required by the pipeline (land-sea mask, XCES E-OBS reference file),
  and AI model info (filepath, name).

## Input parameters:

- `year` (mandatory)
- `project` (mandatory, Solrfield) — `reanalysis` (ERA5) or `user-b381971` (for the 0.25deg E-OBS)
- `product` (mandatory, Solrfield) —  `reanalysis` (ERA5) or `grid` (E-OBS)
- `experiment` (mandatory, Solrfield) — `era5` or `eobs`
- `crop_type` (mandatory) — crop type specific SECSF surrogate model (e.g. SECS4M for maize)
- `cachedir` (optional; default `$USER_CACHE_DIR`)
- `outputdir` (optional; default `$USER_OUTPUT_DIR/$SYSTEM_DATETIME`)
- `cacheclear` (optional; default `True`)
- `linkmydata` (optional; default `False`)

> ⚠️ **Note:** ⚠️
>
> #### currently the plugin only works with these 2 datasets:
> - ERA5
> - 0.25deg version of EOBS indexed under `project=user-b381971`
>
> The SECSF model can handle input datasets with spatial resolution of 0.25 degrees
> or coarser, **but not finer resolutions.**
>
> Due to the training setup, the supported input domain is the extended European
> region, roughly spanning longitudes 20°W to 67°E and latitudes 25°S to 80°N.


### Variable mapping
The wrapper resolves different variable names depending on experiment:

- **ERA5 (`experiment=era5`)**: `pr`, `tasmax`, `tasmin`
- **E-OBS (`experiment=eobs`)**: `rr`, `tx`, `tn`

## Configuration file: `plugin-paths.yml`

`pipeline.py` and the E-OBS preprocessing module read `plugin-paths.yml` to locate:

- `lsm`: land-sea mask NetCDF (used for masking output)
- `eobs_xces`: reference E-OBS file (defines the spatial window for cropping)


## Output products and Databrowser indexing

The pipeline produces one NetCDF for TWSO (Total Weight of Storage Organs), typically:
`<outputdir>/<year>_TWSO_SECSF_<experiment>.nc`

> ⚠️ **Note:** ⚠️
>
> The output domain is a cropped European window:
>
> | dataset | (lon_min, lon_max, lat_min, lat_max) |
> |---|---|
> | EOBS | (-24.95, 45.45, 25.05, 71.45) |
> | ERA5 | (-20, 67, 25, 80) |

The wrapper reads the produced path from `result_path.txt` (written by `compute_secs.py`)
and calls `add_output_to_databrowser(...)` to index the result in Solr.

### How outputs appear in Solr
When indexing via `add_output_to_databrowser`, FREVA enforces:
- **project**: `user-<$USER>`
- **product**: constructed as `<input_project>.<product_arg>`
- **realm**: the plugin name (derived from the wrapper class name)
- **version**: derived from the FREVA history rowid

In the current wrapper, `product_arg` is set to `secsf_<experiment>` so you will see products like:
- `reanalysis.secsf_era5`
- `user-b381971.secsf_eobs`


## Connection and Module Loading

To connect to the server and load the necessary modules for the project, use the following commands:

```bash
ssh <user-id>@levante.dkrz.de
module load clint <project-module>
```

> **Note**
>
> To find module of your project, you can use get the list of all
> avaiable modules via `module avail`.


## Integrating SECSF as a Plugin

To integrate SECSF into your Freva instance, follow these steps:

1. **Clone the Plugin Repository:**

    Navigate to the appropriate directory and clone the repository using the following commands:

    ```bash
    cd <project-dir>/plugins
    git clone https://gitlab.dkrz.de/bm1159/plugins4freva/secsf.git
    ```

    > **Note**
    >
    > One easy way to find the `<project-dir>` that you logged in,
    > is using the following lines:

    ```bash
    $ module load clint <project-module>
    $ ipython

    In [1]: from evaluation_system.model.user import User

    In [2]: user = User()

    In [3]: user.getUserBaseDir()
    Out[3]: <project-dir>
    ```

2. **Install Prerequisites:**

    After cloning the repository, install the required packages:

    ```bash
    cd secsf
    make env
    ```

    The compute step runs inside a local environment located at `./plugin_env` (relative
    to the wrapper). The wrapper prepends `plugin_env/bin` to `PATH` and `plugin_env/lib`
    to `LD_LIBRARY_PATH` before calling the compute script.

    The environment spec is in `plugin-env.yml` (TensorFlow 2.7, numpy<1.24, xarray,
    netcdf4, cdo/python-cdo, pyyaml, etc.).



3. **Configure the Freva Instance:**

    Use the following export command to make the plugin available in your Freva instance:

    ```bash
    module load clint <freva_instance e.g. xces>
    export EVALUATION_SYSTEM_PLUGINS=<project-dir>/secsf,secsf_wrapper
    freva plugin -l
    ```

Now, the plugin is ready to be used in your Freva instance.

## Running the plugin (CLI)

The plugin parameters are `key=value`:

- ERA5 example:
    ```bash
    freva plugin secsf year=2001 project=reanalysis product=reanalysis experiment=era5
    ```

- E-OBS example:
    ```bash
    freva plugin secsf year=2001 project=user-b381971 product=grid experiment=eobs
    ```


## Development and contribution

To use this in a development setup, clone the [source code](https://gitlab.dkrz.de/bm1159/plugins4freva/secsf.git) from
gitlab, install the tool and make your changes:

```bash
git clone https://gitlab.dkrz.de/bm1159/plugins4freva/secsf.git
cd secsf
make env
```

More detailed installation instructions my be found in the [docs](https://secs-585452.gitlab-pages.dkrz.de/docs/setup.html).

For more information on how to contribute to the plugin as well as important details
regarding standards and license management check the [contributing guide](https://secs-585452.gitlab-pages.dkrz.de/docs/contributing.html).


## Technical note

This package has been generated from the template
[Freva Plugin Template](https://gitlab.dkrz.de/freva/plugins4freva/freva-plugin-template).

See the template repository for instructions on how to update the skeleton for
this package.


## License information

The plugin code and configuration are currently managed as proprietary via
`LicenseRef-Proprietary`, while documentation-oriented files are managed under
`CC-BY-4.0`.

The NetCDF metadata written by the plugin currently contains
`GPL-3.0-or-later`. See [`module_add_metadata_plugin.py`](./src/secsf/module_add_metadata_plugin.py)
for the exact metadata template.

## Contact

**Odysseas Vlachopoulos**
odysseas.vlachopoulos@zeu.uni-giessen.de
