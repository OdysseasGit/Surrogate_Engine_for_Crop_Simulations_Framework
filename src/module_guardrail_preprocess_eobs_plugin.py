"""

# Title: Preprocess the downloaded 0.25deg EOBS
# Author: Odysseas Vlachopoulos
# Project: SECS4M FREVA PLUGIN
# Description:
    Preprocess EOBS weather files (tasmin, tasmax, pr) to:
    1. Match the lon/lat extent of a reference XCES EOBS file.
    2. Shift the time coordinate by +12 hours.
    3. Return the preprocessed filepaths.
"""
import os, re
import numpy as np
import xarray as xr
import yaml

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(BASE_DIR)
yml_path = os.path.join(parent_dir, "plugin-paths.yml")
with open(yml_path, "r") as f:
    cfg_paths = yaml.safe_load(f)
paths = cfg_paths["paths"]


# --- CDO setup ---
try:
    from cdo import Cdo
    cdo = Cdo()
except Exception as e:
    raise RuntimeError(
        "Could not import/initialize cdo. Install the 'cdo' Python package and "
        "ensure the CDO binary is available."
    ) from e


<<<<<<< HEAD
# --- configure output directory for preprocessed files ---
here = os.path.dirname(os.path.abspath(__file__))      # …/src
ecropsweatherdatadir = os.path.join(os.path.dirname(here), "preprocessed_eobs")
os.makedirs(ecropsweatherdatadir, exist_ok=True)
=======
>>>>>>> cbaa7e5 (Ignore plugin_env)

weather_vars = ['tn', 'tx', 'rr']  # rr is pr

# The xces eobs have a fixed spatial window: crop the 0.25deg EOBS accordingly
eobs_xces_filepath = paths['eobs_xces']


def matches_any_var(text: str, vars_filter) -> bool:
    """
    Return True if 'text' contains any variable as a token.
    Token boundaries are non-alphanumeric chars (so _ . - / are separators).
    """
    low = (text or "").lower()
    for v in vars_filter or []:
        pat = rf'(?<![A-Za-z0-9]){re.escape(v.lower())}(?![A-Za-z0-9])'
        if re.search(pat, low):
            return True
    return False


def _get_reference_coords(nc_path: str) -> str:
    """
    Read lon/lat from the reference XCES EOBS file and build a CDO
    sellonlatbox string: 'lon_min,lon_max,lat_min,lat_max'.
    Assumes standard EOBS names 'lon' and 'lat'.
    """
    ds = xr.open_dataset(nc_path)
    try:
        lon = ds['lon']
        lat = ds['lat']
        lon_min = float(lon.min())
        lon_max = float(lon.max())
        lat_min = float(lat.min())
        lat_max = float(lat.max())
    finally:
        ds.close()
    return f"{lon_min},{lon_max},{lat_min},{lat_max}"


# Compute the cropping box once, from the XCES reference file
REFERENCE_COORDS = _get_reference_coords(eobs_xces_filepath)


def _shift_time_by_12h(nc_path: str) -> None:
    """
    Shift the time coordinate of nc_path by +12 hours in-place.
    Uses: assign_coords(time=dataset['time'] + np.timedelta64(12, 'h')).
    """
    ds = xr.open_dataset(nc_path)
    try:
        if 'time' in ds.coords:
            ds = ds.assign_coords(time=ds['time'] + np.timedelta64(12, 'h'))
            tmp = nc_path + ".tmp"
            ds.to_netcdf(tmp)
            ds.close()
            os.replace(tmp, nc_path)
        else:
            ds.close()
    except Exception:
        # Make sure file is closed on any error
        ds.close()
        raise


# --- Cut the files to the specific extent, now using the XCES reference window ---
def crop_eobs(flpth, preprocessed_dir, vars_filter=weather_vars):
    """
    Crop a single EOBS file to the extent of the XCES reference EOBS,
    shift the time by +12h, and write a *_prepr.nc file.

    Parameters
    ----------
    flpth : str
        Path to the original EOBS NetCDF file.
    vars_filter : list of str, optional
        Variable names to match in filenames. If None, no filtering.

    Returns
    -------
    str
        Output filepath (may be empty string if not matched).
    """
    outfile = ''

    # Must match one of the requested variables, if provided
    if vars_filter is None or matches_any_var(flpth, vars_filter):
        outfile = os.path.join(
            os.sep,
            preprocessed_dir,
            os.path.basename(flpth).split('.nc')[0] + '_prepr.nc'
        )

        if not os.path.exists(outfile):
            # 1. Crop to XCES extent
            cdo.sellonlatbox(REFERENCE_COORDS, input=flpth, output=outfile)
            # 2. Shift time by +12 hours
            _shift_time_by_12h(outfile)

        print(outfile)

    return outfile


def run_preprocessing_eobs(eobs_filepaths, preprocessed_dir, vars_filter=weather_vars):
    """
    Main entry point to be called from another script.

    Parameters
    ----------
    eobs_filepaths : sequence of str
        List/tuple of full paths to the NetCDF files (tasmin, tasmax, pr).
    vars_filter : list of str, optional
        Variable names to match in filenames. Defaults to global weather_vars.

    Returns
    -------
    list of str
        Preprocessed output filepaths in the same order as the input.
        (If a file does not match, its entry may be an empty string.)
    """
    results = []

    for filepath in eobs_filepaths:
        print(f"\n=== Processing {filepath} ===")
        out = crop_eobs(str(filepath), preprocessed_dir, vars_filter=vars_filter)

        if out:
            status = "created_or_exists" if os.path.exists(out) else "unknown"
        else:
            status = "no_match_in_database"

        results.append(
            {
                "filepath": filepath,
                "outfile": out,
                "status": status,
            }
        )

    print("\nDone.")

    # Return only the output filepaths, in order
    return [r["outfile"] for r in results]

