# SPDX-FileCopyrightText: 2026 Odysseas Vlachopoulos
#
# SPDX-License-Identifier: CC-BY-4.0

# Configuration file for the Sphinx documentation builder.
#
# This file only contains a selection of the most common options. For a full
# list see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Path setup --------------------------------------------------------------

# If extensions (or modules to document with autodoc) are in another directory,
# add these directories to sys.path here. If the directory is relative to the
# documentation root, use os.path.abspath to make it absolute, like shown here.
#
import sys
from pathlib import Path

from sphinx.application import Sphinx
from sphinx.ext import apidoc

DOCS_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = DOCS_DIR.parent
SRC_DIR = PROJECT_ROOT / "src"
PACKAGE_DIR = SRC_DIR / "secs4m"
API_DIR = DOCS_DIR / "api"

sys.path.insert(0, str(PROJECT_ROOT))

if not (DOCS_DIR / "_static").exists():
    (DOCS_DIR / "_static").mkdir()

sys.path.insert(0, str(SRC_DIR))


def generate_apidoc(_: object) -> None:
    """Generate the API reference stubs for the secs4m package."""
    apidoc.main(
        [
            "-f",
            "-M",
            "-e",
            "-T",
            "-o",
            str(API_DIR),
            str(PACKAGE_DIR),
        ]
    )


def setup(app: Sphinx) -> None:
    """Register documentation build hooks."""
    app.connect("builder-inited", generate_apidoc)


# -- Plugin information -----------------------------------------------------

project = "secs4m"

author = "Odysseas Vlachopoulos"


linkcheck_ignore = [
    # we do not check link of the secs4m as the
    # badges might not yet work everywhere. Once secs4m
    # is settled, the following link should be removed
    r"https://.*secs4m"
]


# -- General configuration ---------------------------------------------------

# Add any Sphinx extension module names here, as strings. They can be
# extensions coming with Sphinx (named 'sphinx.ext.*') or your custom
# ones.
extensions = [
    "hereon_nc_sphinxext",
    "sphinx.ext.intersphinx",
    "sphinx_design",
    "sphinx.ext.napoleon",
    "sphinx.ext.todo",
    "autodocsumm",
    "sphinx.ext.autodoc",
    "sphinx.ext.autosummary",
    "myst_parser",
]


myst_enable_extensions = ["fieldlist"]

source_suffix = {
    ".rst": "restructuredtext",
    ".md": "markdown",
}


# Add any paths that contain templates here, relative to this directory.
templates_path = ["_templates"]

# List of patterns, relative to source directory, that match files and
# directories to ignore when looking for source files.
# This pattern also affects html_static_path and html_extra_path.
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]


autodoc_default_options = {
    "show_inheritance": True,
    "members": True,
    "autosummary": True,
}

autodoc_mock_imports = [
    "cdo",
    "netCDF4",
    "numpy",
    "pandas",
    "tensorflow",
    "tensorflow.keras",
    "tensorflow.keras.backend",
    "xarray",
    "yaml",
]


# -- Options for HTML output -------------------------------------------------

# The theme to use for HTML and HTML Help pages.  See the documentation for
# a list of builtin themes.
html_theme = "sphinx_book_theme"  # default: "sphinx_rtd_theme"

html_theme_options = {
    "collapse_navigation": False,
    # "includehidden": False,
}

# Add any paths that contain custom static files (such as style sheets) here,
# relative to this directory. They are copied after the builtin static files,
# so a file named "default.css" will overwrite the builtin "default.css".
html_static_path = ["_static"]


intersphinx_mapping = {
    "python": ("https://docs.python.org/3/", None),
    "django": ("https://django.readthedocs.io/en/stable/", None),
}
