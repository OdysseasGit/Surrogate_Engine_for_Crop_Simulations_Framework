"""

# Title: Preprocess ERA5
# Author: Odysseas Vlachopoulos
# Project: SECS4M FREVA PLUGIN
# Description:
    Preprocess ERA5 weather files (tasmin, tasmax, pr) to a fixed lon/lat box
    and return the preprocessed filepaths.
    
"""
import os, re

# --- CDO setup ---
try:
    from cdo import Cdo
    cdo = Cdo()
except Exception as e:
    raise RuntimeError(
        "Could not import/initialize cdo. Install the 'cdo' Python package and ensure the CDO binary is available."
    ) from e


<<<<<<< HEAD
# --- configure output directory for preprocessed files ---
here = os.path.dirname(os.path.abspath(__file__))      # …/src
ecropsweatherdatadir = os.path.join(os.path.dirname(here), "preprocessed_era")
os.makedirs(ecropsweatherdatadir, exist_ok=True)
=======
# # --- configure output directory for preprocessed files ---
# here = os.path.dirname(os.path.abspath(__file__))      # …/src
# ecropsweatherdatadir = os.path.join(os.path.dirname(here), "preprocessed_era")
# os.makedirs(ecropsweatherdatadir, exist_ok=True)
>>>>>>> cbaa7e5 (Ignore plugin_env)

weather_vars = ['tasmin', 'tasmax', 'pr']
temp_res = 'day'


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


# Cut the files to the specific extent, now with vars_filter support ---
def crop_era(flpth, year, preprocessed_dir, vars_filter=weather_vars):
    outfile = ''
    coords = "-20,67,25,80"
    # Must match year *and* one of the requested variables, if provided
    if ('_' + str(year)) in flpth and (vars_filter is None or matches_any_var(flpth, vars_filter)):
        outfile = os.path.join(
            os.sep,
            preprocessed_dir,
            os.path.basename(flpth).split('.nc')[0] + '_prepr.nc'
        )
        if not os.path.exists(outfile):
            cdo.sellonlatbox(str(coords), input=flpth, output=outfile)
            print(outfile)
    return outfile


def common_year_from_filepaths(paths):
    """
    Given filepaths whose basenames contain a date range like YYYYMMDD-YYYYMMDD,
    return the common year if all files are for the same single year.
    Raises ValueError otherwise.
    """
    if not paths:
        raise ValueError("No filepaths provided.")

    years = []
    rx = re.compile(r'(\d{8})-(\d{8})')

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


def run_preprocessing_era(reanalysis_filepaths, preprocessed_dir, vars_filter=weather_vars):
    """
    Main entry point to be called from another script.

    Parameters
    ----------
    reanalysis_filepaths : sequence of str
        List/tuple of full paths to the NetCDF files (tasmin, tasmax, pr).
    vars_filter : list of str, optional
        Variable names to match in filenames. Defaults to global `weather_vars`.

    Returns
    -------
    list of str
        Preprocessed output filepaths in the same order as the input.
        (If a file does not match, its entry may be an empty string.)
    """
    results = []  # collect a simple log of what happened

    year = common_year_from_filepaths(reanalysis_filepaths)
    print(year)  

    for filepath in reanalysis_filepaths:
        print(f"\n=== Processing {filepath} ===")
        out = crop_era(str(filepath), year, preprocessed_dir, vars_filter=vars_filter)
        if out:
            status = "created_or_exists" if os.path.exists(out) else "unknown"
        else:
            status = "no_match_in_database"
        results.append({
            "filepath": filepath,
            "year": year,
            "outfile": out,
            "status": status,
        })

    print("\nDone.")
    # Return only the output filepaths, in order
    return [r["outfile"] for r in results]

