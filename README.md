# SECS4M FREVA Plugin (ClimXtreme / DKRZ)

This repository contains a **FREVA plugin** that runs the **SECS4M** surrogate crop model (maize) using **daily ERA5** or **daily E-OBS** forcing data selected from the **FREVA Databrowser (Solr)**. The plugin is designed to be executed via the **DKRZ ClimXtreme FREVA portal** (dropdowns backed by Solr facets) and is also runnable via the FREVA CLI.

## What this plugin does

1. **Input selection via Solr facets**  
   Users select `project`, `product`, `experiment`, and `year` (plus optional cache/output choices). The plugin resolves the required forcing files via `freva.databrowser(...)` (Solr-backed search).
2. **Preprocessing into run cache**  
   The plugin creates a preprocessing folder inside the FREVA cache and writes preprocessed forcing files there.
3. **Model inference + postprocessing**  
   Runs the SECS4M TensorFlow model, creates a NetCDF output, and adds CF-friendly metadata.
4. **Index results back into the Databrowser**  
   The plugin can ingest the produced NetCDF into Solr so results are searchable in the Databrowser.

## Repository layout

- `secs4m_wrapper.py`  
  FREVA plugin wrapper (Solr facet parameters, databrowser file resolution, environment wiring, and output indexing).
- `src/compute_secs4m.py`  
  Runner script: reads `out.json`, calls `pipeline.feed_secs4m(...)`, and writes back the produced output path.
- `src/pipeline.py`  
  The SECS4M pipeline: preprocessing call, lag-feature construction, TF inference, masking, NetCDF writing.
- `src/module_guardrail_preprocess_era5_plugin.py`  
  ERA5 preprocessing.
- `src/module_guardrail_preprocess_eobs_plugin.py`  
  E-OBS preprocessing.
- `src/module_add_metadata_plugin.py`  
  Adds global and variable-level metadata to output NetCDF.
- `plugin-env.yml` + `Makefile`  
  Reproducible conda/mamba environment build for `./plugin_env`.
- `plugin-paths.yml`  
  Absolute paths required by the pipeline (land-sea mask, XCES E-OBS reference file).

## Inputs and Solr facet parameters (ClimXtreme portal dropdowns)

The portal (and CLI) expose Solr facets as dropdowns through `SolrField(...)` parameters in the wrapper:

- `year` (mandatory)
- `project` (mandatory) — typically `reanalysis` (ERA5) or `observations` (E-OBS)
- `product` (mandatory) — typically `reanalysis` (ERA5) or `grid` (E-OBS)
- `experiment` (mandatory) — `era5` or `eobs`
- `cachedir` (optional; default `$USER_CACHE_DIR`)
- `outputdir` (optional; default `$USER_OUTPUT_DIR/$SYSTEM_DATETIME`)
- `cacheclear` (optional; default `True`)

### Variable mapping
The wrapper resolves different variable names depending on experiment:

- **ERA5 (`experiment=era5`)**: `pr`, `tasmax`, `tasmin`
- **E-OBS (`experiment=eobs`)**: `rr`, `tx`, `tn`

## Configuration file: `plugin-paths.yml`

`pipeline.py` and the E-OBS preprocessing module read `plugin-paths.yml` to locate:

- `lsm`: land-sea mask NetCDF (used for masking output)
- `eobs_xces`: reference E-OBS file (defines the spatial window for cropping)


## Building the runtime environment (`plugin_env`)

The compute step runs inside a local environment located at `./plugin_env` (relative to the wrapper). The wrapper prepends `plugin_env/bin` to `PATH` and `plugin_env/lib` to `LD_LIBRARY_PATH` before calling the compute script.

The environment spec is in `plugin-env.yml` (TensorFlow 2.7, numpy<1.24, xarray, netcdf4, cdo/python-cdo, pyyaml, etc.).

### Build with Makefile (mamba recommended)

From the plugin root:

```bash
make            # create ./plugin_env from plugin-env.yml
make env-update # update ./plugin_env from plugin-env.yml
make clean      # remove ./plugin_env
```

If you do not have `mamba` available:

```bash
make MAMBA=conda
```

> Note: CDO must be available. The preprocessing modules raise a RuntimeError if `python-cdo`/CDO cannot be initialized.

## Running via the ClimXtreme / FREVA portal

Once the plugin is registered in the ClimXtreme portal, users run it by selecting facet dropdowns:

- Year
- Project / Product / Experiment
- (Optional) output/cache controls

The portal will execute the plugin, show logs, and expose outputs. If output indexing is enabled in the wrapper, the produced NetCDF will become searchable via the Databrowser.

## Running via CLI (for developers)

### 1) Load the FREVA instance
```bash
module load clint <freva_instance e.g. xces>
```

### 2) Register plugin for your shell (dev-mode)
```bash
export EVALUATION_SYSTEM_PLUGINS="/abs/path/to/secs4m_wrapper.py,Secs4MPlugin"
freva plugin -l
```

### 3) Run (tool parameters are `key=value`)
ERA5 example:
```bash
freva plugin Secs4MPlugin year=2001 project=reanalysis product=reanalysis experiment=era5
```

E-OBS example:
```bash
freva plugin Secs4MPlugin year=2001 project=observations product=grid experiment=eobs
```

## Output products and Databrowser indexing

The pipeline produces one NetCDF per run, typically:
`<outputdir>/<year>_TWSO_SECS4M_<experiment>.nc`

The wrapper reads the produced path from `result_path.txt` (written by `compute_secs4m.py`) and can call `add_output_to_databrowser(...)` to index the result in Solr.

### How outputs appear in Solr
When indexing via `add_output_to_databrowser`, FREVA enforces:
- **project**: `user-<unix_user>` (e.g. `user-b381971`)
- **realm**: the plugin name (derived from the wrapper class name)
- **version**: derived from the FREVA history rowid
- **product**: constructed as `<input_project>.<product_arg>`

In the current wrapper, `product_arg` is set to `secs4m_<experiment>` so you will see products like:
- `reanalysis.secs4m_era5`
- `observations.secs4m_eobs`

## License

The NetCDF metadata writes `GPL-3.0-or-later`. See `module_add_metadata_plugin.py` for the exact metadata template.

## Contact

**Odysseas Vlachopoulos**  
odysseas.vlachopoulos@zeu.uni-giessen.de
