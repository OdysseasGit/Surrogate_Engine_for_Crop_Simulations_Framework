<!--
SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos

SPDX-License-Identifier: CC-BY-4.0
-->

# Setup and usage

## Connection and Module Loading

To get started on e.g. Levante, first connect to one of the login nodes and load the
freva module stack for your project:

```bash
ssh <user-id>@levante.dkrz.de
module load clint <project-module>
```

> **Note**
>
> If you are not sure which project module to load, `module avail` will show
> the modules currently available to you.

## Integrating SECS4M as a Plugin

1. **Clone the plugin repository**

   Move into the plugin area of your project space and clone the repository:

   ```bash
   cd <project-dir>/plugins
   git clone https://gitlab.dkrz.de/bm1159/plugins4freva/secs4m.git
   ```

   > **Note**
   >
   > If you are unsure where your project base directory is, the following
   > commands are a quick way to look it up:

   ```bash
   $ module load clint <project-module>
   $ ipython

   In [1]: from evaluation_system.model.user import User

   In [2]: user = User()

   In [3]: user.getUserBaseDir()
   Out[3]: <project-dir>
   ```

2. **Install prerequisites**

   Once the repository is in place, build the local environment:

   ```bash
   cd secs4m
   make env
   ```

   The compute step runs inside a local environment stored in `./plugin_env`
   relative to the wrapper. Before launching the compute script, the wrapper
   prepends `plugin_env/bin` to `PATH` and `plugin_env/lib` to
   `LD_LIBRARY_PATH`.

   The environment definition lives in `plugin-env.yml` and includes TensorFlow
   2.7, `numpy<1.24`, `xarray`, `netcdf4`, `cdo` or `python-cdo`, `pyyaml`,
   and related dependencies.

3. **Configure the Freva instance**

   To make the plugin visible to your Freva instance, export it through
   `EVALUATION_SYSTEM_PLUGINS`:

   ```bash
   module load clint <freva_instance e.g. xces>
   export EVALUATION_SYSTEM_PLUGINS=<project-dir>/secs4m,secs4m_wrapper
   freva plugin -l
   ```

After that, the plugin should be available in your Freva instance and ready to
run.

## Running the plugin (CLI)

The plugin uses `key=value` arguments in the CLI. The two most common examples
are:

- ERA5 example:

  ```bash
  freva plugin Secs4MPlugin year=2001 project=reanalysis product=reanalysis experiment=era5
  ```

- E-OBS example:

  ```bash
  freva plugin Secs4MPlugin year=2001 project=observations product=grid experiment=eobs
  ```
