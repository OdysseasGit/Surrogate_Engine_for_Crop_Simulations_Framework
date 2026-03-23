# SPDX-FileCopyrightText: 2021-2024 Helmholtz-Zentrum hereon GmbH
#
# SPDX-License-Identifier: LGPL-3.0-only

"""Apply REUSE licensing metadata to repository files.

This helper script reads shortcut definitions from ``.reuse/shortcuts.yaml``
and applies them through ``reuse annotate``.

It supports two modes:

- explicit mode:
  apply one of the configured shortcuts to one or more given files
- autofill mode:
  walk through all tracked repository files, classify them according to
  ``.reuse/autofill.yaml``, and apply the matching shortcut automatically

REUSE is responsible for deciding whether a file gets an inline SPDX header
or a ``.license`` sidecar, using ``--fallback-dot-license``.

The script also ensures that the required license texts referenced by the
configured shortcuts exist in ``LICENSES/``.

Usage::

    python .reuse/add_license.py [docs|code|supp] file...
    python .reuse/add_license.py autofill
    python .reuse/add_license.py ... --check
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
SHORTCUTS_FILE = REPO_ROOT / ".reuse" / "shortcuts.yaml"
AUTOFILL_FILE = REPO_ROOT / ".reuse" / "autofill.yaml"
LICENSES_DIR = REPO_ROOT / "LICENSES"


def load_yaml(path: Path) -> dict:
    """Load a YAML file and return its contents.

    Parameters:
        path: Path
            Path to the YAML file.

    Returns:
        dict
            Parsed YAML content. If the file does not exist or is empty,
            an empty dictionary is returned.
    """
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments.

    Returns:
        argparse.Namespace
            Parsed command-line arguments containing the selected mode,
            optional file list, and dry-run flag.
    """
    parser = argparse.ArgumentParser(
        prog=".reuse/generate_license.py",
        usage=(
            "%(prog)s [docs|code|supp] file... | "
            "%(prog)s autofill [--check]"
        ),
        description=(
            "Apply REUSE license metadata using shortcuts defined in "
            ".reuse/shortcuts.yaml."
        ),
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        "mode",
        help=(
            "Operation mode:\n"
            "   - Use one of the configured shortcut names (for example: docs, "
            "code, supp) explicitly.\n"
            "   - Use 'autofill' to apply shortcuts automatically to the whole "
            "repository."
        ),
    )
    parser.add_argument(
        "files",
        nargs="*",
        help=(
            "Files to annotate in explicit mode. "
            "Do not provide files together with 'autofill'."
        ),
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Print the planned actions instead of executing reuse annotate (dry run).",
    )
    return parser.parse_args()


def iter_tracked_files() -> list[Path]:
    """Return tracked repository files.

    Files are obtained from ``git ls-files``. Existing ``.license`` sidecar
    files are skipped because they are metadata outputs rather than input
    files to annotate.

    Returns:
        list[Path]
            Sorted list of tracked file paths relative to the repository root.
    """
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
    )
    files = []
    for item in result.stdout.split(b"\0"):
        if not item:
            continue
        path = Path(item.decode("utf-8"))
        if path.name.endswith(".license"):
            continue
        files.append(path)
    return sorted(files)


def matches_rule(path: str, rule: str) -> bool:
    """Check whether a path matches a rule from the autofill config.

    A rule matches either the exact file path or a directory prefix.

    Parameters:
        path: str
            Repository-relative file path.
        rule: str
            Rule from ``.reuse/autofill.yaml``.

    Returns:
        bool
            True if the path matches the rule, otherwise False.
    """
    rule = rule.rstrip("/")
    return path == rule or path.startswith(rule + "/")


def classify_file(path: Path, config: dict) -> str:
    """Classify a file for autofill mode.

    Files matching a rule in the ``docs`` section are classified as ``docs``.
    Files matching a rule in the ``supp`` section are classified as ``supp``.
    All remaining files default to ``code``.

    Parameters:
        path: Path
            Repository-relative file path.
        config: dict
            Parsed autofill configuration from ``.reuse/autofill.yaml``.

    Returns:
        str
            Shortcut name to use for the file.
    """
    rel = path.as_posix()

    for rule in config.get("docs", []):
        if matches_rule(rel, rule):
            return "docs"

    for rule in config.get("supp", []):
        if matches_rule(rel, rule):
            return "supp"

    return "code"


def build_cmd(shortcut: dict, files: list[Path]) -> list[str]:
    """Build a ``reuse annotate`` command.

    Parameters:
        shortcut: dict
            Shortcut definition loaded from ``.reuse/shortcuts.yaml``.
        files: list[Path]
            Files to annotate.

    Returns:
        cmd: list[str]
            Command argument list suitable for ``subprocess.run``.
    """
    cmd = ["reuse", "annotate", "--fallback-dot-license"]

    if shortcut.get("copyright"):
        cmd += ["--copyright", str(shortcut["copyright"])]
    if shortcut.get("year"):
        cmd += ["--year", str(shortcut["year"])]
    if shortcut.get("license"):
        cmd += ["--license", str(shortcut["license"])]

    cmd += [path.as_posix() for path in files]
    return cmd


def iter_shortcut_licenses(shortcuts: dict) -> set[str]:
    """Collect license identifiers referenced by configured shortcuts.

    Parameters:
        shortcuts: dict
            Shortcut definitions loaded from ``.reuse/shortcuts.yaml``.

    Returns:
        set[str]
            Set of SPDX license identifiers referenced by shortcuts.
    """
    licenses: set[str] = set()
    for shortcut in shortcuts.values():
        license_id = shortcut.get("license")
        if license_id:
            licenses.add(str(license_id))
    return licenses


def ensure_license_texts(shortcuts: dict, check: bool) -> None:
    """Ensure that all required license texts exist in ``LICENSES/``.

    For standard SPDX licenses, missing license texts are downloaded with
    ``reuse download``. For custom ``LicenseRef-*`` licenses, the text file
    must already exist in ``LICENSES/``.

    Parameters:
        shortcuts: dict
            Shortcut definitions loaded from ``.reuse/shortcuts.yaml``.
        check: bool
            If True, print planned actions instead of writing files.

    Returns:
        None
    """
    license_ids = sorted(iter_shortcut_licenses(shortcuts))
    if not license_ids:
        return

    actions: list[str] = []

    if not LICENSES_DIR.exists():
        actions.append(
            f"mkdir -p {LICENSES_DIR.relative_to(REPO_ROOT).as_posix()}"
        )
        if not check:
            LICENSES_DIR.mkdir(exist_ok=True)

    for license_id in license_ids:
        license_file = LICENSES_DIR / f"{license_id}.txt"
        rel_license_file = license_file.relative_to(REPO_ROOT).as_posix()

        if license_file.exists():
            continue

        if license_id.startswith("LicenseRef-"):
            raise SystemExit(
                f"Missing custom license text: {rel_license_file}. "
                f"Please create this file manually for {license_id}."
            )

        actions.append(f"reuse download {license_id}")
        if not check:
            try:
                subprocess.run(
                    ["reuse", "download", license_id],
                    cwd=REPO_ROOT,
                    check=True,
                )
            except FileNotFoundError as exc:
                raise SystemExit("Error: `reuse` not found in PATH.") from exc
            except subprocess.CalledProcessError as exc:
                raise SystemExit(
                    f"Could not download license text for {license_id}. "
                    f"Please add {rel_license_file} manually."
                ) from exc

    if check:
        for action in actions:
            print(action)


def run_reuse(shortcut: dict, files: list[Path], check: bool) -> None:
    """Run ``reuse annotate`` or print the planned action.

    Parameters:
        shortcut: dict
            Shortcut definition containing copyright, year, and license.
        files: list[Path]
            Files to annotate.
        check: bool
            If True, print the planned file-to-license mapping instead of
            executing the command.

    Returns:
        None
    """
    if not files:
        return

    cmd = build_cmd(shortcut, files)

    if check:
        license_name = shortcut.get("license", "<no license>")
        for f in files:
            print(f"{license_name} -> {f}")
        return

    try:
        subprocess.run(cmd, cwd=REPO_ROOT, check=True)
    except FileNotFoundError as exc:
        raise SystemExit("Error: `reuse` not found in PATH.") from exc


def apply_explicit(
    mode: str, files: list[str], shortcuts: dict, check: bool
) -> None:
    """Apply one explicit shortcut to the given files.

    Parameters:
        mode: str
            Shortcut name selected on the command line.
        files: list[str]
            Files to annotate.
        shortcuts: dict
            Shortcut definitions loaded from ``.reuse/shortcuts.yaml``.
        check: bool
            If True, perform a dry run.

    Returns:
        None
    """
    if mode not in shortcuts:
        raise SystemExit(f"Unknown mode: {mode}")
    if not files:
        raise SystemExit(f"{mode} mode requires at least one file")

    run_reuse(shortcuts[mode], [Path(file) for file in files], check)


def apply_autofill(shortcuts: dict, config: dict, check: bool) -> None:
    """Apply shortcuts automatically to tracked repository files.

    The autofill configuration may define:

    - ``exclude``: files or directories to skip
    - ``docs``: files or directories classified as documentation
    - ``supp``: files or directories classified as supplementary material

    Files that match neither ``docs`` nor ``supp`` are classified as ``code``.

    Parameters:
        shortcuts: dict
            Shortcut definitions loaded from ``.reuse/shortcuts.yaml``.
        config: dict
            Autofill configuration loaded from ``.reuse/autofill.yaml``.
        check: bool
            If True, perform a dry run.

    Returns:
        None
    """
    excluded = config.get("exclude", [])
    buckets: dict[str, list[Path]] = {name: [] for name in shortcuts}

    for path in iter_tracked_files():
        rel = path.as_posix()

        if any(matches_rule(rel, rule) for rule in excluded):
            continue

        kind = classify_file(path, config)
        if kind not in shortcuts:
            kind = "code"

        buckets.setdefault(kind, []).append(path)

    for kind, files in buckets.items():
        run_reuse(shortcuts[kind], files, check)


def main() -> int:
    """Run the command-line interface.

    Returns:
        int
            Process exit code. Returns 0 on success.
    """
    args = parse_args()
    shortcuts = load_yaml(SHORTCUTS_FILE)
    ensure_license_texts(shortcuts, args.check)

    if args.mode == "autofill":
        if args.files:
            raise SystemExit("autofill does not accept file arguments")
        config = load_yaml(AUTOFILL_FILE)
        apply_autofill(shortcuts, config, args.check)
        return 0

    apply_explicit(args.mode, args.files, shortcuts, args.check)
    return 0


if __name__ == "__main__":
    sys.exit(main())
