# SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""Compute SECSF predictions from a JSON configuration file.

This module reads the Freva wrapper-generated JSON payload, runs the SECSF
prediction pipeline, and writes the resulting output filepath back for the
wrapper to consume.
"""
import json
import sys
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from secsf.pipeline import feed_secsf
else:
    from .pipeline import feed_secsf


def main(config_path: str) -> None:
    """
    Run the SECSF compute pipeline from a JSON configuration file.

    Parameters:
        config_path: str
            Path to the JSON configuration file consumed by the
            compute script.

    Returns:
        None
    """
    with open(config_path) as f:
        cfg: dict[str, Any] = json.load(f)

    year = int(cfg["year"])
    experiment_name = cfg["experiment_name"]
    filepaths = cfg["filepaths"]
    predictions_dir = cfg["predictions_dir"]
    preprocessed_dir = cfg["preprocessed_dir"]
    crop_type = cfg["crop_type"].lower()

    result_file = feed_secsf(
        year=year,
        experiment_name=experiment_name,
        filepaths=filepaths,
        predictions_dir=predictions_dir,
        preprocessed_dir=preprocessed_dir,
        crop_type=crop_type,
    )
    print(f"✅ Finished predictions for {experiment_name} -> {result_file}")

    result_filepath = cfg.get("result_filepath")
    if result_filepath:
        with open(result_filepath, "w") as f:
            f.write(result_file.strip() + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(f"Usage: {sys.argv[0]} path_to_config.json")
    main(sys.argv[1])
