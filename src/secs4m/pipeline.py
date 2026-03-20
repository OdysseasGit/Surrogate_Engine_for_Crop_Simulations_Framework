# SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos
#
# SPDX-License-Identifier: LicenseRef-Proprietary

"""

# Title: Data feeding pipeline for SECS4M applicable to ERA5 and the 0.25deg EOBS
# Author: Odysseas Vlachopoulos
# Project: SECS4M FREVA PLUGIN

"""
import os
import re

import numpy as np
import pandas as pd
import tensorflow as tf
import tensorflow.keras.backend as K
import xarray as xr
import yaml
from module_add_metadata_plugin import add_metadata
from module_guardrail_preprocess_eobs_plugin import run_preprocessing_eobs
from module_guardrail_preprocess_era5_plugin import run_preprocessing_era

month_start = 5
days_to_emulate = 240

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(BASE_DIR)
yml_path = os.path.join(parent_dir, "../plugin-paths.yml")
with open(yml_path, "r") as f:
    cfg_paths = yaml.safe_load(f)
paths = cfg_paths["paths"]

model_file = os.path.join(BASE_DIR, "secs4m_model.h5")


def _norm_units(u):
    if u is None:
        return ""
    u = u.lower().replace("°", "deg")
    return re.sub(r"\s+", "", u)


def standardize_units(
    ds,
    temp_vars=("tasmax", "tasmin", "tx", "tn"),
    pr_vars=("pr", "rr"),
    temp_offset=273.15,
):
    """Return a copy of ds with temps in degC and pr in cm/day."""
    ds = ds.copy()

    # --- Temperature: Kelvin → °C; leave °C as-is
    temp_c_syn = {
        "c",
        "degc",
        "deg_c",
        "degreecelsius",
        "degreescelsius",
        "celsius",
    }
    temp_k_syn = {"k", "kelvin"}
    for v in temp_vars:
        if v in ds:
            u = _norm_units(ds[v].attrs.get("units"))
            if u in temp_k_syn:
                ds[v] = ds[v] - temp_offset
                ds[v].attrs["units"] = "degC"
            elif u in temp_c_syn or "degc" in u:
                ds[v].attrs["units"] = "degC"
            elif u == "":
                # heuristic if units missing: treat >200 as Kelvin
                if np.nanmax(ds[v].values) > 200:
                    ds[v] = ds[v] - temp_offset
                ds[v].attrs["units"] = "degC"

    # --- Precipitation: flux → mm/day; leave mm(/day) as-is
    for pr_var in pr_vars:
        if pr_var in ds:
            u = _norm_units(ds[pr_var].attrs.get("units"))

            def is_kg_m2_s1(u):
                return bool(re.search(r"kg.?m-?2.?s-?1", u)) or "kg/m2/s" in u

            def is_m_s(u):
                return u in {"m/s", "ms-1", "m s-1"}

            def is_mm_day(u):
                return u in {"mm/day", "mm/d", "mmd-1", "mmday-1", "mmperday"}

            if is_kg_m2_s1(u):
                ds[pr_var] = (
                    ds[pr_var] * 8640.0
                )  # 1 kg m-2 s-1 = 86400 mm/day /10 because we need cm
                ds[pr_var].attrs["units"] = "cm/day"
            elif is_m_s(u):
                ds[pr_var] = ds[pr_var] * 1000.0 * 8640.0  # m/s → cm/day
                ds[pr_var].attrs["units"] = "cm/day"
            elif is_mm_day(u) or u == "mm":
                # Already in mm (per day or total); normalize label to cm/day if it looks daily
                ds[pr_var] = ds[pr_var] / 10  # mm → cm
                ds[pr_var].attrs["units"] = (
                    "cm/day" if "day" in u or "d-1" in u else "cm"
                )
            else:
                # Unknown units: leave untouched
                pass

            ds[pr_var] = ds[pr_var].cumsum(dim="time")  # make it rain_total

    return ds


def _resolve_names(ds_or_names):
    """Return a dict mapping canonical names to actual dataset names."""
    # Accept either an xarray Dataset or an iterable of variable names
    if hasattr(ds_or_names, "data_vars"):
        names = [str(n) for n in ds_or_names.data_vars]
    else:
        names = [str(n) for n in ds_or_names]

    lower_to_orig = {n.lower(): n for n in names}

    def pick(candidates):
        for c in candidates:
            if c in lower_to_orig:
                return lower_to_orig[c]
        return None

    # tasmax-equivalent, tasmin-equivalent, and precipitation
    vmax = pick(["tasmax", "tx"])
    vmin = pick(["tasmin", "tn"])
    vpr = pick(["pr", "rr"])

    missing = [
        label
        for label, v in [
            ("tasmax/tx", vmax),
            ("tasmin/tn", vmin),
            ("pr/rr", vpr),
        ]
        if v is None
    ]
    if missing:
        raise ValueError(f"Missing required variables: {', '.join(missing)}")

    return {"tasmax": vmax, "tasmin": vmin, "pr": vpr}


def make_var_order(ds_or_names, max_lag=5):
    """
    Build var_order like:
    [<tasmax>, <tasmin>, <pr>, <tasmax>_lag_1, <tasmin>_lag_1, <pr>_lag_1, ..., 'doy']
    where <tasmax>/<tasmin> are resolved to either tasmax/tasmin or tx/tn present in the dataset.
    """
    names = _resolve_names(ds_or_names)
    order = [names["tasmax"], names["tasmin"], names["pr"]]
    for lag in range(1, max_lag + 1):
        order += [
            f"{names['tasmax']}_lag_{lag}",
            f"{names['tasmin']}_lag_{lag}",
            f"{names['pr']}_lag_{lag}",
        ]
    order.append("doy")
    return order


def feed_secs4m(
    year, experiment_name, filepaths, predictions_dir, preprocessed_dir
):
    predictions_flpth = os.path.join(
        os.sep, predictions_dir, f"{year}_TWSO_SECS4M_{experiment_name}.nc"
    )
    print("Feeding SECS4M:")
    print(f"year: {year}")
    print(f"experiment_name: {experiment_name}")
    print(f"filepaths: {filepaths}")
    print(f"predictions_dir: {predictions_dir}")
    print(f"preprocessed_dir: {preprocessed_dir}")

    preprocessed_filepaths = [None, None, None]
    if experiment_name == "era5":
        preprocessed_filepaths = run_preprocessing_era(
            filepaths, preprocessed_dir
        )
    if experiment_name == "eobs":
        preprocessed_filepaths = run_preprocessing_eobs(
            filepaths, preprocessed_dir
        )

    pr_flpth, tasmin_flpth, tasmax_flpth = preprocessed_filepaths

    # --- If this is the last year and all *_completed.nc files exist, use them instead ---
    def completed_variant(p):
        root, ext = os.path.splitext(p)
        return f"{root}_climatologyfilled{ext or '.nc'}"

    cand_tasmin = completed_variant(tasmin_flpth)
    cand_tasmax = completed_variant(tasmax_flpth)
    cand_pr = completed_variant(pr_flpth)

    if all(os.path.exists(p) for p in (cand_tasmin, cand_tasmax, cand_pr)):
        tasmin_flpth, tasmax_flpth, pr_flpth = (
            cand_tasmin,
            cand_tasmax,
            cand_pr,
        )

    tasmin = xr.open_dataset(tasmin_flpth)
    tasmax = xr.open_dataset(tasmax_flpth)
    pr = xr.open_dataset(pr_flpth)

    if "filled_days_mask" in tasmin.variables:
        tasmin = xr.open_dataset(tasmin_flpth).drop_vars("filled_days_mask")
        tasmax = xr.open_dataset(tasmax_flpth).drop_vars("filled_days_mask")
        pr = xr.open_dataset(pr_flpth).drop_vars("filled_days_mask")

    # Select month if the dataset is EOBS because the years are all bundled
    if experiment_name == "eobs":
        tasmin = tasmin.sel(time=slice(f"{year}-01-01", f"{year}-12-31"))
        tasmax = tasmax.sel(time=slice(f"{year}-01-01", f"{year}-12-31"))
        pr = pr.sel(time=slice(f"{year}-01-01", f"{year}-12-31"))

    """ CONSTRUCT THE BINARY LAND SEA MASK """
    import cdo

    lsm_flpth = paths["lsm"]
    lsm_binary_flpth = lsm_flpth.split(".nc")[0] + "_binary.nc"

    # the original lsm is not binary, it has proportions of land and sea with values
    # between 0 and 1. Thus I convert it to binary with a threshold of 0.5
    if not os.path.exists(lsm_binary_flpth):
        lsm_ds = xr.open_dataset(lsm_flpth)
        lsm = lsm_ds["lsm"]
        lsm_binary = xr.where(lsm >= 0.5, 1, 0)
        lsm_binary.to_netcdf(lsm_binary_flpth)

    lsm_binary_remaped_flpth = (
        f'{lsm_binary_flpth.split(".nc")[0]}_remaped_{experiment_name}.nc'
    )
    cdo = cdo.Cdo()

    if not os.path.exists(lsm_binary_remaped_flpth):
        cdo.remapnn(
            tasmin_flpth,
            input=lsm_binary_flpth,
            output=lsm_binary_remaped_flpth,
        )

    """ Construct the full weather dataset """
    merged_vars = xr.merge([tasmax, tasmin, pr])

    # If 'bnds' is a dimension, drop it
    merged_vars = (
        merged_vars.drop_dims("bnds")
        if "bnds" in merged_vars.dims
        else merged_vars
    )

    # Rename (if they exist) latitude and longitude to lat, lon
    rename_dims = {
        k: v
        for k, v in {"latitude": "lat", "longitude": "lon"}.items()
        if k in merged_vars.dims
    }
    merged_vars = merged_vars.rename(rename_dims)

    merged_vars = standardize_units(merged_vars)

    """ Calculate the lag features """

    def add_lags(dataset, lag_days=5):
        ds_lagged = dataset.copy()
        for var in dataset.data_vars:
            for lag in range(1, lag_days + 1):
                lag_name = f"{var}_lag_{lag}"
                ds_lagged[lag_name] = dataset[var].shift(time=lag)
        return ds_lagged

    merged_vars_lagged = add_lags(merged_vars, lag_days=5)

    start_date = pd.Timestamp(year=year, month=month_start, day=1)
    end_date = start_date + pd.Timedelta(days=days_to_emulate)
    # Slice the dataset using the calculated start and end date
    merged_vars_lagged_slice = merged_vars_lagged.sel(
        time=slice(start_date, end_date)
    )

    """ Calculate the DOY for each time point and create a DataArray """
    doy = pd.to_datetime(merged_vars_lagged_slice["time"].values).dayofyear
    doy_1d = xr.DataArray(
        doy,
        coords=[merged_vars_lagged_slice["time"]],
        dims=["time"],
        name="doy",
    )

    # Now expand the DOY DataArray to include lat and lon dimensions
    # Use the broadcasting mechanism within xarray
    doy_broadcasted = doy_1d.broadcast_like(merged_vars_lagged_slice)
    doy_broadcasted = doy_broadcasted.transpose("time", "lat", "lon")
    doy_broadcasted = (
        doy_broadcasted - np.min(doy_broadcasted) + 1
    )  # start it from day1 to 210

    """ Add the DOY variable to the dataset """
    merged_vars_lagged_slice["doy"] = doy_broadcasted

    """ Transpose the featue space as is for the training of the model """
    var_order = make_var_order(merged_vars)

    merged_vars_lagged_slice_reordered = merged_vars_lagged_slice[var_order]

    # Convert the Dataset to a dictionary of numpy arrays
    dict_of_arrays = {}
    for var in merged_vars_lagged_slice_reordered.data_vars:
        dict_of_arrays[var] = merged_vars_lagged_slice_reordered[var].values
    # stack the variables along a new axis
    np_reordered = np.stack(
        [
            dict_of_arrays[var]
            for var in merged_vars_lagged_slice_reordered.data_vars
        ],
        axis=-1,
    )

    def reshape_to_batches(array, batch_size):
        """
        Reshape the array into batches along the time dimension.

        Parameters:
            array (np.ndarray): The input array of shape (time, lat, lon, vars).
            batch_size (int): The size of each batch along the time dimension.

        Returns:
            reshaped_array (np.ndarray): The reshaped array.
        """
        original_shape = array.shape
        num_batches = original_shape[0] // batch_size
        reshaped_array = array.reshape(
            num_batches, batch_size, *original_shape[1:]
        )

        return reshaped_array

    batch_size = 6

    np_reordered_batched = reshape_to_batches(np_reordered, batch_size)

    def flatten_lat_lon(array):
        """
        Flatten the lat and lon dimensions of the array.
        Parameters:
            array (np.ndarray): The input array with shape (any, any, lat, lon, vars).
        Returns:
            flattened_array (np.ndarray): The flattened array.
            original_shape (tuple): The original shape of the input array.
        """
        original_shape = array.shape
        new_shape = (
            original_shape[0],
            original_shape[1],
            original_shape[2] * original_shape[3],
            original_shape[4],
        )
        flattened_array = array.reshape(new_shape)

        return flattened_array

    np_reordered_batched_flat = flatten_lat_lon(np_reordered_batched)
    np_reordered_batched_flat = np.moveaxis(np_reordered_batched_flat, 2, 0)

    model = tf.keras.models.load_model(model_file)
    predictions = model.predict(np_reordered_batched_flat)

    def expand_to_batches(array, new_dim_size):
        expanded_array = np.repeat(
            array[:, :, np.newaxis], new_dim_size, axis=2
        )
        return expanded_array

    batch_size = 6
    predictions_batched = expand_to_batches(predictions, batch_size)

    """
    np_reordered_batched_flat AFTER changing back axes:  (batches, days, samples, features)
    Reshaped back to original shape: (batches, 6 days, 196 lats, 310 lons, features)
    """
    predictions_batched_reordered = np.moveaxis(predictions_batched, 0, 2)
    predictions_batched_latlon_shape = (
        np_reordered_batched.shape[0],
        np_reordered_batched.shape[1],
        np_reordered_batched.shape[2],
        np_reordered_batched.shape[3],
        1,
    )

    predictions_batched_latlon = predictions_batched_reordered.reshape(
        predictions_batched_latlon_shape
    )
    predictions_final_shape = (
        np_reordered.shape[0],
        np_reordered.shape[1],
        np_reordered.shape[2],
        1,
    )

    predictions_final = predictions_batched_latlon.reshape(
        predictions_final_shape
    )

    pred_xr = xr.DataArray(
        predictions_final.squeeze(),  # Remove the singleton dimension
        dims=["time", "lat", "lon"],
        coords={
            "time": merged_vars_lagged_slice.coords["time"],
            "lat": merged_vars_lagged_slice.coords["lat"],
            "lon": merged_vars_lagged_slice.coords["lon"],
        },
        name=f"{year}_TWSO_predictions_{experiment_name}",
    )

    """ Mask out the sea """
    lsm_binary_remaped = xr.open_dataset(lsm_binary_remaped_flpth)

    if "bnds" in lsm_binary_remaped.dims:
        lsm_binary_remaped = lsm_binary_remaped.drop_dims("bnds")

    if "time" in lsm_binary_remaped.dims:
        lsm_binary_remaped = lsm_binary_remaped.isel(time=0).drop("time")

    def normalize_latlon(ds):
        """Rename latitude/longitude coords/dims to lat/lon if needed."""
        rename = {}
        for old, new in [("latitude", "lat"), ("longitude", "lon")]:
            if old in ds.dims or old in ds.coords:
                rename[old] = new
        if rename:
            ds = ds.rename(rename)
        return ds

    # Normalize both objects
    pred_xr_norm = normalize_latlon(pred_xr)
    lsm_norm = normalize_latlon(lsm_binary_remaped)

    # Expand the mask to match the dataset's time dimension
    lsm_binary_remaped_br = lsm_norm.expand_dims(time=pred_xr.time)

    lsm_binary_remaped_br = lsm_binary_remaped_br.transpose(
        "time", "lat", "lon"
    )

    pred_xr_masked = pred_xr_norm.where(lsm_binary_remaped_br == 1)

    # If pred_xr_masked is a Dataset, set the correct variable name
    if isinstance(pred_xr_masked, xr.Dataset):
        pred_xr_masked = pred_xr_masked.rename(
            {list(pred_xr_masked.data_vars)[0]: f"TWSO_{year}"}
        )
    elif isinstance(pred_xr_masked, xr.DataArray):
        # If it's a DataArray, rename it directly
        pred_xr_masked = pred_xr_masked.rename(f"TWSO_{year}")
    pred_xr_masked.to_netcdf(predictions_flpth)
    print(f"Finished predictions with {experiment_name}: {predictions_flpth}")
    # Then add the appropriate metadata
    add_metadata(predictions_flpth, "Odysseas Vlachopoulos")

    return predictions_flpth
