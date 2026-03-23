<!--
SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos

SPDX-License-Identifier: CC-BY-4.0
-->

# General overview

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
   The prepared weather data are then passed through the SECS4M TensorFlow
   model. The resulting prediction is written to NetCDF and enriched with
   CF-friendly metadata so the output is easier to inspect and reuse.
4. **Index results back into the Databrowser**
   If desired, the generated NetCDF can be indexed back into Solr. That way,
   the output of the plugin becomes searchable again through the Databrowser,
   just like the original forcing data.

## Repository layout

- `secs4m_wrapper.py`
  The FREVA-facing wrapper. It defines the plugin parameters, resolves inputs
  through the Databrowser, prepares the runtime environment, and handles result
  indexing.
- `src/secs4m/compute_secs4m.py`
  A lightweight runner script that reads `out.json`, calls
  `pipeline.feed_secs4m(...)`, and writes the resulting output path back for
  the wrapper.
- `src/secs4m/pipeline.py`
  The core SECS4M workflow. This is where preprocessing, feature preparation,
  TensorFlow inference, masking, and NetCDF writing are coordinated.
- `src/secs4m/module_guardrail_preprocess_era5_plugin.py`
  Helper routines dedicated to ERA5 preprocessing.
- `src/secs4m/module_guardrail_preprocess_eobs_plugin.py`
  Helper routines dedicated to E-OBS preprocessing.
- `src/secs4m/module_add_metadata_plugin.py`
  Metadata utilities used to enrich the final NetCDF output.
- `plugin-env.yml` + `Makefile`
  The environment specification and convenience commands for building the local
  `./plugin_env`.
- `plugin-paths.yml`
  Project-specific absolute paths needed by the pipeline, such as the land-sea
  mask and the XCES E-OBS reference file.

## Inputs and Solr facet parameters

The portal and CLI expose Solr facets through `SolrField(...)` parameters in
the wrapper. In practice, these are the main inputs you provide when launching
a run:

- `year` (mandatory)
- `project` (mandatory) — typically `reanalysis` (ERA5) or `observations` (E-OBS)
- `product` (mandatory) — typically `reanalysis` (ERA5) or `grid` (E-OBS)
- `experiment` (mandatory) — `era5` or `eobs`
- `cachedir` (optional; default `$USER_CACHE_DIR`)
- `outputdir` (optional; default `$USER_OUTPUT_DIR/$SYSTEM_DATETIME`)
- `cacheclear` (optional; default `True`)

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

Each run produces one NetCDF file, typically named:
`<outputdir>/<year>_TWSO_SECS4M_<experiment>.nc`

The wrapper reads the final path from `result_path.txt` written by
`compute_secs4m.py` and can then call `add_output_to_databrowser(...)` to push
the result back into Solr.

### How outputs appear in Solr

When indexing via `add_output_to_databrowser`, FREVA applies a few naming
conventions:

- **project**: `user-<unix_user>` (e.g. `user-b381971`)
- **product**: constructed as `<input_project>.<product_arg>`
- **realm**: the plugin name (derived from the wrapper class name)
- **version**: derived from the FREVA history rowid

In the current wrapper, `product_arg` is set to `secs4m_<experiment>`, so the indexed
products appear with names such as:

- `reanalysis.secs4m_era5`
- `observations.secs4m_eobs`
