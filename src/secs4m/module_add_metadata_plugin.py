# SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos
#
# SPDX-License-Identifier: LicenseRef-Proprietary

# #!/usr/bin/env python3
"""

# Title: Add metadata to TWSO .nc files
# Author: Odysseas Vlachopoulos
# Project: SECS4M FREVA PLUGIN
# Description:
    Utility functions for adding CF-compliant and project-specific metadata
    to SECS4M NetCDF output files.
    The module:
    - Defines default global metadata for:
        * General SECS4M TWSO outputs
    - Defines variable-level metadata for:
        * TWSO (Total Weight of Storage Organs)
    - Provides helpers to:
        * Add global metadata to a NetCDF file
        * Add variable-level metadata for TWSO variables
        * Run both steps together for a given file path

"""

import re
from datetime import datetime

from netCDF4 import Dataset

# Default metadata for general NetCDF files
# (i.e. SECS4M TWSO output, not AoC)
default_metadata = {
    "title": "SECS4M output, Total Weight of Storage Organs",
    "conventions": "CF-1.10",
    "summary": "TWSO from SECS4M",
    "keywords": "TWSO",
    "license": "GPL-3.0-or-later; see https://opensource.org/licenses/GPL-3.0",
    "creator_name": "Odysseas Vlachopoulos",
    "creator_email": "odysseas.vlachopoulos@zeu.uni-giessen.de",
    "creator_url": "https://gitlab.com/OdysseasVl/surrogate-engine-for-crop-simulations",
    "institution": "Justus Liebig University Giessen",
    "references": "Vlachopoulos et al. (2025), in preparation",
    "source": "SECS4M; code under GPL-3.0",
    "comment": "Variables are on regular grid",
    "description": (
        "The dataset contains the ECroPS surrogate crop growth model SECS4M "
        "output for grain maize yield, namely the Total Weight of Storage Organs"
    ),
}


# Variable-level metadata for TWSO (CF-friendly, as much as possible)
twso_metadata = {
    "var_name": "TWSO",
    # No CF standard_name exists for this; omit rather than invent one.
    # "standard_name": ""  # omitted on purpose
    "long_name": "Total Weight of Storage Organs",
    "units": "kg ha-1",  # prefer SI/UDUNITS; see conversion helper below
    "coordinates": "time lat lon",
}


# TWSO or TWSO_YYYY (e.g. TWSO_2023)
_TWSO_PATTERN = re.compile(r"^TWSO(_\d{4})?$")


def add_twso_or_aoc_metadata_to_file(nc_path: str) -> None:
    """
    Add variable-level metadata for TWSO variables in a NetCDF file.

    Parameters:
        nc_path: str
            The path to the NetCDF file to be updated in place.

    Returns:
        None
    """
    with Dataset(nc_path, mode="r+") as ds:
        twso_vars = [
            name for name in ds.variables if _TWSO_PATTERN.match(name)
        ]

        if not twso_vars:
            print(f"… Skipping (no TWSO/TWSO_YYYY or AOC vars): {nc_path}")
            return

        # Apply TWSO attrs
        for vname in twso_vars:
            v = ds.variables[vname]
            for k, val in twso_metadata.items():
                setattr(v, k, val)

    print(f"Updated TWSO ({len(twso_vars)}) var(s) in: {nc_path}")


def add_metadata_to_file(nc_path: str, extra_meta: dict) -> None:
    """
    Add / update global (file-level) metadata for a NetCDF file.

    Parameters:
        nc_path: str
            The path to the NetCDF file to be updated in place.
        extra_meta: dict
            The global attributes that will be written to the file.

    Returns:
        None
    """
    with Dataset(nc_path, mode="r+") as ds:
        now_z = datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        ds.history = f"{now_z}: created from SECS4M"
        ds.date_created = now_z
        ds.date_modified = now_z
        for key, val in extra_meta.items():
            setattr(ds, key, val)
    print(f"Updated metadata for: {nc_path}")


def add_metadata(filepath: str, author: str) -> None:
    """
    Add both global and variable-level metadata to a SECS4M output file.

    Parameters:
        filepath: str
            The path to the NetCDF file to modify in place.
        author: str
            The name of the person or process responsible for the file.

    Returns:
        None
    """
    meta = default_metadata.copy()

    meta["created_by"] = author
    meta[
        "copyright"
    ] = f"© {datetime.utcnow().year} {author}; distributed under the terms of the GNU GPL v3 or later"

    add_metadata_to_file(filepath, meta)
    add_twso_or_aoc_metadata_to_file(filepath)
