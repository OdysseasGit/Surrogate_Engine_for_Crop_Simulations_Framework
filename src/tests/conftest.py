# SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos
#
# SPDX-License-Identifier: LicenseRef-Proprietary

"""pytest configuration script for secs4m."""


from collections.abc import Iterator

import pytest


def update_evaluation_system_config() -> None:
    """
    Update the evaluation system test configuration.

    Parameters:
        None

    Returns:
        None
    """
    import configparser

    evaluation_system_config_file = "plugin_env/freva/evaluation_system.conf"
    config = configparser.ConfigParser()
    config.read(evaluation_system_config_file)
    config.sections()
    config["evaluation_system"]["db.host"] = "127.0.0.1"
    config["evaluation_system"]["db.user"] = "freva"
    config["evaluation_system"]["db.passwd"] = "T3st"
    config["evaluation_system"]["db.db"] = "freva"
    config["evaluation_system"]["db.port"] = "3306"
    config["evaluation_system"]["solr.host"] = "localhost"
    with open(evaluation_system_config_file, "w") as f:
        config.write(f)


def update_drs_config() -> None:
    """
    Update the DRS test configuration.

    Parameters:
        None

    Returns:
        None
    """
    import toml

    drs_config_file = "data/drs_config.toml"
    config = toml.load(drs_config_file)

    # TODO: Add your custom DRS configuration here
    config["custom-cmip6"] = {
        "root_path": "/home/freva/work/ik1017/CMIP6/data",
        "drs_format": "cmip6",
        "defaults": {"project": "cmip6"},
    }

    with open(drs_config_file, "w") as file:
        toml.dump(config, file)


@pytest.fixture(scope="session")
def update_freva_configs() -> Iterator[None]:
    """
    Prepare the FREVA-related test configuration once per test session.

    Parameters:
        None

    Returns:
        None
    """
    try:
        update_evaluation_system_config()
        update_drs_config()
        print("Configuration updated successfully.")
    except Exception as e:
        raise e
    yield
