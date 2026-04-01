<!--
SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos

SPDX-License-Identifier: CC-BY-SA-4.0
-->

# Background on SECSF

SECSF is the scientific model behind this plugin. While the FREVA wrapper in
this repository focuses on running the workflow operationally, the model itself
comes from a broader crop and climate research context. This page gives a short
introduction to that background and points to the main scientific and code
references behind it.[^secsf_family][^secs4m_repo]

## What SECSF is

SECSF stands for **Surrogate Engine for Crop Simulations Framework**. It is an AI-based crop
modelling system designed to estimate how different crops grow and what yield it
produces under different weather conditions.

In practice, it acts as a lightweight approximation of a more complex process
based crop growth model, making it possible to run large-scale experiments much more
efficiently.

There is a broad family of **SECSF** surrogate crop models, where the same general idea
is adapted to different crops or modelling setups[^secsf_family] such as for e.g. maize
(SECS4M).

## How it works

SECSF is a **surrogate model family** of the ECroPS framework, which was developed
for crop-growth simulations in European research settings. Instead of running a
more computationally expensive full process model, SECSF uses a trained neural
network to reproduce similar behaviour much more quickly.

For the workflow used in this plugin, the model is driven by a compact set of
daily weather variables:

- daily minimum temperature
- daily maximum temperature
- precipitation

That relatively small input set makes the model practical for climate-scale
studies, while still keeping the connection to crop-process modelling.

## Why it is useful

SECSF is especially useful when the goal is to explore crop responses across
large regions or many climate scenarios. Typical use cases include:

- climate change impact studies
- agricultural planning exercises
- food security and risk assessments
- large ensemble or long time-period experiments

Compared with traditional crop models, the main advantage is speed, minimal input
streams in comparison to the excessive needs and hard-to-find datasets required for
crop growth models such as ECroPS, and simplicity/ease of adoption. The
surrogate approach makes the workflow much easier to scale while reducing the
amount of detailed input information needed for each run.

## In simple terms

You can think of SECSF as a fast AI shortcut for a more detailed crop
simulation system. It is designed to preserve the useful predictive behaviour
of a complex model while being lightweight enough for broader climate and
agricultural analyses.

The upstream model implementation by Odysseas Vlachopoulos is publicly
available on GitHub, and this FREVA plugin builds on that scientific core by
adding input selection, preprocessing, workflow orchestration, and output
handling for the FREVA environment.[^secs4m_repo]

## References

[^secsf_family]: arXiv preprint on the broader SECSF family:
    <https://arxiv.org/pdf/2602.20928>

[^secs4m_repo]: Upstream SECS4M repository by Odysseas Vlachopoulos:
    <https://github.com/OdysseasGit/SECS4M>
