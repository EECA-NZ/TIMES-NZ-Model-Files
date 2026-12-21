"""Declarative case resolution and DD export."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tomllib
import warnings
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
ROOT_PYPROJECT = REPOSITORY_ROOT / "pyproject.toml"
DEFAULT_INPUT_ROOT = REPOSITORY_ROOT / "PREPARE-TIMES-NZ" / "output"
DEFAULT_CASES_DIR = REPOSITORY_ROOT / "SOLVE-TIMES-NZ" / "config" / "cases"
REQUIRED_DD_FILES = ("ts.dd", "milestonyr.dd", "output.dd")
RUN_TEMPLATE = REPOSITORY_ROOT / "SOLVE-TIMES-NZ" / "templates" / "times.run.template"
CPLEX_OPTIONS_TEMPLATE = REPOSITORY_ROOT / "SOLVE-TIMES-NZ" / "templates" / "cplex.opt"


class CaseConfigurationError(ValueError):
    """A case manifest or workbook-group definition is invalid."""


@dataclass(frozen=True)
class ResolvedCase:
    """A case with workbook paths fully resolved."""

    manifest_path: Path
    name: str
    input_root: Path
    groups: tuple[str, ...]
    files: tuple[Path, ...]
    manifest: dict[str, Any]


def read_toml(path: Path) -> dict[str, Any]:
    """Read a TOML file with consistent configuration errors."""
    try:
        with path.open("rb") as handle:
            return tomllib.load(handle)
    except FileNotFoundError as error:
        raise CaseConfigurationError(
            f"Configuration file does not exist: {path}"
        ) from error
    except tomllib.TOMLDecodeError as error:
        raise CaseConfigurationError(f"Invalid TOML in {path}: {error}") from error


def model_version() -> str:
    """Return the workspace version used to identify generated model artifacts."""
    project = read_toml(ROOT_PYPROJECT).get("project")
    if not isinstance(project, dict):
        raise CaseConfigurationError(f"{ROOT_PYPROJECT}: [project] table is required")
    version = project.get("version")
    if not isinstance(version, str) or not version:
        raise CaseConfigurationError(f"{ROOT_PYPROJECT}: project.version is required")
    return version


def versioned_case_name(case_name: str) -> str:
    """Return the version-stamped name used for generated case artifacts."""
    return f"{case_name}-v{model_version()}"


def _string_list(value: Any, field: str, source: Path) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise CaseConfigurationError(f"{source}: {field} must be a list of strings")
    return value


def _load_cases(cases_dir: Path) -> dict[str, tuple[Path, dict[str, Any]]]:
    cases = {}
    for path in sorted(cases_dir.glob("*.toml")):
        definitions = read_toml(path).get("cases")
        if not isinstance(definitions, dict):
            raise CaseConfigurationError(f"{path}: expected a [cases] table")
        for name, manifest in definitions.items():
            if not name or not isinstance(manifest, dict):
                raise CaseConfigurationError(
                    f"{path}: invalid case definition {name!r}"
                )
            if name in cases:
                raise CaseConfigurationError(
                    f"Duplicate case {name!r} in {cases[name][0]} and {path}"
                )
            cases[name] = (path, manifest)
    if not cases:
        raise CaseConfigurationError(f"No cases defined in {cases_dir}")
    return cases


def _resolve_manifest(
    cases: dict[str, tuple[Path, dict[str, Any]]],
    name: str,
    ancestry: tuple[str, ...] = (),
) -> dict[str, Any]:
    if name in ancestry:
        chain = " -> ".join((*ancestry, name))
        raise CaseConfigurationError(f"Case inheritance cycle: {chain}")
    path, manifest = cases[name]
    parent = manifest.get("extends")
    if parent is None:
        return manifest
    if not isinstance(parent, str):
        raise CaseConfigurationError(f"{path}: {name!r} extends must be a case name")
    if parent not in cases:
        raise CaseConfigurationError(
            f"{path}: case {name!r} extends unknown case {parent!r}"
        )
    base = _resolve_manifest(cases, parent, (*ancestry, name))
    merged = dict(base)
    for key, value in manifest.items():
        if key not in {
            "add_groups",
            "remove_groups",
            "add_files",
            "remove_files",
            "extends",
        }:
            merged[key] = value
    groups = _string_list(base.get("groups", []), "groups", cases[parent][0])
    removed = set(
        _string_list(manifest.get("remove_groups", []), "remove_groups", path)
    )
    groups = [group for group in groups if group not in removed]
    groups.extend(_string_list(manifest.get("add_groups", []), "add_groups", path))
    if "groups" in manifest:
        groups = _string_list(manifest["groups"], "groups", path)
    merged["groups"] = groups
    for field in ("add_files", "remove_files"):
        merged[field] = _string_list(
            base.get(field, []), field, cases[parent][0]
        ) + _string_list(manifest.get(field, []), field, path)
    return merged


def _group_patterns(
    groups: dict[str, Any], name: str, ancestry: tuple[str, ...] = ()
) -> list[str]:
    if name in ancestry:
        chain = " -> ".join((*ancestry, name))
        raise CaseConfigurationError(f"Input-group inclusion cycle: {chain}")
    definition = groups.get(name)
    if not isinstance(definition, dict):
        raise CaseConfigurationError(f"Unknown input group: {name}")
    patterns: list[str] = []
    for included in _string_list(
        definition.get("includes", []), "includes", Path(name)
    ):
        patterns.extend(_group_patterns(groups, included, (*ancestry, name)))
    patterns.extend(_string_list(definition.get("files", []), "files", Path(name)))
    return patterns


def _expand_patterns(input_root: Path, patterns: list[str]) -> list[Path]:
    files: list[Path] = []
    for pattern in patterns:
        matches = sorted(
            path.resolve() for path in input_root.glob(pattern) if path.is_file()
        )
        if not matches:
            raise CaseConfigurationError(
                f"Input pattern {pattern!r} matched no files below {input_root}"
            )
        files.extend(matches)
    return files


def _workbook_sort_key(path: Path) -> tuple[int, str, str]:
    """Order workbook types first, then filenames regardless of case."""
    name = path.name.casefold()

    # references below are in the cases we expect from the main files
    # however note that the sorting method is case insensitive

    # base year files
    if path.match("VT_*.*", case_sensitive=False):
        rank = 0
    # The base year transformation file
    elif path.match("BY_Trans.*", case_sensitive=False):
        rank = 1
    # subres files
    elif path.match("SubRES_TMPL/SubRES_*.*", case_sensitive=False):
        rank = 2
    # SysSettings
    elif path.match("SysSettings.*", case_sensitive=False):
        rank = 3
    # Trade links and params
    elif path.match("SuppXLS/Trades/*.*", case_sensitive=False):
        rank = 4
    # Demand scenarios
    elif path.match("SuppXLS/Demands/*.*", case_sensitive=False):
        rank = 5
    # All other scenario files
    elif path.match("SuppXLS/Scen_*.*", case_sensitive=False):
        rank = 6
    else:
        # if a file does not meet the pattern, we should put it last but add a warning
        warnings.warn(f"{path} does not match a known workbook pattern; ordered last")
        rank = 7
    return rank, name, path.as_posix()


def resolve_case(
    name: str,
    input_root: Path = DEFAULT_INPUT_ROOT,
    groups_path: Path | None = None,
    *,
    cases_dir: Path = DEFAULT_CASES_DIR,
) -> ResolvedCase:
    """Resolve a named case to a de-duplicated, globally ordered workbook list."""
    cases_dir = cases_dir.resolve()
    cases = _load_cases(cases_dir)
    manifests = {key: _resolve_manifest(cases, key) for key in cases}
    if name not in manifests:
        raise CaseConfigurationError(f"Unknown case {name!r} in {cases_dir}")
    manifest_path = cases[name][0]
    manifest = manifests[name]
    input_root = input_root.resolve()
    if not input_root.is_dir():
        raise CaseConfigurationError(
            f"Input root does not exist: {input_root}. "
            "Run PREPARE-TIMES-NZ first or pass --input-root."
        )
    selected_groups = _string_list(manifest.get("groups", []), "groups", manifest_path)
    if not selected_groups:
        raise CaseConfigurationError(
            f"{manifest_path}: select at least one input group"
        )
    groups_path = groups_path or cases_dir.parent / "input-groups.toml"
    group_data = read_toml(groups_path).get("groups")
    if not isinstance(group_data, dict):
        raise CaseConfigurationError(f"{groups_path}: expected a [groups] table")
    patterns = [
        pattern
        for group in selected_groups
        for pattern in _group_patterns(group_data, group)
    ]
    patterns.extend(
        _string_list(manifest.get("add_files", []), "add_files", manifest_path)
    )
    files = _expand_patterns(input_root, patterns)
    removals = set(
        _string_list(manifest.get("remove_files", []), "remove_files", manifest_path)
    )
    files = [
        path
        for path in files
        if path.relative_to(input_root).as_posix() not in removals
    ]
    unique_files = tuple(dict.fromkeys(files))
    if not unique_files:
        raise CaseConfigurationError(
            f"{manifest_path}: selected groups resolve to no workbooks"
        )
    unsupported = [
        path for path in unique_files if path.suffix.lower() not in {".xlsx", ".xlsm"}
    ]
    if unsupported:
        raise CaseConfigurationError(
            f"Unsupported workbook type(s): {', '.join(map(str, unsupported))}"
        )
    return ResolvedCase(
        manifest_path,
        name,
        input_root,
        tuple(selected_groups),
        tuple(sorted(unique_files, key=_workbook_sort_key)),
        manifest,
    )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _case_settings(case: ResolvedCase) -> tuple[str, str, int]:
    """Return the selected executor and basic TIMES settings for a case."""
    solve = case.manifest.get("solve", {})
    if not isinstance(solve, dict):
        raise CaseConfigurationError(
            f"{case.manifest_path}: [solve] must be a TOML table"
        )
    executor = solve.get("executor")
    if not isinstance(executor, str) or not executor:
        raise CaseConfigurationError(
            f"{case.manifest_path}: [solve].executor must be a non-empty string"
        )
    times = case.manifest.get("times", {})
    if not isinstance(times, dict):
        raise CaseConfigurationError(
            f"{case.manifest_path}: [times] must be a TOML table"
        )
    solver = times.get("solver", "cplex")
    reslim = times.get("reslim", 50000)
    if not isinstance(solver, str) or not solver:
        raise CaseConfigurationError(
            f"{case.manifest_path}: [times].solver must be a non-empty string"
        )
    if not isinstance(reslim, int) or isinstance(reslim, bool) or reslim < 0:
        raise CaseConfigurationError(
            f"{case.manifest_path}: [times].reslim must be a non-negative integer"
        )
    return executor, solver, reslim


def _render_run_file(
    case: ResolvedCase, output_dir: Path, solver: str, reslim: int
) -> Path:
    """Render the project-owned, path-independent TIMES run program."""
    try:
        template = RUN_TEMPLATE.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise RuntimeError(f"Missing TIMES run template: {RUN_TEMPLATE}") from error
    rendered = (
        template.replace("__CASE_NAME__", case.name)
        .replace("__SOLVER__", solver)
        .replace("__RESLIM__", str(reslim))
    )
    run_path = output_dir / f"{case.name}.run"
    run_path.write_text(rendered, encoding="utf-8")
    return run_path


def xl2times_options(case: ResolvedCase) -> tuple[str, bool]:
    """Return the case's xl2times ``regions`` string and dummy-import flag."""
    settings = case.manifest.get("xl2times", {})
    if not isinstance(settings, dict):
        raise CaseConfigurationError(
            f"{case.manifest_path}: [xl2times] must be a TOML table"
        )
    regions = settings.get("regions", [])
    if not isinstance(regions, list) or not all(isinstance(r, str) for r in regions):
        raise CaseConfigurationError(f"{case.manifest_path}: regions must be a list")
    dummy = settings.get("include_dummy_imports", False)
    if not isinstance(dummy, bool):
        raise CaseConfigurationError(
            f"{case.manifest_path}: include_dummy_imports must be true or false"
        )
    return ",".join(regions), dummy


def build_case(
    case: ResolvedCase,
    output_dir: Path,
    runner: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> Path:
    """Replace a generated case directory with a fresh DD export."""
    output_dir = output_dir.resolve()
    if output_dir.exists():
        if not output_dir.is_dir() or output_dir.is_symlink():
            raise CaseConfigurationError(
                "Refusing to replace non-directory or symlink output path: "
                f"{output_dir}"
            )
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True)
    regions, include_dummy_imports = xl2times_options(case)
    command = [
        sys.executable,
        "-m",
        "solve_times_nz.xl2times_compat",
        *(str(path) for path in case.files),
        "--dd",
        "--output_dir",
        str(output_dir),
    ]
    if regions:
        command += ["--regions", regions]
    if include_dummy_imports:
        command.append("--include_dummy_imports")
    try:
        runner(command, check=True, text=True, cwd=output_dir)
    except subprocess.CalledProcessError as error:
        raise RuntimeError(
            f"xl2times DD export failed with exit code {error.returncode}"
        ) from error
    missing = [name for name in REQUIRED_DD_FILES if not (output_dir / name).is_file()]
    if missing:
        raise RuntimeError(
            f"xl2times did not create required DD file(s): {', '.join(missing)}"
        )
    executor, solver, reslim = _case_settings(case)
    run_path = _render_run_file(case, output_dir, solver, reslim)
    if solver.lower() == "cplex":
        try:
            shutil.copy2(CPLEX_OPTIONS_TEMPLATE, output_dir / "cplex.opt")
        except FileNotFoundError as error:
            raise RuntimeError(
                f"Missing CPLEX options template: {CPLEX_OPTIONS_TEMPLATE}"
            ) from error
    manifest = {
        "case_name": case.name,
        "scenario_name": versioned_case_name(case.name),
        "built_at": datetime.now(UTC).isoformat(),
        "input_root": str(case.input_root),
        "case_manifest": str(case.manifest_path),
        "groups": list(case.groups),
        "inputs": [
            {
                "path": path.relative_to(case.input_root).as_posix(),
                "sha256": _sha256(path),
            }
            for path in case.files
        ],
        "command": command,
        "python_version": sys.version,
        "xl2times": "0.3.0",
        "executor": executor,
        "times": {"solver": solver, "reslim": reslim},
        "run_file": run_path.name,
        "run_template_sha256": _sha256(RUN_TEMPLATE),
        "cplex_options_template_sha256": (
            _sha256(CPLEX_OPTIONS_TEMPLATE) if solver.lower() == "cplex" else None
        ),
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return output_dir
