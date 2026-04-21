<!--
SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos

SPDX-License-Identifier: CC-BY-SA-4.0
-->

# Changelog

All notable changes to this project are documented in this file.

## v2603.5.4 - 2026-04-21

### Changed

- make `add_output_to_databrowser` optional (default `False`)
- move `plugin-paths.yml` and model info to `src/secsf/config.yml`

### Fixed

- bug in zip output
- format of linked datafile into databrowser

## v2603.4.3 - 2026-04-16

### Added

- zip output file: adds the possibility to download the result from the history
  browser

### Changed

- `src/secsf/compute_secs.py` --> `src/secsf/compute_secs.py`

### Fixed

- minor bugs in wrapper
- code cleanup

## v2603.3.2 - 2026-04-01

### Added

- crop model for `spring-barley`

### Changed

- Plugin name to SECSF, all code base from SECS4M to SECSF, also in documentation.
- Output file:
  - filename from `{year}_TWSO_SECS_{experiment}.nc` to `twso_{crop_model}_{experiment}_{year}.nc`
  - variable name to `twso`
- pretty printouts


## v2603.2.1 - 2026-03-24

### Added

- Option to select crop type specific SECSF surrogate model (e.g. SECS4M for maize) via
  `crop_type` facet.

> ⚠️ **Note:** ⚠️
>
> #### currently the plugin only supports _maize_ as `crop_type`

### Changed

- Plugin name to SECSF, all code base from SECS4M to SECSF, also in documentation.
- Code license to GPL-3.0-or-later.

### Fixed

- Makefile minor issues.


## v2603.1.1 - 2026-03-23

Summary of changes from `f2dc6ed` through `cc82eee`.

### Added

- Additional license files under `LICENSES/` to support the REUSE workflow.
- A production test job in CI/CD for validating the plugin pipeline.

### Changed

- Extended the Sphinx documentation with additional sections and updated project
  information.

### Fixed

- Made required wrapper Solr fields stricter for supported projects and experiments.

## v2603.1.0 - 2026-03-20

Summary of changes from `28af78a` through `f2dc6ed`.

### Added

- REUSE license automation and accompanying licensing documentation.
- Broader type annotations and docstring coverage across the codebase.

### Changed

- Refactored `pipeline.py` into a modular implementation.
- Updated README content and CI/CD pages integration.

### Fixed

- Fixed typos in documentation.
- Fixed wrapper and pipeline bugs around databrowser calls, process execution,
  JSON path serialization, and path resolution.

## v2603.0.0 - 2026-03-18

Summary of changes introduced by commit `28af78a`.

### Added

- Apply Freva plugin template structure to the repository.
- CI/CD pipeline configuration.
- Initial documentation pages and project metadata.
- Declared project versioning information in the repository setup.

### Changed

- Reformatted project files to align with the plugin template.
- Updated the README with plugin and developer information.

## v1.0.0 - 2026-03-16

Summary of changes from project start through commit `cb86885`.

### Added

- Initial SECS4M FREVA plugin codebase, including the wrapper, pipeline,
  preprocessing modules, metadata module, packaged model assets, and plugin
  path configuration.
- Solr-based data selection for ERA5 and E-OBS inputs.
- Cache directory support and debugging-oriented cache retention.
- `plugin-env.yml`, Makefile-based environment setup, and the switch to `mamba`
  for faster environment creation.

### Changed

- Renamed and adjusted wrapper class and import naming to match plugin
  integration needs.
- Updated preprocessing modules and pipeline implementation in early development.
- Refreshed README content as the project structure matured.

### Fixed

- Moved cache directory handling outside the config dictionary where required.
- Improved databrowser-based file search and input discovery.

### Removed

- Deleted obsolete `README_original.md`.
- Removed tracked cache and land-sea-mask related data artifacts from the repository.
- Removed `.gitkeep` and ignored local `plugin_env` and Python cache files.
