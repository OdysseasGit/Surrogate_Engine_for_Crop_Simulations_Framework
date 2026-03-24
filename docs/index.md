<!--
SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos

SPDX-License-Identifier: CC-BY-4.0
-->


# Welcome to secs4m's documentation!

[![CI](https://gitlab.dkrz.de/bm1159/plugins4freva/secs4m/badges/main/pipeline.svg)](https://gitlab.dkrz.de/bm1159/plugins4freva/secs4m/-/pipelines?page=1&scope=all&ref=main)
[![Code coverage](https://gitlab.dkrz.de/bm1159/plugins4freva/secs4m/badges/main/coverage.svg)](https://gitlab.dkrz.de/bm1159/plugins4freva/secs4m/-/graphs/main/charts)
[![prod-test](https://img.shields.io/badge/Production-Test-ff33fc.svg)](https://gitlab.dkrz.de)
[![func-test](https://img.shields.io/badge/Functional-Test-brown.svg)](https://gitlab.dkrz.de)
[![Docs](https://img.shields.io/badge/docs-Passed-green.svg)](https://gitlab.dkrz.de)

This repository contains a **FREVA plugin** that runs the **SECS4M**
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

The source code of secs4m is licensed under proprietary.

If not stated otherwise, the contents of this documentation is licensed
under CC-BY-4.0.

## Indices and tables

-   {ref}`genindex`
-   {ref}`modindex`
-   {ref}`search` -->
