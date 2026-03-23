<!--
SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos

SPDX-License-Identifier: CC-BY-4.0
-->

# Background on SECS4M

SECS4M is the scientific model behind this plugin. While the FREVA wrapper in
this repository focuses on running the workflow operationally, the model itself
comes from a broader crop and climate research context. This page gives a short
introduction to that background and points to the main scientific and code
references behind it.[^secs_family][^secs4m_repo]

## What SECS4M is

SECS4M stands for **Surrogate ECroPS for Maize**. It is an AI-based crop
modelling system designed to estimate how maize grows and what yield it
produces under different weather conditions.

In practice, it acts as a lightweight approximation of a more complex process
based crop model, making it possible to run large-scale experiments much more
efficiently.

SECS4M also appears to sit within a broader family of **SECS** surrogate crop
models, where the same general idea is adapted to different crops or modelling
setups.[^secs_family]

## How it works

SECS4M is a **surrogate model** of the ECroPS framework, which was developed
for crop-growth simulations in European research settings. Instead of running a
more computationally expensive full process model, SECS4M uses a trained neural
network to reproduce similar behaviour much more quickly.

For the workflow used in this plugin, the model is driven by a compact set of
daily weather variables:

- daily minimum temperature
- daily maximum temperature
- precipitation

That relatively small input set makes the model practical for climate-scale
studies, while still keeping the connection to crop-process modelling.

## Why it is useful

SECS4M is especially useful when the goal is to explore crop responses across
large regions or many climate scenarios. Typical use cases include:

- climate change impact studies
- agricultural planning exercises
- food security and risk assessments
- large ensemble or long time-period experiments

Compared with traditional crop models, the main advantage is speed. The
surrogate approach makes the workflow much easier to scale while reducing the
amount of detailed input information needed for each run.

## In simple terms

You can think of SECS4M as a fast AI shortcut for a more detailed crop
simulation system. It is designed to preserve the useful predictive behaviour
of a complex model while being lightweight enough for broader climate and
agricultural analyses.

The upstream model implementation by Odysseas Vlachopoulos is publicly
available on GitHub, and this FREVA plugin builds on that scientific core by
adding input selection, preprocessing, workflow orchestration, and output
handling for the FREVA environment.[^secs4m_repo]

## References

[^secs_family]: arXiv preprint on the broader SECS family:
    <https://arxiv.org/pdf/2602.20928>

[^secs4m_repo]: Upstream SECS4M repository by Odysseas Vlachopoulos:
    <https://github.com/OdysseasGit/SECS4M>
