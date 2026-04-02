<!--
SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos

SPDX-License-Identifier: CC-BY-SA-4.0
-->

# Welcome to SECSF's documentation!

[![CI](https://gitlab.dkrz.de/bm1159/plugins4freva/secsf/badges/main/pipeline.svg)](https://gitlab.dkrz.de/bm1159/plugins4freva/secsf/-/pipelines?page=1&scope=all&ref=main)
[![Code coverage](https://gitlab.dkrz.de/bm1159/plugins4freva/secsf/badges/main/coverage.svg)](https://gitlab.dkrz.de/bm1159/plugins4freva/secsf/-/graphs/main/charts)
[![Docs](https://img.shields.io/badge/docs-Passed-green.svg)](https://bm1159.gitlab-pages.dkrz.de/plugins4freva/secsf/docs/)
<!-- [![Functional](https://img.shields.io/badge/Functional-Test-brown.svg)](https://bm1159.gitlab-pages.dkrz.de/plugins4freva/secsf/func_test/) -->
[![Production](https://img.shields.io/badge/Production-Test-ff33fc.svg)](https://bm1159.gitlab-pages.dkrz.de/plugins4freva/secsf/prod_test/)
[![Code style: black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://github.com/psf/black)
[![Imports: isort](https://img.shields.io/badge/%20imports-isort-%231674b1?style=flat&labelColor=ef8336)](https://pycqa.github.io/isort/)
[![PEP8](https://img.shields.io/badge/code%20style-pep8-orange.svg)](https://www.python.org/dev/peps/pep-0008/)
<!-- [![Checked with mypy](http://www.mypy-lang.org/static/mypy_badge.svg)](http://mypy-lang.org/) -->
[![REUSE status](https://api.reuse.software/badge/gitlab.dkrz.de/bm1159/plugins4freva/secsf)](https://api.reuse.software/badge/gitlab.dkrz.de/bm1159/plugins4freva/secsf)

This repository contains a **FREVA plugin** that runs the **SECSF**
surrogate crop model for maize using **daily ERA5** or **daily E-OBS**
forcing data selected from the **FREVA Databrowser (Solr)**. The workflow
covers input selection, preprocessing into the FREVA cache, model inference,
NetCDF output generation, metadata enrichment, and optional indexing of the
results back into the Databrowser.

## How to cite this software

```{eval-rst}
.. card:: Please do cite this software!

   .. tab-set::

      .. tab-item:: APA

         .. citation-info::
            :format: apalike

      .. tab-item:: BibTex

         .. citation-info::
            :format: bibtex

      .. tab-item:: RIS

         .. citation-info::
            :format: ris

      .. tab-item:: Endnote

         .. citation-info::
            :format: endnote

      .. tab-item:: CFF

         .. citation-info::
            :format: cff
```

```{toctree}
---
maxdepth: 1
caption: "Contents:"
---
overview
background
setup
api
changelog
contributing
license
```


<!-- # License information

The source code of secsf is licensed under proprietary.

If not stated otherwise, the contents of this documentation is licensed
under CC-BY-4.0.

## Indices and tables

-   {ref}`genindex`
-   {ref}`modindex`
-   {ref}`search` -->
