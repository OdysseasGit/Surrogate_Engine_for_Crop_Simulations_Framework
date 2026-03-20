#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Deutsches Klimarechenzentrum GmbH
#
# SPDX-License-Identifier: LicenseRef-Proprietary

"""Generate REUSE metadata from CITATION.cff.

This script updates SPDX headers in text files and uses ``.license`` sidecars
only for files that cannot reasonably carry inline comments.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CITATION_FILE = REPO_ROOT / "CITATION.cff"
LICENSES_DIR = REPO_ROOT / "LICENSES"
DEFAULT_DOCS_LICENSE = "CC-BY-4.0"
DEFAULT_CODE_LICENSE = "LicenseRef-Proprietary"
PROPRIETARY_LICENSE_TEXT = """Proprietary

Copyright (c) {year} {holder}

All rights reserved.

No permission is granted to use, copy, modify, distribute, sublicense, or make
this material available to third parties except with the prior written consent
of the copyright holder.
"""

DOCS_PATH_PREFIXES = (
    ".gitlab/issue_templates/",
    "docs/",
)
DOCS_FILES = {
    "README.md",
    "CHANGELOG.md",
    "CITATION.cff",
}
REUSE_EXCLUDED_FILES = {
    ".reuse/add_license.py",
    ".reuse/generate_license_metadata.py",
    ".reuse/shortcuts.yaml",
}
SIDE_CAR_ONLY_SUFFIXES = {
    ".nc",
    ".nc4",
    ".cdf",
    ".ncml",
    ".grb",
    ".grib",
    ".grib2",
    ".hdf",
    ".h5",
    ".he5",
    ".zarr",
    ".parquet",
    ".feather",
    ".jp2",
    ".bil",
    ".bip",
    ".bsq",
    ".tif",
    ".tiff",
    ".zip",
    ".gz",
    ".bz2",
    ".xz",
    ".tar",
    ".dbf",
    ".shp",
    ".shx",
    ".prj",
    ".cpg",
    ".gpkg",
    ".sqlite",
    ".png",
    ".svg",
}
TEXT_HEADER_RULES = [
    (".py", "#"),
    (".sh", "#"),
    (".yml", "#"),
    (".yaml", "#"),
    (".cff", "#"),
    (".toml", "#"),
    (".ini", "#"),
    (".cfg", "#"),
    (".md", "<!--"),
    (".rst", ".."),
    (".html", "<!--"),
    (".json", None),
    (".gitignore", "#"),
    (".gitattributes", "#"),
    (".flake8", "#"),
    (".gitkeep", "#"),
    ("MANIFEST.in", "#"),
    ("Makefile", "#"),
    ("make.bat", "REM"),
    (".txt", "#"),
]


@dataclass
class CitationMetadata:
    """
    Container for the licensing metadata derived from CITATION.cff.

    Parameters:
        holder: str
            The copyright holder name.
        year: str
            The copyright year.
        project_license: str
            The SPDX license identifier used for project code.

    Returns:
        None
    """

    holder: str
    year: str
    project_license: str


def parse_args() -> argparse.Namespace:
    """
    Parse the command-line arguments for the license generator.

    Parameters:
        None

    Returns:
        args: argparse.Namespace
            The parsed command-line arguments.
    """
    parser = argparse.ArgumentParser(
        description="Generate REUSE metadata from CITATION.cff."
    )
    parser.add_argument(
        "--year",
        help="Override the copyright year. Defaults to the current UTC year.",
    )
    parser.add_argument(
        "--holder",
        help="Override the copyright holder from CITATION.cff.",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Print planned actions without writing files.",
    )
    return parser.parse_args()


def read_citation_metadata(
    year_override: str | None, holder_override: str | None
) -> CitationMetadata:
    """
    Read licensing metadata from the CITATION file.

    Parameters:
        year_override: str | None
            An optional year that overrides the CITATION-derived year.
        holder_override: str | None
            An optional copyright holder that overrides the CITATION file.

    Returns:
        metadata: CitationMetadata
            The parsed licensing metadata.
    """
    given = None
    family = None
    project_license = None
    in_authors = False

    for raw_line in CITATION_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if not raw_line.startswith(" ") and line.startswith("authors:"):
            in_authors = True
            continue
        if not raw_line.startswith(" ") and in_authors:
            in_authors = False
        normalized = line.removeprefix("-").strip()
        if (
            in_authors
            and normalized.startswith("given-names:")
            and given is None
        ):
            given = normalized.split(":", 1)[1].strip().strip("\"'")
            continue
        if (
            in_authors
            and normalized.startswith("family-names:")
            and family is None
        ):
            family = normalized.split(":", 1)[1].strip().strip("\"'")
            continue
        if line.startswith("license:") and project_license is None:
            project_license = line.split(":", 1)[1].strip().strip("\"'")

    if holder_override:
        holder = holder_override
    elif given and family:
        holder = f"{given} {family}"
    elif family:
        holder = family
    else:
        raise SystemExit(
            "Could not determine copyright holder from CITATION.cff"
        )

    year = year_override or str(datetime.now(timezone.utc).year)
    citation_license = project_license or DEFAULT_CODE_LICENSE
    if citation_license.lower() == "proprietary":
        citation_license = DEFAULT_CODE_LICENSE

    return CitationMetadata(
        holder=holder, year=year, project_license=citation_license
    )


def iter_tracked_files() -> list[Path]:
    """
    Collect the tracked files that should receive REUSE metadata.

    Parameters:
        None

    Returns:
        tracked_files: list[Path]
            The tracked repository files that should be processed.
    """
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
    )
    paths = []
    for item in result.stdout.split(b"\0"):
        if not item:
            continue
        path = Path(item.decode("utf-8"))
        if path.name.endswith(".license"):
            continue
        if path.as_posix() in REUSE_EXCLUDED_FILES:
            continue
        if path.parts and path.parts[0] == "LICENSES":
            continue
        paths.append(REPO_ROOT / path)
    return sorted(paths)


def classify_license(path: Path, metadata: CitationMetadata) -> str:
    """
    Determine the license identifier for a repository file.

    Parameters:
        path: Path
            The repository file to classify.
        metadata: CitationMetadata
            The project-wide licensing metadata.

    Returns:
        license_id: str
            The SPDX license identifier for the file.
    """
    rel = path.relative_to(REPO_ROOT).as_posix()
    if rel in DOCS_FILES or rel.startswith(DOCS_PATH_PREFIXES):
        return DEFAULT_DOCS_LICENSE
    return metadata.project_license


def ensure_license_texts(metadata: CitationMetadata, check: bool) -> None:
    """
    Ensure that the referenced license text files exist.

    Parameters:
        metadata: CitationMetadata
            The project-wide licensing metadata.
        check: bool
            Whether to print planned actions instead of writing files.

    Returns:
        None
    """
    actions: list[str] = [
        f"mkdir -p {LICENSES_DIR.relative_to(REPO_ROOT).as_posix()}"
    ]
    cc_by = LICENSES_DIR / f"{DEFAULT_DOCS_LICENSE}.txt"
    proprietary = LICENSES_DIR / f"{DEFAULT_CODE_LICENSE}.txt"

    if not cc_by.exists():
        actions.append(f"reuse download {DEFAULT_DOCS_LICENSE}")
        if not check:
            LICENSES_DIR.mkdir(exist_ok=True)
            try:
                subprocess.run(
                    ["reuse", "download", DEFAULT_DOCS_LICENSE],
                    cwd=REPO_ROOT,
                    check=True,
                )
            except (FileNotFoundError, subprocess.CalledProcessError) as exc:
                raise SystemExit(
                    "Could not download CC-BY-4.0 via `reuse download CC-BY-4.0`. "
                    "Install the `reuse` CLI or add LICENSES/CC-BY-4.0.txt manually."
                ) from exc

    if not proprietary.exists():
        actions.append(
            f"write {proprietary.relative_to(REPO_ROOT).as_posix()}"
        )
        if not check:
            LICENSES_DIR.mkdir(exist_ok=True)
            proprietary.write_text(
                PROPRIETARY_LICENSE_TEXT.format(
                    year=metadata.year,
                    holder=metadata.holder,
                ),
                encoding="utf-8",
            )

    if check:
        for action in actions:
            print(action)


def match_comment_style(path: Path) -> str | None:
    """
    Determine the inline comment style for a file path.

    Parameters:
        path: Path
            The file whose comment syntax should be detected.

    Returns:
        comment_style: str | None
            The comment style marker, or `None` if sidecars should be used.
    """
    name = path.name
    suffix = path.suffix.lower()
    for pattern, marker in TEXT_HEADER_RULES:
        if pattern.startswith(".") and suffix == pattern:
            return marker
        if name == pattern:
            return marker
    return None


def make_header(
    comment_style: str, metadata: CitationMetadata, license_id: str
) -> str:
    """
    Build the SPDX header for a file.

    Parameters:
        comment_style: str
            The comment style marker used by the file.
        metadata: CitationMetadata
            The project-wide licensing metadata.
        license_id: str
            The SPDX license identifier to write.

    Returns:
        header: str
            The rendered SPDX header text.
    """
    if comment_style == "#":
        return (
            f"# SPDX-FileCopyrightText: {metadata.year} {metadata.holder}\n"
            "#\n"
            f"# SPDX-License-Identifier: {license_id}\n\n"
        )
    if comment_style == "REM":
        return (
            f"REM SPDX-FileCopyrightText: {metadata.year} {metadata.holder}\n"
            f"REM SPDX-License-Identifier: {license_id}\n\n"
        )
    if comment_style == "..":
        return (
            f".. SPDX-FileCopyrightText: {metadata.year} {metadata.holder}\n"
            f".. SPDX-License-Identifier: {license_id}\n\n"
        )
    if comment_style == "<!--":
        return (
            "<!--\n"
            f"SPDX-FileCopyrightText: {metadata.year} {metadata.holder}\n"
            f"SPDX-License-Identifier: {license_id}\n"
            "-->\n\n"
        )
    raise ValueError(f"Unsupported comment style: {comment_style}")


def strip_existing_spdx(text: str) -> str:
    """
    Remove an existing SPDX header from a text blob.

    Parameters:
        text: str
            The text content that may already contain SPDX metadata.

    Returns:
        stripped_text: str
            The text content without the leading SPDX header block.
    """
    lines = text.splitlines(keepends=True)
    idx = 0

    def is_spdx_line(line: str) -> bool:
        """
        Check whether a line contains SPDX metadata.

        Parameters:
            line: str
                The line to inspect.

        Returns:
            has_spdx: bool
                True if the line contains SPDX metadata.
        """
        return (
            "SPDX-FileCopyrightText:" in line
            or "SPDX-License-Identifier:" in line
        )

    while idx < len(lines):
        stripped = lines[idx].strip()
        if not stripped:
            idx += 1
            continue
        if stripped in {"#", "<!--", "-->"}:
            idx += 1
            continue
        if stripped.startswith("REM ") or stripped.startswith(".. "):
            if is_spdx_line(stripped):
                idx += 1
                continue
        if stripped.startswith("#") and is_spdx_line(stripped):
            idx += 1
            continue
        if is_spdx_line(stripped):
            idx += 1
            continue
        break
    return "".join(lines[idx:]).lstrip("\n")


def update_text_file(
    path: Path, metadata: CitationMetadata, license_id: str, check: bool
) -> None:
    """
    Update SPDX metadata directly inside a text file.

    Parameters:
        path: Path
            The file to update.
        metadata: CitationMetadata
            The project-wide licensing metadata.
        license_id: str
            The SPDX license identifier to apply.
        check: bool
            Whether to print planned actions instead of writing files.

    Returns:
        None
    """
    comment_style = match_comment_style(path)
    if comment_style is None:
        update_sidecar(path, metadata, license_id, check)
        return

    text = path.read_text(encoding="utf-8")
    body = text
    prefix = ""

    if text.startswith("#!"):
        newline = text.find("\n")
        if newline != -1:
            prefix = text[: newline + 1]
            body = text[newline + 1 :]
    elif path.name == "Makefile" and text.startswith(".POSIX:\n"):
        prefix = ".POSIX:\n"
        body = text[len(prefix) :]

    body = strip_existing_spdx(body)
    header = make_header(comment_style, metadata, license_id)
    new_text = prefix + header + body

    if check:
        print(
            f"update header {path.relative_to(REPO_ROOT).as_posix()}: {license_id}"
        )
        return

    path.write_text(new_text, encoding="utf-8")
    sidecar = path.with_name(path.name + ".license")
    if sidecar.exists():
        sidecar.unlink()


def update_sidecar(
    path: Path, metadata: CitationMetadata, license_id: str, check: bool
) -> None:
    """
    Update the `.license` sidecar for a file.

    Parameters:
        path: Path
            The file whose sidecar should be updated.
        metadata: CitationMetadata
            The project-wide licensing metadata.
        license_id: str
            The SPDX license identifier to apply.
        check: bool
            Whether to print planned actions instead of writing files.

    Returns:
        None
    """
    sidecar = path.with_name(path.name + ".license")
    content = (
        f"SPDX-FileCopyrightText: {metadata.year} {metadata.holder}\n"
        f"SPDX-License-Identifier: {license_id}\n"
    )
    if check:
        print(
            f"write sidecar {sidecar.relative_to(REPO_ROOT).as_posix()}: {license_id}"
        )
        return
    sidecar.write_text(content, encoding="utf-8")


def apply_metadata(metadata: CitationMetadata, check: bool) -> None:
    """
    Apply REUSE metadata across the tracked repository files.

    Parameters:
        metadata: CitationMetadata
            The project-wide licensing metadata.
        check: bool
            Whether to print planned actions instead of writing files.

    Returns:
        None
    """
    for path in iter_tracked_files():
        license_id = classify_license(path, metadata)
        if path.suffix.lower() in SIDE_CAR_ONLY_SUFFIXES:
            update_sidecar(path, metadata, license_id, check)
            continue
        update_text_file(path, metadata, license_id, check)


def main() -> int:
    """
    Run the REUSE metadata generation command-line workflow.

    Parameters:
        None

    Returns:
        exit_code: int
            The process exit code.
    """
    args = parse_args()
    metadata = read_citation_metadata(args.year, args.holder)
    ensure_license_texts(metadata, args.check)
    apply_metadata(metadata, args.check)
    return 0


if __name__ == "__main__":
    sys.exit(main())
