# SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""Utilities for adding CF-compliant and project-specific metadata to SECSF NetCDF
output files.

This module defines the default global metadata for TWSO (Total Weight of Storage
Organs) outputs, the variable-level metadata for TWSO fields, and helper functions that
write both kinds of metadata to a NetCDF file.
"""

import re
from datetime import datetime

from netCDF4 import Dataset

# Default metadata for general NetCDF files
# (i.e. SECSF TWSO output, not AoC)
default_metadata = {
    "title": "{model_name} output, Total Weight of Storage Organs",
    "conventions": "CF-1.10",
    "summary": "TWSO from {model_name}",
    "keywords": "TWSO",
    "license": "GPL-3.0-or-later; see https://opensource.org/licenses/GPL-3.0",
    "creator_name": "Odysseas Vlachopoulos",
    "creator_email": "odysseas.vlachopoulos@zeu.uni-giessen.de",
    "creator_url": "https://gitlab.com/OdysseasVl/surrogate-engine-for-crop-simulations",
    "institution": "Justus Liebig University Giessen",
    "references": "Vlachopoulos et al. (2026), preprint: https://arxiv.org/abs/2602.20928",
    "source": "{model_name}; code under GPL-3.0",
    "comment": "Variables are on regular grid",
    "description": (
        "The dataset contains the ECroPS surrogate crop growth model {model_name} "
        "output for grain {crop_type} yield, namely the Total Weight of Storage Organs"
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


# TWSO/twso or TWSO/twso_YYYY (e.g. TWSO_2023, twso_2023)
_TWSO_PATTERN = re.compile(r"^TWSO(_\d{4})?$", re.IGNORECASE)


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
        ds.history = (
            f"{now_z}: created from {extra_meta['source'].split(';')[0]}"
        )
        ds.date_created = now_z
        ds.date_modified = now_z
        for key, val in extra_meta.items():
            setattr(ds, key, val)
    print(f"Updated metadata for: {nc_path}")


def add_metadata(
    filepath: str, crop_type: str, model_name: str, author: str
) -> None:
    """
    Add both global and variable-level metadata to a SECSF output file.

    Parameters:
        filepath: str
            The path to the NetCDF file to modify in place.
        crop_type: str
            The specific crop type (e.g. maize)
        model_name: str
            The name of the specific SECSF model (e.g. SECS4M for maize)
        author: str
            The name of the person or process responsible for the file.

    Returns:
        None
    """
    meta = {
        key: value.format(model_name=model_name, crop_type=crop_type)
        if isinstance(value, str)
        else value
        for key, value in default_metadata.items()
    }

    meta["created_by"] = author
    meta["copyright"] = (
        f"© {datetime.utcnow().year} {author}; distributed under the terms of the "
        "GNU GPL v3 or later"
    )

    add_metadata_to_file(filepath, meta)
    add_twso_or_aoc_metadata_to_file(filepath)
