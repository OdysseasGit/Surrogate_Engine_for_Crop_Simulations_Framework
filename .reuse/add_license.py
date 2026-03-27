# SPDX-FileCopyrightText: 2021-2024 Helmholtz-Zentrum hereon GmbH
#
# SPDX-License-Identifier: LGPL-3.0-only

"""Apply REUSE licensing metadata to repository files.

This helper script reads shortcut definitions from ``.reuse/shortcuts.yaml``
and applies them through ``reuse annotate``.

It does not rely on directly importing internals from REUSE anymore, but instead on
the ``reuse`` command line tool, as the add_argument is not available anymore for
newer reuse versions (e.g. >v5.0.0).

It supports two modes:

- explicit mode:
  apply one of the configured shortcuts to one or more given files while
  forwarding additional ``reuse annotate`` arguments unchanged
- autofill mode:
  walk through all tracked repository files, classify them according to
  ``.reuse/autofill.yaml``, and apply the matching shortcut automatically

REUSE is responsible for deciding whether a file gets an inline SPDX header
or a ``.license`` sidecar, using ``--fallback-dot-license``.

The script also ensures that the required license texts referenced by the
configured shortcuts exist in ``LICENSES/``.

Usage::

    python .reuse/add_license.py [docs|code|supp] file... [reuse-annotate-options...]
    python .reuse/add_license.py autofill [--check]
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
SHORTCUTS_FILE = REPO_ROOT / ".reuse" / "shortcuts.yaml"
AUTOFILL_FILE = REPO_ROOT / ".reuse" / "autofill.yaml"
LICENSES_DIR = REPO_ROOT / "LICENSES"


_LICENSE_LINE_RE = re.compile(
    r"^.*SPDX-License-Identifier:\s*.+(?:\n|$)", re.MULTILINE
)


def strip_license_identifiers(path: Path) -> None:
    """Remove existing SPDX license identifier lines from a file and sidecar.

    This keeps ``reuse annotate`` idempotent when rerun on files that already
    contain inline SPDX headers or ``.license`` sidecars with outdated or
    duplicate license lines. Binary files or files that cannot be decoded as
    UTF-8 are left untouched.
    """
    candidates = [REPO_ROOT / path, REPO_ROOT / f"{path.as_posix()}.license"]

    for candidate in candidates:
        if not candidate.is_file():
            continue

        try:
            content = candidate.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue

        updated = _LICENSE_LINE_RE.sub("", content)
        if updated != content:
            candidate.write_text(updated, encoding="utf-8")


def load_yaml(path: Path) -> dict:
    """Load a YAML file and return its contents."""
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments.

    Returns:
        argparse.Namespace
            Parsed command-line arguments containing the selected mode,
            optional file list, and dry-run flag.
    """
    parser = argparse.ArgumentParser(
        prog=".reuse/add_license.py",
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
        "rest",
        nargs=argparse.REMAINDER,
        help=(
            "Additional arguments. In explicit mode these are forwarded to "
            "'reuse annotate'. In autofill mode only '--check' is accepted."
        ),
    )
    return parser.parse_args(argv)


def parse_autofill_check(rest: list[str]) -> bool:
    """Validate autofill arguments and return dry-run mode."""
    if not rest:
        return False
    if rest == ["--check"]:
        return True
    raise SystemExit("autofill only accepts the '--check' option")


def split_explicit_args(rest: list[str]) -> tuple[list[Path], list[str]]:
    """Split explicit-mode arguments into file paths and annotate options.

    Explicit mode expects file paths first, followed by optional
    ``reuse annotate`` flags that should be forwarded unchanged.
    """
    files: list[Path] = []
    option_start = len(rest)

    for idx, arg in enumerate(rest):
        if arg.startswith("-"):
            option_start = idx
            break
        files.append(Path(arg))

    return files, rest[option_start:]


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


def has_option(args: list[str], option: str) -> bool:
    """Check whether an option appears in a forwarded argument list."""
    return any(arg == option or arg.startswith(option + "=") for arg in args)


def build_cmd(
    shortcut: dict,
    files: list[Path],
    extra_args: list[str] | None = None,
) -> list[str]:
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
    extra_args = extra_args or []
    cmd = ["reuse", "annotate"]

    if not has_option(extra_args, "--copyright") and shortcut.get("copyright"):
        cmd += ["--copyright", str(shortcut["copyright"])]
    if not has_option(extra_args, "--year") and shortcut.get("year"):
        cmd += ["--year", str(shortcut["year"])]
    if not has_option(extra_args, "--license") and shortcut.get("license"):
        cmd += ["--license", str(shortcut["license"])]

    dot_license_flags = {
        "--fallback-dot-license",
        "--force-dot-license",
        "--skip-unrecognised",
    }
    if not any(has_option(extra_args, flag) for flag in dot_license_flags):
        cmd.append("--fallback-dot-license")

    cmd += extra_args
    if files:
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
    must already exist in ``LICENSES/``. License text files in ``LICENSES/``
    that are no longer referenced by any configured shortcut are removed.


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
    else:
        expected_files = {f"{license_id}.txt" for license_id in license_ids}
        for license_file in sorted(LICENSES_DIR.glob("*.txt")):
            if license_file.name in expected_files:
                continue
            rel_license_file = license_file.relative_to(REPO_ROOT).as_posix()
            actions.append(f"rm {rel_license_file}")
            if not check:
                license_file.unlink()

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


def run_reuse(
    shortcut: dict,
    files: list[Path],
    check: bool,
    extra_args: list[str] | None = None,
) -> None:
    """Run ``reuse annotate`` or print the planned action.

    Parameters:
        shortcut: dict
            Shortcut definition containing copyright, year, and license.
        files: list[Path]
            Files to annotate.
        check: bool
            If True, print the planned file-to-license mapping instead of
            executing the command.
        extra_args: list[str]
            Additional arguments to pass to ``reuse annotate``.

    Returns:
        None
    """
    if not files and not extra_args:
        return

    cmd = build_cmd(shortcut, files, extra_args=extra_args)

    if check:
        print(" ".join(cmd))
        return

    try:
        subprocess.run(cmd, cwd=REPO_ROOT, check=True)
    except FileNotFoundError as exc:
        raise SystemExit("Error: `reuse` not found in PATH.") from exc


def apply_explicit(
    mode: str,
    files: list[Path],
    annotate_args: list[str],
    shortcuts: dict,
    check: bool,
) -> None:
    """Apply one explicit shortcut to the given files.

    Parameters:
        mode: str
            Shortcut name selected on the command line.
        files: list[Path]
            Files to annotate.
        annotate_args: list[str]
            Additional ``reuse annotate`` arguments to forward.
        shortcuts: dict
            Shortcut definitions loaded from ``.reuse/shortcuts.yaml``.
        check: bool
            If True, perform a dry run.

    Returns:
        None
    """
    if mode not in shortcuts:
        raise SystemExit(f"Unknown mode: {mode}")

    if not check:
        for path in files:
            strip_license_identifiers(path)

    run_reuse(shortcuts[mode], files, check, extra_args=annotate_args)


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
        if not check:
            for path in files:
                strip_license_identifiers(path)
        run_reuse(shortcuts[kind], files, check)


def main(argv: list[str] | None = None) -> int:
    """Run the command-line interface."""
    args = parse_args(argv)
    shortcuts = load_yaml(SHORTCUTS_FILE)

    if args.mode == "autofill":
        check = parse_autofill_check(args.rest)
        ensure_license_texts(shortcuts, check)
        config = load_yaml(AUTOFILL_FILE)
        apply_autofill(shortcuts, config, check)
        return 0

    files, annotate_args = split_explicit_args(args.rest)
    check = has_option(annotate_args, "--check")
    ensure_license_texts(shortcuts, check)
    apply_explicit(args.mode, files, annotate_args, shortcuts, check)
    return 0


if __name__ == "__main__":
    sys.exit(main())
