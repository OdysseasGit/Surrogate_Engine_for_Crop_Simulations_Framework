<!--
SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos

SPDX-License-Identifier: CC-BY-SA-4.0
-->

# Plugin overview

This page is meant as a quick orientation guide to the plugin. It gives a
high-level view of the workflow, points out the main building blocks in the
repository, and shows how inputs and outputs move through the system. If you
are opening the project for the first time, this is a good place to get the
lay of the land before going deeper into setup details or the API reference.

## What does this plugin do

1. **Input selection via Solr facets**
   A run starts with a small set of FREVA parameters such as `project`,
   `product`, `experiment`, and `year`. From there, the plugin looks up the
   matching forcing data through `freva_client.databrowser(...)`, using the Solr-backed
   Databrowser as the search layer.
2. **Preprocessing into run cache**
   Once the inputs are found, they are prepared inside a dedicated
   preprocessing folder in the FREVA cache. This gives the model a predictable,
   consistent set of files to work with for each run.
3. **Model inference + postprocessing**
   The prepared weather data are then passed through the SECSF TensorFlow
   model. The resulting prediction is written to NetCDF and enriched with
   CF-friendly metadata so the output is easier to inspect and reuse.
4. **Index results back into the Databrowser**
   If desired, the generated NetCDF can be indexed back into Solr. That way,
   the output of the plugin becomes searchable again through the Databrowser,
   just like the original forcing data.

## Repository layout

- `secsf_wrapper.py`
  The FREVA-facing wrapper. It defines the plugin parameters, resolves inputs
  through the Databrowser, prepares the runtime environment, and handles result
  indexing.
- `src/secsf/compute_secs.py`
  A lightweight runner script that reads `out.json`, calls
  `pipeline.feed_secs(...)`, and writes the resulting output path back for
  the wrapper.
- `src/secsf/pipeline.py`
  The core SECSF workflow. This is where preprocessing, feature preparation,
  TensorFlow inference, masking, and NetCDF writing are coordinated.
- `src/secsf/module_guardrail_preprocess_era5_plugin.py`
  Helper routines dedicated to ERA5 preprocessing.
- `src/secsf/module_guardrail_preprocess_eobs_plugin.py`
  Helper routines dedicated to E-OBS preprocessing.
- `src/secsf/module_add_metadata_plugin.py`
  Metadata utilities used to enrich the final NetCDF output.
- `plugin-env.yml` + `Makefile`
  The environment specification and convenience commands for building the local
  `./plugin_env`.
- `src/secsf/config.yml`
  Project-specific absolute paths needed by the pipeline, such as the land-sea
  mask, the XCES E-OBS reference file, and AI model info (filepath, name)

## Input parameters

- `year` (mandatory)
- `project` (mandatory) — `reanalysis` (ERA5) or `user-b381971` (for the 0.25deg E-OBS)
- `product` (mandatory) — `reanalysis` (ERA5) or `grid` (E-OBS)
- `experiment` (mandatory) — `era5` or `eobs`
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

The wrapper adjusts the expected variable names depending on the chosen
experiment:

- **ERA5 (`experiment=era5`)**: `pr`, `tasmax`, `tasmin`
- **E-OBS (`experiment=eobs`)**: `rr`, `tx`, `tn`

### Configuration file: `plugin-paths.yml`

`pipeline.py` and the E-OBS preprocessing module read `plugin-paths.yml` to
locate a few fixed resources used during the workflow:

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

In the current wrapper, `product_arg` is set to `secsf_<experiment>`, so the indexed
products appear with names such as:

- `reanalysis.secsf_era5`
- `user-b381971.secsf_eobs`
