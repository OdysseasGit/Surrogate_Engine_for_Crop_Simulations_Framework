"""

# Title: Freva plugin wrapper for running the SECS4M surrogate crop model.
# Author: Odysseas Vlachopoulos
# Project: SECS4M FREVA PLUGIN

"""
import os
from shutil import rmtree
import json
from pathlib import Path

from tempfile import NamedTemporaryFile

import freva
from evaluation_system.api import plugin, parameters
from evaluation_system.api.parameters import (
    ParameterDictionary as ParamDict,
    SolrField,
    Bool,
    String,
    Integer,
    SelectField,
    Directory,
    CacheDirectory,
    File,
)

class Secs4MPlugin(plugin.PluginAbstract):
    """Freva wrapper for the SECS4M pipeline (using local conda env)."""

    tool_developer = {
        "name": "Odysseas Vlachopoulos",
        "email": "odysseas.vlachopoulos@zeu.uni-giessen.de",
    }

    __short_description__ = "Run SECS4M surrogate model on ERA5/E-OBS inputs."
    __version__ = (1, 0, 0)

    __long_description__ = (
        "Freva plugin wrapper for the SECS4M crop model surrogate. "
        "It writes a JSON config and executes the SECS4M core "
        "inside a local conda environment (plugin_env)."
    )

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
            },
        ),
        CacheDirectory(
            name="cachedir",
            default="$USER_CACHE_DIR",
            help=("Choose your cache directory."),
        ),
        Directory(
            name="outputdir",
            default="$USER_OUTPUT_DIR/$SYSTEM_DATETIME",
            help="Output directory for the SECS4M result NetCDF.",
        ),
        Bool(
            name="cacheclear",
            default=True,
            help=("Set to 'False' to keep the cache."),
        ),
    )

    def find_files(self, config_dict):
        # find_files uses SolrFields in config_dict
        # freva databrowser is used with search keys and values of config_dict
        # files found by databrowser are stored in config_dict for later usage
        # ###
        search_keys = (
            "project",
            "product",
            "experiment"
        )
        search_args = {key: config_dict[key] for key in search_keys}
        search_args["time_frequency"] = "1day"

        if search_args["experiment"] == "eobs":
            var = ["rr", "tx", "tn"]
        else:
            var = ["pr", "tasmax", "tasmin"]

        yearstr = str(config_dict["year"])
        timeperiod = yearstr + " to " + yearstr
        for v in var:
            config_dict[v+"_file"] = next(freva.databrowser(**search_args, variable=v, time=timeperiod, time_select="flexible"))

    
    def run_tool(self, config_dict=None):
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

        outputdir = config_dict["outputdir"]
        os.makedirs(outputdir, exist_ok=True)

        cachedir = os.path.abspath(os.path.expanduser(config_dict["cachedir"]))
        os.makedirs(cachedir, exist_ok=True)

        preprocessed_dir = os.path.join(cachedir, "preprocessed", experiment_name)
        os.makedirs(preprocessed_dir, exist_ok=True)

        # This is NOT the result file. It's a tiny text file that will store the result file path.
        result_filepath = os.path.join(cachedir, "result_path.txt")

        # Dump config to a temporary JSON file
        payload = {
            "year": year,
            "experiment_name": experiment_name,
            "filepaths": filepaths,
            "predictions_dir": outputdir,
            "preprocessed_dir": str(preprocessed_dir),
            "result_filepath": str(result_filepath),
        }

        # The config_dict is passed on via a json file
        cfg_path = os.path.join(cachedir, "out.json")
        error_file = os.path.join(cachedir, "error.json")
        with open(cfg_path, "w") as tf:
            json.dump(payload, tf)

        # Build environment so that plugin_env's python is used
        env = os.environ.copy()
        this_dir = os.path.dirname(os.path.abspath(__file__))

        plugin_env_dir = os.path.join(this_dir, "plugin_env")
        plugin_env_bin = os.path.join(plugin_env_dir, "bin")
        plugin_env_lib = os.path.join(plugin_env_dir, "lib")

        # Prepend plugin_env/bin so "python" points to plugin_env's interpreter
        env["PATH"] = plugin_env_bin + os.pathsep + env.get("PATH", "")

        # Ensure plugin_env/lib is visible for compiled libs (TF, etc.)
        env["LD_LIBRARY_PATH"] = plugin_env_lib + os.pathsep + env.get(
            "LD_LIBRARY_PATH", ""
        )

        compute_script = os.path.join(this_dir, "src", "compute_secs4m.py")

        cmd = f"python {compute_script} {cfg_path}"
        print(f"[Secs4MPlugin] Calling: {cmd}")
        self.call(cmd, env=env)

        # run compute
        self.call(cmd, env=env)

        # read the produced result file path
        with open(result_filepath, "r") as f:
            result_file = f.read().strip()

        if not result_file or not os.path.exists(result_file):
            raise RuntimeError(f"Result file missing: {result_file}")

        # index into databrowser (Solr)
        self.add_output_to_databrowser(
            plugin_output=result_file,
            project=config_dict["project"],
            product=f'secs4m_{experiment_name}',
            model="secs4m",
            ensemble=f"y{year}",
            time_frequency="1day",
            variable="TWSO",
            experiment="Yields",#experiment_name,
            index_data=True,
        )


        if config_dict["cacheclear"] is True:
            rmtree(cachedir)
        else:
            os.symlink(cachedir, outputdir / "cache")

        return self.prepare_output(outputdir)

    # Backward compatible name if the Freva instance still uses runTool:
    def runTool(self, config_dict=None):
        return self.run_tool(config_dict)
