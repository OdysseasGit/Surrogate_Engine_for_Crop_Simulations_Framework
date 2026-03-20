# SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos
#
# SPDX-License-Identifier: LicenseRef-Proprietary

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
from __future__ import annotations

import os
import re
from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path
from typing import TypedDict

import numpy as np
import xarray as xr
import yaml

BASE_DIR = Path(__file__).resolve().parent
parent_dir = BASE_DIR.parent
yml_path = parent_dir.parent / "plugin-paths.yml"
with yml_path.open("r") as f:
    cfg_paths = yaml.safe_load(f)
paths = cfg_paths["paths"]


try:
    from cdo import Cdo

    cdo = Cdo()
except Exception as e:
    raise RuntimeError(
        "Could not import/initialize cdo. Install the 'cdo' Python package and "
        "ensure the CDO binary is available."
    ) from e


weather_vars = ["tn", "tx", "rr"]  # rr is pr

# The xces eobs have a fixed spatial window: crop the 0.25deg EOBS accordingly
eobs_xces_filepath = paths["eobs_xces"]


class EobsPreprocessingResult(TypedDict):
    """
    Result record for a single EOBS preprocessing step.

    Parameters:
        filepath: str
            The original input filepath.
        outfile: str
            The produced preprocessed filepath.
        status: str
            The processing status for the file.

    Returns:
        None
    """

    filepath: str
    outfile: str
    status: str


def matches_any_var(text: str, vars_filter: Sequence[str] | None) -> bool:
    """
    Check whether the input text contains any requested variable token.

    Parameters:
        text: str
            The text that will be searched for variable names.
        vars_filter: Sequence[str] | None
            The variable names that should be matched in the text.

    Returns:
        has_match: bool
            True if at least one variable token is found.
    """
    low = (text or "").lower()
    for v in vars_filter or []:
        pat = rf"(?<![A-Za-z0-9]){re.escape(v.lower())}(?![A-Za-z0-9])"
        if re.search(pat, low):
            return True
    return False


def _get_reference_coords(nc_path: str) -> str:
    """
    Build the reference crop box from the XCES EOBS file.

    Parameters:
        nc_path: str
            The path to the reference EOBS NetCDF file.

    Returns:
        coords: str
            The CDO `sellonlatbox` coordinate string.
    """
    ds = xr.open_dataset(nc_path)
    try:
        lon = ds["lon"]
        lat = ds["lat"]
        lon_min = float(lon.min())  # -24.950139509199627
        lon_max = float(lon.max())  # 45.44986020916373
        lat_min = float(lat.min())  # 25.049860609898175
        lat_max = float(lat.max())  # 71.44986046288173
    finally:
        ds.close()
    return f"{lon_min},{lon_max},{lat_min},{lat_max}"


@lru_cache(maxsize=1)
def get_reference_coords() -> str:
    """
    Return the cached crop box for the reference EOBS file.

    Parameters:
        None

    Returns:
        coords: str
            The CDO `sellonlatbox` coordinate string derived from the
            reference EOBS file.
    """
    return _get_reference_coords(eobs_xces_filepath)


def _shift_time_by_12h(nc_path: str) -> None:
    """
    Shift the time coordinate of a NetCDF file by 12 hours in place.

    Parameters:
        nc_path: str
            The path to the NetCDF file whose time coordinate
            will be shifted.

    Returns:
        None
    """
    ds = xr.open_dataset(nc_path)
    try:
        if "time" in ds.coords:
            ds = ds.assign_coords(time=ds["time"] + np.timedelta64(12, "h"))
            tmp = nc_path + ".tmp"
            ds.to_netcdf(tmp)
            ds.close()
            os.replace(tmp, nc_path)
        else:
            ds.close()
    except Exception:
        ds.close()
        raise


def crop_eobs(
    flpth: str,
    preprocessed_dir: str,
    vars_filter: Sequence[str] | None = weather_vars,
) -> str:
    """
    Crop (to reference predefined file bbox) and time-shift a single EOBS file.

    Parameters:
        flpth: str
            The path to the original EOBS NetCDF file.
        preprocessed_dir: str
            The directory in which the preprocessed file will be written.
        vars_filter: Sequence[str] | None
            Optional variable names that must match the filename.

    Returns:
        outfile: str
            The output filepath, or an empty string if the file
            does not match the filter.
    """
    outfile = ""

    if vars_filter is None or matches_any_var(flpth, vars_filter):
        outfile = os.path.join(
            os.sep,
            preprocessed_dir,
            os.path.basename(flpth).split(".nc")[0] + "_prepr.nc",
        )

        if not os.path.exists(outfile):
            cdo.sellonlatbox(
                get_reference_coords(), input=flpth, output=outfile
            )
            _shift_time_by_12h(outfile)

        print(outfile)

    return outfile


def run_preprocessing_eobs(
    eobs_filepaths: Sequence[str],
    preprocessed_dir: str,
    vars_filter: Sequence[str] | None = weather_vars,
) -> list[str]:
    """
    Preprocess the requested EOBS input files.

    Parameters:
        eobs_filepaths: Sequence[str]
            The full paths to the EOBS NetCDF files.
        preprocessed_dir: str
            The directory in which the preprocessed files will be stored.
        vars_filter: Sequence[str] | None
            Optional variable names used to filter filenames.

    Returns:
        output_filepaths: list[str]
            The preprocessed file paths in the same order as the input.
    """
    results: list[EobsPreprocessingResult] = []

    for filepath in eobs_filepaths:
        print(f"\n=== Processing {filepath} ===")
        out = crop_eobs(
            str(filepath), preprocessed_dir, vars_filter=vars_filter
        )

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

    return [r["outfile"] for r in results]
