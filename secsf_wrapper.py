# SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""

# Title: Freva plugin wrapper for running the SECSF surrogate crop model.
# Author: Odysseas Vlachopoulos
# Project: SECSF FREVA PLUGIN

"""

######################################################
# import commonly used libraries. You can add/remove
# libraries as needed
######################################################
from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path
from shutil import rmtree
from typing import Any, Optional

from evaluation_system.api import plugin
from evaluation_system.api.parameters import (
    Bool,
    CacheDirectory,
    Directory,
    Integer,
)
from evaluation_system.api.parameters import ParameterDictionary as ParamDict
from evaluation_system.api.parameters import SelectField, SolrField
from evaluation_system.misc import logger
from evaluation_system.model.user import User

try:  # to avoid the error in the webserver
    from freva_client import databrowser
except ModuleNotFoundError:
    pass


class Secsf(plugin.PluginAbstract):
    ######################################################
    # Define the details for the plugin
    ######################################################

    # [MANDATORY]: Version of the SECSF plugin (major, minor, patch) * Mandatory
    __version__ = (2603, 5, 4)
    # [MANDATORY]: Short Description of the SECSF plugin * Mandatory
    __short_description__: str = "Crop-yield emulation from daily weather data with SECSF surrogate model."
    # [OPTIONAL]: category this plugin belongs to
    __category__: Optional[str] = "extremes"
    # [OPTIONAL]: tags, that are the plugin can be described with and found by
    __tags__: Optional[list[str]] = [
        "crops",
        "secsf",
        "precipitation",
        "temperature",
    ]
    # [OPTIONAL]: author of the plugin
    tool_developer = {
        "name": "Odysseas Vlachopoulos",
        "email": "odysseas.vlachopoulos@zeu.uni-giessen.de",
    }
    # [OPTIONAL]: long description of the author of the plugin
    __long_description__: Optional[str] = (
        "FREVA plugin for running the SECSF surrogate crop model on daily "
        "ERA5 or E-OBS forcing data for specific crop types. "
        "The surrogate model calculates TWSO (Total Weight of Storage Organs) and "
        "indexes the result back into the Databrowser."
    )

    ######################################################
    # [MANDATORY]: Define the parameters for the plugin.
    # REPLACE THE PARAMETERS WITH YOUR OWN PARAMETERS
    ######################################################

    __parameters__ = ParamDict(
        Integer(
            name="year",
            mandatory=True,
            help="Year to emulate (e.g. 1995).",
        ),
        SolrField(
            name="project",
            facet="project",
            mandatory=True,
            help="Project facet for input data search. Use 'reanalysis' for ERA5 or 'observations' for E-OBS. Or use other parameters to use modified 'user data'.",
            predefined_facets={
                "time_frequency": ["1day"],
                "variable": ["tasmax", "tasmin", "pr", "tx", "tn", "rr"],
                "experiment": ["eobs", "era5"],
                "project": ["reanalysis", "user-b381971"],
            },
        ),
        SolrField(
            name="product",
            help="Product facet for input data search. Use 'reanalysis' for ERA5 or 'grid' for E-OBS. Or use other parameters to use modified 'user data'.",
            facet="product",
            mandatory=True,
            predefined_facets={
                "time_frequency": ["1day"],
                "variable": ["tasmax", "tasmin", "pr", "tx", "tn", "rr"],
                "experiment": ["eobs", "era5"],
                "project": ["reanalysis", "user-b381971"],
            },
        ),
        SolrField(
            name="experiment",
            facet="experiment",
            help="Experiment facet for input data search. 'ERA5' or 'E-OBS' is possible.",
            mandatory=True,
            predefined_facets={
                "time_frequency": ["1day"],
                "variable": ["tasmax", "tasmin", "pr", "tx", "tn", "rr"],
                "experiment": ["eobs", "era5"],
                "project": ["reanalysis", "user-b381971"],
            },
        ),
        SelectField(
            name="crop_type",
            default="maize",
            options={
                "maize": "maize",
                "spring-barley": "spring-barley",
            },
            help=("Select crop type specific SECSF surrogate model."),
        ),
        CacheDirectory(
            name="cachedir",
            default="$USER_CACHE_DIR",
            help=("Choose your cache directory."),
        ),
        Directory(
            name="outputdir",
            default="$USER_OUTPUT_DIR/$SYSTEM_DATETIME",
            help="Output directory for the SECSF result NetCDF.",
        ),
        Bool(
            name="cacheclear",
            default=True,
            help=("Set to 'False' to keep the cache."),
        ),
        Bool(
            name="linkmydata",
            default=False,
            help=("Index the result back into the Databrowser."),
        ),
    )

    def find_files(self, config_dict: dict[str, Any]) -> None:
        """
        Find the input files for the requested experiment.

        Parameters:
            config_dict: dict[str, Any]
                A dictionary containing the parameters for the file
                search. The matching file paths are added in place.

        Returns:
            None
        """
        search_keys = ("project", "product", "experiment")
        search_args = {key: config_dict[key] for key in search_keys}
        search_args["time_frequency"] = "1day"

        if search_args["experiment"] == "eobs":
            var = ["rr", "tx", "tn"]
        else:
            var = ["pr", "tasmax", "tasmin"]

        yearstr = str(config_dict["year"])
        timeperiod = yearstr + " to " + yearstr
        for v in var:
            results = databrowser(
                **search_args,
                variable=v,
                time=timeperiod,
                time_select="flexible",
            )
            config_dict[v + "_file"] = next(iter(results), None)

    def call_process(
        self, script: str, json_file: Path, error_file: Path, **kwargs
    ) -> None:
        """
        Run a process with a given script, JSON configuration file,
        and error log file.

        Parameters:
            script: str
                Script to be executed: code interpreter + script
            json_file: Path
                The path to the JSON configuration file.
            error_file: Path
                The path to the error log file.
            kwargs: Any
                Additional keyword arguments forwarded to the process call.

        Returns:
            None
        """
        try:
            command = f"{script} {json_file}"
            with error_file.open("w") as error_f:
                logger.info(command)
                kwargs.setdefault("check", True)
                kwargs.setdefault("stderr", error_f)
                self.call(command, **kwargs)
        except subprocess.CalledProcessError:
            logger.info(
                f"\n\n----\nTraceback for run: {json_file.parent}/error.log\n----"
            )
            logger.error("Process failed %s", error_file.read_text())
            raise SystemExit(1)

    def prepare_html_output(self, path_output: str | Path) -> None:
        """
        Prepare the HTML output for the plugin result section.

        Parameters:
            path_output: str | Path
                The output directory in which the HTML summary file
                will be written.

        Returns:
            None
        """
        path_output = Path(path_output)
        result = subprocess.run(
            ["ls", "-la", str(path_output)], capture_output=True, text=True
        )
        ls_output = result.stdout
        current_user = User()
        css_styles = """                body {
                    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
                    margin: 0;
                    padding: 20px;
                    line-height: 1.6;
                    background-color: white;
                    display: flex;
                    flex-direction: column;
                    align-items: center;
                    min-height: 100vh;
                }
                .info-text {
                    font-size: 16px;
                    max-width: 800px;
                    margin: 0 auto 20px auto;
                    color: #0c5460;
                    background-color: #d1ecf1;
                    border: 1px solid #bee5eb;
                    padding: 20px;
                    border-radius: 8px;
                    width: 100%;
                    box-sizing: border-box;
                }
                .terminal {
                    background-color: #2d2d2d;
                    border-radius: 8px;
                    box-shadow: 0 10px 20px rgba(0,0,0,0.3);
                    width: 100%;
                    max-width: 800px;
                    overflow: hidden;
                }
                .terminal-header {
                    background-color: #3d3d3d;
                    padding: 10px;
                    display: flex;
                    align-items: center;
                }
                .terminal-buttons {
                    display: flex;
                    gap: 8px;
                }
                .terminal-button {
                    width: 12px;
                    height: 12px;
                    border-radius: 50%;
                }
                .terminal-button.close {background-color: #ff5f56;}
                .terminal-button.minimize {background-color: #ffbd2e;}
                .terminal-button.maximize {background-color: #27c93f;}
                .terminal-title {
                    color: #ababab;
                    font-size: 14px;
                    margin-left: 20px;
                }
                .terminal-body {
                    padding: 20px;
                    font-family: "Menlo", "Monaco", "Consolas", monospace;
                    font-size: 14px;
                    line-height: 1.5;
                    color: #fff;
                    overflow-x: auto;
                    -webkit-overflow-scrolling: touch;
                }
                .prompt {
                    color: #98c379;
                    margin-bottom: 10px;
                    word-break: break-all;
                }
                .command {
                    color: #61afef;
                    margin-left: 8px;
                }
                .output {
                    color: #abb2bf;
                    white-space: pre-wrap;
                    margin: 10px 0 20px 0;
                }
                @media (max-width: 480px) {
                    body { padding: 10px; }
                    .terminal-body { padding: 15px; }
                }
                """

        html_content = f"""<!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0">
            <style>
                {css_styles}
            </style>
        </head>
        <body>
            <div class="info-text">
                You can directly download the produced data from the link below or login to levante and and proceed with the exploration of the data.
            </div>
            <div class="terminal">
                <div class="terminal-header">
                    <div class="terminal-buttons">
                        <div class="terminal-button close"></div>
                        <div class="terminal-button minimize"></div>
                        <div class="terminal-button maximize"></div>
                    </div>
                    <span class="terminal-title">Terminal</span>
                </div>
                <div class="terminal-body">
                    <div class="prompt">
                        local:~$ <span class="command">ssh {current_user.getName()}@levante.dkrz.de</span>
                    </div>
                    <div class="prompt">
                        {current_user.getName()}@levante.dkrz.de:~$ <span class="command">cd {path_output}</span>
                    </div>
                    <div class="prompt">
                        {current_user.getName()}@levante.dkrz.de:{path_output}$ <span class="command">ls -la {path_output}</span>
                    </div>
                    <div class="output">{ls_output}</div>
                </div>
            </div>
        </body>
        </html>"""

        html_output_path = path_output / "02_view.html"
        with html_output_path.open("w") as f:
            f.write(html_content)

    def run_tool(
        self, config_dict: Optional[dict[str, Any]] = None
    ) -> Iterable[str] | str:
        """
        Run the SECS4 plugin workflow for the provided configuration.

        Parameters:
            config_dict: Optional[dict[str, Any]]
                The plugin configuration dictionary. If no configuration
                is provided, an empty dictionary is used.

        Returns:
            plugin_output: Iterable[str] | str
                The prepared FREVA output returned by `prepare_output`.
        """
        if config_dict is None:
            config_dict = {}

        # find files fills config_dict with file names of parameters pr, tasmin, tasmax
        self.find_files(config_dict)

        year = int(config_dict["year"])
        experiment_name = config_dict["experiment"]

        if experiment_name == "eobs":
            filepaths = [
                config_dict["rr_file"],
                config_dict["tn_file"],
                config_dict["tx_file"],
            ]
        else:
            filepaths = [
                config_dict["pr_file"],
                config_dict["tasmin_file"],
                config_dict["tasmax_file"],
            ]

        outputdir = Path(config_dict["outputdir"]).expanduser()
        outputdir.mkdir(parents=True, exist_ok=True)

        cachedir = Path(config_dict["cachedir"]).expanduser().resolve()
        cachedir.mkdir(parents=True, exist_ok=True)

        preprocessed_dir = cachedir / "preprocessed" / experiment_name
        preprocessed_dir.mkdir(parents=True, exist_ok=True)

        # This is NOT the result file. It's a tiny text file that will store the result file path.
        result_filepath = cachedir / "result_path.txt"

        # Dump config to a temporary JSON file
        payload = {
            "year": year,
            "experiment_name": experiment_name,
            "crop_type": str(config_dict["crop_type"]),
            "filepaths": [str(path) for path in filepaths],
            "predictions_dir": str(outputdir),
            "preprocessed_dir": str(preprocessed_dir),
            "result_filepath": str(result_filepath),
        }

        merged_config = {**config_dict, **payload}

        # The config_dict is passed on via a json file
        cfg_path = cachedir / "out.json"
        error_file = cachedir / "error.json"
        with cfg_path.open("w") as tf:
            json.dump(merged_config, tf)

        # Build environment so that plugin_env's python is used
        env = os.environ.copy()
        this_dir = Path(__file__).resolve().parent

        plugin_env_dir = this_dir / "plugin_env"
        plugin_env_bin = plugin_env_dir / "bin"
        plugin_env_lib = plugin_env_dir / "lib"

        # Prepend plugin_env/bin so "python" points to plugin_env's interpreter
        env["PATH"] = str(plugin_env_bin) + os.pathsep + env.get("PATH", "")

        # Ensure plugin_env/lib is visible for compiled libs (TF, etc.)
        env["LD_LIBRARY_PATH"] = (
            str(plugin_env_lib) + os.pathsep + env.get("LD_LIBRARY_PATH", "")
        )

        script_path = this_dir / "src" / "secsf" / "compute_secsf.py"
        compute_script = str(f"python {script_path}")

        print(
            f"🚀 [SECSF v{'.'.join(str(e) for e in self.__version__)}] Launching compute job: {compute_script} {cfg_path}"
        )
        self.call_process(compute_script, cfg_path, error_file, env=env)

        if config_dict["linkmydata"] is True:
            import yaml

            yml_path = Path(__file__).resolve().parent / "src/secsf/config.yml"
            with open(yml_path, "r") as f:
                cfg = yaml.safe_load(f)
            models = cfg["models"]
            model_name = models[config_dict["crop_type"].lower()][
                "name"
            ].lower()

            # read the produced result file path
            with result_filepath.open("r") as f:
                result_file_text = f.read().strip()

            result_file: Path | None = (
                Path(result_file_text) if result_file_text else None
            )

            if result_file is None or not result_file.exists():
                raise RuntimeError(f"Result file missing: {result_file}")

            # index into databrowser (Solr), keep in mind:
            # - real_project_name (in Solr): user-$USER # hardcoded
            # - real_product_name: "{project}.{product}"
            # - real_institute_name: {freva_instance_name} # hardcoded
            # - real_realm_name: {plugin_name} # hardcoded
            print(f"📤 Adding {result_file} to databrowser")
            self.add_output_to_databrowser(
                plugin_output=result_file,
                project=config_dict["project"],
                product=f"secsf_{experiment_name}",
                model=model_name,
                ensemble="r0",
                time_frequency="1day",
                variable="twso",
                experiment="yields",
                index_data=True,
            )

        if config_dict["cacheclear"] is True:
            rmtree(cachedir)
        else:
            os.symlink(cachedir, outputdir / "cache")

        self.prepare_html_output(outputdir)

        return self.prepare_output(str(outputdir))


if __name__ == "__main__":
    try:
        with Path(sys.argv[1]).open() as f:
            config_dict = json.load(f)
    except IndexError:
        raise ValueError(
            "Usage: {} path_to_json_file.json".format(sys.argv[0])
        )
    secsf = Secsf()
    secsf.run_tool(config_dict)
