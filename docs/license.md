<!--
SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos

SPDX-License-Identifier: CC-BY-SA-4.0
-->

# License

This repository uses different licenses for different categories of content.

## 1. Software and NetCDF files

Unless stated otherwise, all software source code and all NetCDF files
(`*.nc`) in this repository are licensed under the:

**GNU General Public License v3.0 or later**

SPDX identifier: `GPL-3.0-or-later`

A copy of the license text is available at:

- `LICENSES/GPL-3.0-or-later.txt`

## 2. Documentation

Unless stated otherwise, all documentation in this repository is licensed under
the:

**Creative Commons Attribution-ShareAlike 4.0 International**

SPDX identifier: `CC-BY-SA-4.0`

A copy of the license text is available at:

- `LICENSES/CC-BY-SA-4.0.txt`

## 3. Exceptions

Any file or directory that contains an explicit SPDX license identifier,
separate copyright notice, or third-party license notice takes precedence over
this general licensing map.


## REUSE metadata

- File-level licensing and copyright information is encoded with SPDX headers
  and, where needed, `.license` sidecar files.
- To verify the repository metadata, run `make reuse-annotate` or
  `venv/bin/reuse lint`.
