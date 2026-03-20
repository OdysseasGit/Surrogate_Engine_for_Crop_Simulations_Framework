# SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos
#
# SPDX-License-Identifier: LicenseRef-Proprietary

"""

# Title: Preprocess ERA5
# Author: Odysseas Vlachopoulos
# Project: SECS4M FREVA PLUGIN
# Description:
    Preprocess ERA5 weather files (tasmin, tasmax, pr) to a fixed lon/lat box
    and return the preprocessed filepaths.

"""
from __future__ import annotations

import os
import re
from collections.abc import Sequence
from typing import TypedDict

try:
    from cdo import Cdo

    cdo = Cdo()
except Exception as e:
    raise RuntimeError(
        "Could not import/initialize cdo. Install the 'cdo' Python package and ensure the CDO binary is available."
    ) from e


weather_vars = ["tasmin", "tasmax", "pr"]
temp_res = "day"


class EraPreprocessingResult(TypedDict):
    """
    Result record for a single ERA5 preprocessing step.

    Parameters:
        filepath: str
            The original input filepath.
        year: int
            The year extracted from the filepath group.
        outfile: str
            The produced preprocessed filepath.
        status: str
            The processing status for the file.

    Returns:
        None
    """

    filepath: str
    year: int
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


def crop_era(
    flpth: str,
    year: int,
    preprocessed_dir: str,
    vars_filter: Sequence[str] | None = weather_vars,
) -> str:
    """
    Crop a single ERA5 file to the target spatial extent.

    Parameters:
        flpth: str
            The path to the ERA5 NetCDF file to be cropped.
        year: int
            The target year that must be present in the filename.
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
    coords = "-20,67,25,80"  # roughly Europe
    if ("_" + str(year)) in flpth and (
        vars_filter is None or matches_any_var(flpth, vars_filter)
    ):
        outfile = os.path.join(
            os.sep,
            preprocessed_dir,
            os.path.basename(flpth).split(".nc")[0] + "_prepr.nc",
        )
        if not os.path.exists(outfile):
            cdo.sellonlatbox(str(coords), input=flpth, output=outfile)
            print(outfile)
    return outfile


def common_year_from_filepaths(paths: Sequence[str]) -> int:
    """
    Extract the common year from a sequence of ERA5 file paths.

    Parameters:
        paths: Sequence[str]
            The file paths whose basenames contain a date range of
            the form YYYYMMDD-YYYYMMDD.

    Returns:
        year: int
            The common year found across all provided file paths.
    """
    if not paths:
        raise ValueError("No filepaths provided.")

    years = []
    rx = re.compile(r"(\d{8})-(\d{8})")

    for p in paths:
        m = rx.search(os.path.basename(p))
        if not m:
            raise ValueError(f"Cannot find date range in filename: {p}")
        start, end = m.groups()
        sy, ey = int(start[:4]), int(end[:4])
        if sy != ey:
            raise ValueError(f"File spans multiple years ({sy}-{ey}): {p}")
        years.append(sy)

    uniq = set(years)
    if len(uniq) != 1:
        raise ValueError(f"Files have different years: {sorted(uniq)}")

    return years[0]


def run_preprocessing_era(
    reanalysis_filepaths: Sequence[str],
    preprocessed_dir: str,
    vars_filter: Sequence[str] | None = weather_vars,
) -> list[str]:
    """
    Preprocess the requested ERA5 input files.

    Parameters:
        reanalysis_filepaths: Sequence[str]
            The full paths to the ERA5 NetCDF files.
        preprocessed_dir: str
            The directory in which the preprocessed files will be stored.
        vars_filter: Sequence[str] | None
            Optional variable names used to filter filenames.

    Returns:
        output_filepaths: list[str]
            The preprocessed file paths in the same order as the input.
    """
    results: list[EraPreprocessingResult] = []

    year = common_year_from_filepaths(reanalysis_filepaths)
    print(year)

    for filepath in reanalysis_filepaths:
        print(f"\n=== Processing {filepath} ===")
        out = crop_era(
            str(filepath), year, preprocessed_dir, vars_filter=vars_filter
        )
        if out:
            status = "created_or_exists" if os.path.exists(out) else "unknown"
        else:
            status = "no_match_in_database"
        results.append(
            {
                "filepath": filepath,
                "year": year,
                "outfile": out,
                "status": status,
            }
        )

    print("\nDone.")
    output_filepaths = [r["outfile"] for r in results]
    return output_filepaths
