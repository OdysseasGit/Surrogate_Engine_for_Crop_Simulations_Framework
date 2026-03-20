# SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos
#
# SPDX-License-Identifier: LicenseRef-Proprietary


from collections.abc import Iterator


def test_prepare_freva(update_freva_configs: Iterator[None]) -> None:
    """
    Verify that the FREVA configuration fixture runs successfully.

    Parameters:
        update_freva_configs: Iterator[None]
            The fixture that prepares the FREVA configuration.

    Returns:
        None
    """
