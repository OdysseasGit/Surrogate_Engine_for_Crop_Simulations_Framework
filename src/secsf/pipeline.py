# SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""Data feeding pipeline for SECSF using ERA5 and 0.25-degree EOBS inputs.

This module preprocesses the input weather files, prepares the feature arrays,
runs the SECSF model inference, masks the outputs with the land-sea mask, and
writes the final NetCDF prediction product.
"""
from __future__ import annotations

import os
import re
import zipfile
from collections.abc import Iterable, Sequence
from typing import Any

import numpy as np
import pandas as pd
import tensorflow as tf
import tensorflow.keras.backend as K
import xarray as xr
import yaml

from .module_add_metadata_plugin import add_metadata
from .module_guardrail_preprocess_eobs_plugin import run_preprocessing_eobs
from .module_guardrail_preprocess_era5_plugin import run_preprocessing_era

month_start = 5
days_to_emulate = 240

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(BASE_DIR)
yml_path = os.path.join(parent_dir, "../plugin-paths.yml")
with open(yml_path, "r") as f:
    cfg_paths = yaml.safe_load(f)
paths = cfg_paths["paths"]

models: dict[str, tuple[str, str]] = {
    "maize": (os.path.join(BASE_DIR, "secs4m_model.h5"), "SECS4M"),
    "spring-barley": (os.path.join(BASE_DIR, "secs4sb_model.h5"), "SECS4SB"),
}


def _norm_units(u: str | None) -> str:
    """
    Normalize a unit string for later comparisons.

    Parameters:
        u: str | None
            The original unit string.

    Returns:
        normalized_units: str
            The normalized unit string.
    """
    if u is None:
        return ""
    u = u.lower().replace("°", "deg")
    return re.sub(r"\s+", "", u)


def standardize_units(
    ds: xr.Dataset,
    temp_vars: Sequence[str] = ("tasmax", "tasmin", "tx", "tn"),
    pr_vars: Sequence[str] = ("pr", "rr"),
    temp_offset: float = 273.15,
) -> xr.Dataset:
    """
    Standardize temperature and precipitation units in a dataset:
    - Temperature:   → °C
    - Precipitation: → cm/day

    Parameters:
        ds: xr.Dataset
            The input dataset with raw weather variables.
        temp_vars: Sequence[str]
            The temperature variables to convert to degrees Celsius.
        pr_vars: Sequence[str]
            The precipitation variables to convert to centimeters per day.
        temp_offset: float
            The Kelvin-to-Celsius offset.

    Returns:
        standardized_dataset: xr.Dataset
            A copy of the dataset with standardized units.
    """
    ds = ds.copy()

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

    for pr_var in pr_vars:
        if pr_var in ds:
            u = _norm_units(ds[pr_var].attrs.get("units"))

            def is_kg_m2_s1(u: str) -> bool:
                """
                Check whether a precipitation unit is kg m-2 s-1.

                Parameters:
                    u: str
                        The unit string to evaluate.

                Returns:
                    matches: bool
                        True if the unit represents kg m-2 s-1.
                """
                return bool(re.search(r"kg.?m-?2.?s-?1", u)) or "kg/m2/s" in u

            def is_m_s(u: str) -> bool:
                """
                Check whether a precipitation unit is meters per second.

                Parameters:
                    u: str
                        The unit string to evaluate.

                Returns:
                    matches: bool
                        True if the unit represents meters per second.
                """
                return u in {"m/s", "ms-1", "m s-1"}

            def is_mm_day(u: str) -> bool:
                """
                Check whether a precipitation unit is millimeters per day.

                Parameters:
                    u: str
                        The unit string to evaluate.

                Returns:
                    matches: bool
                        True if the unit represents millimeters per day.
                """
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


def _resolve_names(ds_or_names: xr.Dataset | Iterable[str]) -> dict[str, str]:
    """
    Resolve canonical SECSF variable names for a dataset.

    Parameters:
        ds_or_names: xr.Dataset | Iterable[str]
            A dataset or iterable of variable names to inspect.

    Returns:
        resolved_names: dict[str, str]
            A mapping from canonical names to actual dataset variable names.
    """
    if hasattr(ds_or_names, "data_vars"):
        names = [str(n) for n in ds_or_names.data_vars]
    else:
        names = [str(n) for n in ds_or_names]

    lower_to_orig = {n.lower(): n for n in names}

    def pick(candidates: Sequence[str]) -> str | None:
        """
        Pick the first matching variable candidate.

        Parameters:
            candidates: Sequence[str]
                Candidate variable names to look for.

        Returns:
            variable_name: str | None
                The first matching variable name, if available.
        """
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

    assert vmax is not None
    assert vmin is not None
    assert vpr is not None

    return {"tasmax": vmax, "tasmin": vmin, "pr": vpr}


def make_var_order(
    ds_or_names: xr.Dataset | Iterable[str], max_lag: int = 5
) -> list[str]:
    """
    Build the ordered feature list for the SECSF model input.

    Parameters:
        ds_or_names: xr.Dataset | Iterable[str]
            A dataset or iterable of variable names to inspect.
        max_lag: int
            The maximum lag to include for each weather variable.

    Returns:
        variable_order: list[str]
            The feature order expected by the model.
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


def _preprocess_inputs(
    experiment_name: str,
    filepaths: Sequence[str],
    preprocessed_dir: str,
) -> tuple[str, str, str]:
    """
    Preprocess the weather input files for the requested experiment.

    Parameters:
        experiment_name: str
            The experiment type, e.g. `era5` or `eobs`.
        filepaths: Sequence[str]
            The input weather file paths.
        preprocessed_dir: str
            The directory in which preprocessed intermediates will be written.

    Returns:
        preprocessed_filepaths: tuple[str, str, str]
            The precipitation, tasmin, and tasmax filepaths.
    """
    preprocessed_filepaths: list[str]
    if experiment_name == "era5":
        preprocessed_filepaths = run_preprocessing_era(
            filepaths, preprocessed_dir
        )
    elif experiment_name == "eobs":
        preprocessed_filepaths = run_preprocessing_eobs(
            filepaths, preprocessed_dir
        )
    else:
        raise ValueError(f"Unsupported experiment_name: {experiment_name}")

    pr_flpth, tasmin_flpth, tasmax_flpth = preprocessed_filepaths
    if not pr_flpth or not tasmin_flpth or not tasmax_flpth:
        raise ValueError(
            "Missing preprocessed filepaths for one or more required variables."
        )
    return pr_flpth, tasmin_flpth, tasmax_flpth


def _completed_variant(filepath: str) -> str:
    """
    Build the climatology-filled variant of a preprocessed filepath.

    Parameters:
        filepath: str
            The original preprocessed filepath.

    Returns:
        completed_path: str
            The filepath of the climatology-filled variant.
    """
    root, ext = os.path.splitext(filepath)
    return f"{root}_climatologyfilled{ext or '.nc'}"


def _select_completed_variants(
    pr_flpth: str, tasmin_flpth: str, tasmax_flpth: str
) -> tuple[str, str, str]:
    """
    Prefer climatology-filled files when all of them are available.

    Parameters:
        pr_flpth: str
            The precipitation filepath.
        tasmin_flpth: str
            The minimum temperature filepath.
        tasmax_flpth: str
            The maximum temperature filepath.

    Returns:
        selected_filepaths: tuple[str, str, str]
            The precipitation, tasmin, and tasmax filepaths to use.
    """
    cand_tasmin = _completed_variant(tasmin_flpth)
    cand_tasmax = _completed_variant(tasmax_flpth)
    cand_pr = _completed_variant(pr_flpth)

    if all(os.path.exists(p) for p in (cand_tasmin, cand_tasmax, cand_pr)):
        return cand_pr, cand_tasmin, cand_tasmax
    return pr_flpth, tasmin_flpth, tasmax_flpth


def _open_weather_datasets(
    experiment_name: str,
    year: int,
    pr_flpth: str,
    tasmin_flpth: str,
    tasmax_flpth: str,
) -> tuple[xr.Dataset, xr.Dataset, xr.Dataset]:
    """
    Open and normalize the input weather datasets.

    Select year if the dataset is EOBS because the years are all bundled together.

    Parameters:
        experiment_name: str
            The experiment type, e.g. `era5` or `eobs`.
        year: int
            The target year to emulate.
        pr_flpth: str
            The precipitation filepath.
        tasmin_flpth: str
            The minimum temperature filepath.
        tasmax_flpth: str
            The maximum temperature filepath.

    Returns:
        datasets: tuple[xr.Dataset, xr.Dataset, xr.Dataset]
            The precipitation, tasmin, and tasmax datasets.
    """
    tasmin = xr.open_dataset(tasmin_flpth)
    tasmax = xr.open_dataset(tasmax_flpth)
    pr = xr.open_dataset(pr_flpth)

    if "filled_days_mask" in tasmin.variables:
        tasmin = xr.open_dataset(tasmin_flpth).drop_vars("filled_days_mask")
        tasmax = xr.open_dataset(tasmax_flpth).drop_vars("filled_days_mask")
        pr = xr.open_dataset(pr_flpth).drop_vars("filled_days_mask")

    if experiment_name == "eobs":
        tasmin = tasmin.sel(time=slice(f"{year}-01-01", f"{year}-12-31"))
        tasmax = tasmax.sel(time=slice(f"{year}-01-01", f"{year}-12-31"))
        pr = pr.sel(time=slice(f"{year}-01-01", f"{year}-12-31"))

    return pr, tasmin, tasmax


def _build_binary_land_sea_mask(
    tasmin_flpth: str, experiment_name: str
) -> str:
    """
    Build and remap the binary land-sea mask for the current experiment.

    Parameters:
        tasmin_flpth: str
            The tasmin filepath used as the remapping target grid.
        experiment_name: str
            The experiment type, e.g. `era5` or `eobs`.

    Returns:
        mask_filepath: str
            The filepath of the remapped binary land-sea mask.
    """
    import cdo

    cdo = cdo.Cdo()

    lsm_flpth = paths["lsm"]
    lsm_binary_flpth = lsm_flpth.split(".nc")[0] + "_binary.nc"

    if not os.path.exists(lsm_binary_flpth):
        lsm_ds = xr.open_dataset(lsm_flpth)
        lsm = lsm_ds["lsm"]
        lsm_binary = xr.where(lsm >= 0.5, 1, 0)
        lsm_binary.to_netcdf(lsm_binary_flpth)

    lsm_binary_remaped_flpth = (
        f'{lsm_binary_flpth.split(".nc")[0]}_remaped_{experiment_name}.nc'
    )

    if not os.path.exists(lsm_binary_remaped_flpth):
        cdo.remapnn(
            tasmin_flpth,
            input=lsm_binary_flpth,
            output=lsm_binary_remaped_flpth,
        )

    return lsm_binary_remaped_flpth


def add_lags(dataset: xr.Dataset, lag_days: int = 5) -> xr.Dataset:
    """
    Add lagged copies of each weather variable to a dataset.

    Parameters:
        dataset: xr.Dataset
            The dataset to augment with lagged variables.
        lag_days: int
            The number of lag days to add per variable.

    Returns:
        lagged_dataset: xr.Dataset
            The dataset with lagged variables included.
    """
    ds_lagged = dataset.copy()
    for var in dataset.data_vars:
        for lag in range(1, lag_days + 1):
            lag_name = f"{var}_lag_{lag}"
            ds_lagged[lag_name] = dataset[var].shift(time=lag)
    return ds_lagged


def _prepare_weather_features(
    year: int,
    tasmax: xr.Dataset,
    tasmin: xr.Dataset,
    pr: xr.Dataset,
) -> tuple[xr.Dataset, xr.Dataset]:
    """
    Merge and transform the weather datasets into model-ready features.

    Parameters:
        year: int
            The target year to emulate.
        tasmax: xr.Dataset
            The maximum temperature dataset.
        tasmin: xr.Dataset
            The minimum temperature dataset.
        pr: xr.Dataset
            The precipitation dataset.

    Returns:
        prepared_datasets: tuple[xr.Dataset, xr.Dataset]
            The merged weather dataset and its lagged sliced feature dataset.
    """
    merged_vars = xr.merge([tasmax, tasmin, pr])
    merged_vars = (
        merged_vars.drop_dims("bnds")
        if "bnds" in merged_vars.dims
        else merged_vars
    )
    rename_dims = {
        k: v
        for k, v in {"latitude": "lat", "longitude": "lon"}.items()
        if k in merged_vars.dims
    }
    merged_vars = merged_vars.rename(rename_dims)
    merged_vars = standardize_units(merged_vars)

    merged_vars_lagged = add_lags(merged_vars, lag_days=5)
    start_date = pd.Timestamp(year=year, month=month_start, day=1)
    end_date = start_date + pd.Timedelta(days=days_to_emulate)
    merged_vars_lagged_slice = merged_vars_lagged.sel(
        time=slice(start_date, end_date)
    )

    doy = pd.to_datetime(merged_vars_lagged_slice["time"].values).dayofyear
    doy_1d = xr.DataArray(
        doy,
        coords=[merged_vars_lagged_slice["time"]],
        dims=["time"],
        name="doy",
    )
    doy_broadcasted = doy_1d.broadcast_like(merged_vars_lagged_slice)
    doy_broadcasted = doy_broadcasted.transpose("time", "lat", "lon")
    doy_broadcasted = doy_broadcasted - np.min(doy_broadcasted) + 1
    merged_vars_lagged_slice["doy"] = doy_broadcasted
    return merged_vars, merged_vars_lagged_slice


def reshape_to_batches(array: np.ndarray, batch_size: int) -> np.ndarray:
    """
    Reshape the array into batches along the time dimension.

    Parameters:
        array: np.ndarray
            The input array of shape `(time, lat, lon, vars)`.
        batch_size: int
            The size of each batch along the time dimension.

    Returns:
        reshaped_array: np.ndarray
            The reshaped array.
    """
    original_shape = array.shape
    num_batches = original_shape[0] // batch_size
    return array.reshape(num_batches, batch_size, *original_shape[1:])


def flatten_lat_lon(array: np.ndarray) -> np.ndarray:
    """
    Flatten the lat and lon dimensions of the array.

    Parameters:
        array: np.ndarray
            The input array with shape `(any, any, lat, lon, vars)`.

    Returns:
        flattened_array: np.ndarray
            The flattened array.
    """
    original_shape = array.shape
    new_shape = (
        original_shape[0],
        original_shape[1],
        original_shape[2] * original_shape[3],
        original_shape[4],
    )
    return array.reshape(new_shape)


def expand_to_batches(array: np.ndarray, new_dim_size: int) -> np.ndarray:
    """
    Expand the prediction array along a new batch dimension.

    Parameters:
        array: np.ndarray
            The prediction array to expand.
        new_dim_size: int
            The size of the inserted dimension.

    Returns:
        expanded_array: np.ndarray
            The expanded prediction array.
    """
    return np.repeat(array[:, :, np.newaxis], new_dim_size, axis=2)


def _dataset_to_feature_array(
    merged_vars: xr.Dataset, merged_vars_lagged_slice: xr.Dataset
) -> tuple[np.ndarray, xr.Dataset]:
    """
    Convert the lagged weather dataset into the model input array.

    Parameters:
        merged_vars: xr.Dataset
            The merged weather dataset without lag features.
        merged_vars_lagged_slice: xr.Dataset
            The lagged and time-sliced weather dataset.

    Returns:
        feature_data: tuple[np.ndarray, xr.Dataset]
            The stacked model input array and the reordered feature dataset.
    """
    var_order = make_var_order(merged_vars)
    reordered = merged_vars_lagged_slice[var_order]
    dict_of_arrays = {
        var: reordered[var].values for var in reordered.data_vars
    }
    np_reordered = np.stack(
        [dict_of_arrays[var] for var in reordered.data_vars],
        axis=-1,
    )
    return np_reordered, reordered


def _run_model_inference(
    np_reordered: np.ndarray, model_file: str
) -> np.ndarray:
    """
    Run the SECSF model on the prepared feature array.

    The input feature array is first reshaped into fixed-length time batches,
    then flattened across the spatial dimensions so the model can predict one
    sample series per grid cell. After inference, the predictions are expanded
    back to the batched layout and finally reshaped to the original
    `(time, lat, lon, 1)` structure expected by the downstream xarray code.

    Parameters:
        np_reordered: np.ndarray
            The stacked weather feature array.
        model_file: str
            filepath of the crop specific surrogate model

    Returns:
        predictions_final: np.ndarray
            The prediction array reshaped back to `(time, lat, lon, 1)`.
    """
    batch_size = 6
    np_reordered_batched = reshape_to_batches(np_reordered, batch_size)
    np_reordered_batched_flat = flatten_lat_lon(np_reordered_batched)
    np_reordered_batched_flat = np.moveaxis(np_reordered_batched_flat, 2, 0)

    model = tf.keras.models.load_model(model_file)
    predictions = model.predict(np_reordered_batched_flat)
    predictions_batched = expand_to_batches(predictions, batch_size)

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
    return predictions_batched_latlon.reshape(predictions_final_shape)


def normalize_latlon(
    ds: xr.Dataset | xr.DataArray,
) -> xr.Dataset | xr.DataArray:
    """
    Normalize latitude and longitude names to `lat` and `lon`.

    Parameters:
        ds: xr.Dataset | xr.DataArray
            The object whose coordinate names should be normalized.

    Returns:
        normalized_dataset: xr.Dataset | xr.DataArray
            The normalized dataset or data array.
    """
    rename = {}
    for old, new in [("latitude", "lat"), ("longitude", "lon")]:
        if old in ds.dims or old in ds.coords:
            rename[old] = new
    if rename:
        ds = ds.rename(rename)
    return ds


def _mask_predictions(
    pred_xr: xr.DataArray, lsm_binary_remaped_flpth: str, year: int
) -> xr.DataArray | xr.Dataset:
    """
    Mask model predictions with the binary land-sea mask.

    Parameters:
        pred_xr: xr.DataArray
            The unmasked prediction data array.
        lsm_binary_remaped_flpth: str
            The filepath to the remapped binary land-sea mask.
        year: int
            The target year to embed in the output variable name.

    Returns:
        masked_predictions: xr.DataArray | xr.Dataset
            The masked prediction object with the expected output name.
    """
    lsm_binary_remaped = xr.open_dataset(lsm_binary_remaped_flpth)
    if "bnds" in lsm_binary_remaped.dims:
        lsm_binary_remaped = lsm_binary_remaped.drop_dims("bnds")
    if "time" in lsm_binary_remaped.dims:
        lsm_binary_remaped = lsm_binary_remaped.isel(time=0).drop("time")

    pred_xr_norm = normalize_latlon(pred_xr)
    lsm_norm = normalize_latlon(lsm_binary_remaped)
    lsm_binary_remaped_br = lsm_norm.expand_dims(time=pred_xr.time)
    lsm_binary_remaped_br = lsm_binary_remaped_br.transpose(
        "time", "lat", "lon"
    )
    pred_xr_masked = pred_xr_norm.where(lsm_binary_remaped_br == 1)

    if isinstance(pred_xr_masked, xr.Dataset):
        return pred_xr_masked.rename(
            {list(pred_xr_masked.data_vars)[0]: f"twso"}
        )
    return pred_xr_masked.rename(f"twso")


def feed_secsf(
    year: int,
    experiment_name: str,
    filepaths: Sequence[str],
    predictions_dir: str,
    preprocessed_dir: str,
    crop_type: str,
) -> str:
    """
    Run the end-to-end SECSF prediction pipeline.

    Parameters:
        year: int
            The year to emulate.
        experiment_name: str
            The experiment type, e.g. `era5` or `eobs`.
        filepaths: Sequence[str]
            The input weather file paths.
        predictions_dir: str
            The directory in which the prediction file will be written.
        preprocessed_dir: str
            The directory in which preprocessed intermediates will be written.
        crop_type: str
            The crop type that indicates what model to use.

    Returns:
        predictions_flpth: str
            The final path to the generated prediction NetCDF file.
    """
    model_file, model_name = models[crop_type]
    predictions_flpth = os.path.join(
        os.sep,
        predictions_dir,
        f"twso_{model_name.lower()}_{crop_type}_{experiment_name}_{year}.nc",
    )
    print("🌾 Feeding SECSF with the following setup:")
    print(f"  📅 year: {year}")
    print(f"  🧪 experiment_name: {experiment_name}")
    print(f"  🌱 crop_type: {crop_type}")
    print(f"  📂 filepaths: {filepaths}")
    print(f"  🗂️ predictions_dir: {predictions_dir}")
    print(f"  🧹 preprocessed_dir: {preprocessed_dir}")

    pr_flpth, tasmin_flpth, tasmax_flpth = _preprocess_inputs(
        experiment_name, filepaths, preprocessed_dir
    )
    pr_flpth, tasmin_flpth, tasmax_flpth = _select_completed_variants(
        pr_flpth, tasmin_flpth, tasmax_flpth
    )
    pr, tasmin, tasmax = _open_weather_datasets(
        experiment_name, year, pr_flpth, tasmin_flpth, tasmax_flpth
    )
    lsm_binary_remaped_flpth = _build_binary_land_sea_mask(
        tasmin_flpth, experiment_name
    )
    merged_vars, merged_vars_lagged_slice = _prepare_weather_features(
        year, tasmax, tasmin, pr
    )
    np_reordered, _ = _dataset_to_feature_array(
        merged_vars, merged_vars_lagged_slice
    )
    predictions_final = _run_model_inference(np_reordered, model_file)

    pred_xr = xr.DataArray(
        predictions_final.squeeze(),
        dims=["time", "lat", "lon"],
        coords={
            "time": merged_vars_lagged_slice.coords["time"],
            "lat": merged_vars_lagged_slice.coords["lat"],
            "lon": merged_vars_lagged_slice.coords["lon"],
        },
        name=f"twso",
    )

    pred_xr_masked = _mask_predictions(pred_xr, lsm_binary_remaped_flpth, year)
    pred_xr_masked.to_netcdf(predictions_flpth)
    add_metadata(
        predictions_flpth, crop_type, model_name, "Odysseas Vlachopoulos"
    )
    name, _ = os.path.splitext(predictions_flpth)
    zip_path = f"{name}.zip"
    with zipfile.ZipFile(zip_path, "w") as zipf:
        zipf.write(predictions_flpth, predictions_dir)
    return predictions_flpth
