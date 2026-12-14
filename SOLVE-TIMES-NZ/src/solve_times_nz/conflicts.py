"""Detect source-workbook conflicts in a resolved TIMES case."""

from __future__ import annotations

from collections import defaultdict
from contextlib import redirect_stderr
from dataclasses import dataclass
from io import StringIO
from typing import Any, Iterable

import pandas as pd
from loguru import logger
from xl2times import main as xl2times_main
from xl2times import transforms

from solve_times_nz.case import (
    CaseConfigurationError,
    ResolvedCase,
    xl2times_options,
)
from solve_times_nz.xl2times_compat import configure_hooks


@dataclass(frozen=True)
class Conflict:
    """Different workbooks supply different values for one TIMES parameter key."""

    table: str
    key: tuple[tuple[str, str], ...]
    values: tuple[tuple[str, tuple[str, ...]], ...]
    later_file: str


@dataclass(frozen=True)
class _SourceContext:
    """Resolved source paths and their precedence for one case."""

    paths: dict[str, str]
    order: dict[str, int]


def _value(value: object) -> str:
    """Use a stable display and comparison value for an xl2times field."""
    return "<missing>" if pd.isna(value) else str(value)


def _mapped_parameter_rows(
    tables: dict[str, pd.DataFrame], mappings: Iterable[Any]
) -> dict[str, list[pd.DataFrame]]:
    """Retain parameter rows and their sources, using xl2times' output mappings."""
    mapped: dict[str, list[pd.DataFrame]] = defaultdict(list)
    for mapping in mappings:
        if "VALUE" not in mapping.times_cols or mapping.xl_name not in tables:
            continue
        dataframe = tables[mapping.xl_name].copy()
        for column, expected in mapping.filter_rows.items():
            if column not in dataframe.columns:
                dataframe = dataframe.iloc[0:0]
                break
            dataframe = dataframe.loc[
                dataframe[column].astype(str).str.lower().eq(str(expected).lower())
            ]
        if dataframe.empty or not set(mapping.xl_cols).issubset(dataframe.columns):
            continue
        for times_column, xl_column in mapping.col_map.items():
            dataframe[times_column] = dataframe[xl_column]
        columns = [*mapping.times_cols, "source_filename"]
        if not set(columns).issubset(dataframe.columns):
            continue
        mapped[mapping.times_name].append(dataframe[columns])
    return mapped


def _group_parameter_rows(
    dataframe: pd.DataFrame, key_columns: list[str]
) -> Iterable[tuple[object, pd.DataFrame]]:
    """Group parameter rows, including scalar parameters with no key columns."""
    if not key_columns:
        return [((), dataframe)]
    return dataframe.groupby(key_columns, dropna=False, sort=True)


def _source_values(
    rows: pd.DataFrame, source_context: _SourceContext
) -> dict[str, set[str]]:
    """Collect each contributing workbook's values for a parameter key."""
    values_by_source: dict[str, set[str]] = defaultdict(set)
    for _, row in rows.iterrows():
        source_name = _value(row["source_filename"])
        if source_name != "<missing>":
            values_by_source[source_context.paths.get(source_name, source_name)].add(
                _value(row["VALUE"])
            )
    return values_by_source


def _make_conflict(
    table: str,
    key_columns: list[str],
    key: object,
    rows: pd.DataFrame,
    source_context: _SourceContext,
) -> Conflict | None:
    """Create a conflict when rows for one key have competing source values."""
    values_by_source = _source_values(rows, source_context)
    all_values = {value for values in values_by_source.values() for value in values}
    if len(values_by_source) < 2 or len(all_values) < 2:
        return None
    key_values = key if isinstance(key, tuple) else (key,)
    ordered_values = sorted(
        values_by_source.items(), key=lambda item: source_context.order.get(item[0], -1)
    )
    return Conflict(
        table,
        tuple(zip(key_columns, map(_value, key_values), strict=True)),
        tuple((source, tuple(sorted(values))) for source, values in ordered_values),
        ordered_values[-1][0],
    )


def find_conflicts_from_tables(
    tables: dict[str, pd.DataFrame],
    mappings: Iterable[Any],
    source_paths: dict[str, str],
    source_order: dict[str, int] | None = None,
) -> list[Conflict]:
    """Return parameter keys with different values from two or more workbooks.

    ``tables`` must be the completed xl2times dictionary, before the final DD
    writer discards ``source_filename``. This intentionally ignores exact
    duplicate values: their file order cannot change the exported parameter.
    """
    conflicts: list[Conflict] = []
    source_context = _SourceContext(source_paths, source_order or {})
    for table, dataframes in _mapped_parameter_rows(tables, mappings).items():
        dataframe = pd.concat(dataframes, ignore_index=True)
        key_columns = [
            column
            for column in dataframe.columns
            if column not in {"VALUE", "source_filename"}
        ]
        for key, rows in _group_parameter_rows(dataframe, key_columns):
            conflict = _make_conflict(table, key_columns, key, rows, source_context)
            if conflict:
                conflicts.append(conflict)
    return sorted(conflicts, key=lambda conflict: (conflict.table, conflict.key))


def find_case_conflicts(case: ResolvedCase) -> list[Conflict]:
    """Load a case through xl2times and identify precedence-sensitive values."""
    # xl2times emits its full internal table dump at this workspace's debug log
    # level. This command is intended to print only the concise conflict report.
    regions, include_dummy_imports = xl2times_options(case)
    logger.disable("xl2times")
    try:
        # shortcut: hooks patch xl2times for the whole process, fine for the CLI
        configure_hooks()
        with redirect_stderr(StringIO()):
            model, config = xl2times_main.read_xl(
                [str(path) for path in case.files],
                regions=regions,
                include_dummy_imports=include_dummy_imports,
                no_cache=True,
            )
        tables = transforms.convert_to_string(transforms.complete_dictionary(model))
    finally:
        logger.enable("xl2times")
    stems = [path.stem for path in case.files]
    duplicates = sorted({stem for stem in stems if stems.count(stem) > 1})
    if duplicates:
        # xl2times labels rows by file stem, so same-stem files cannot be told apart
        raise CaseConfigurationError(
            f"Workbooks share a file name stem: {', '.join(duplicates)}"
        )
    source_paths = {
        path.stem: path.relative_to(case.input_root).as_posix() for path in case.files
    }
    source_order = {
        path.relative_to(case.input_root).as_posix(): index
        for index, path in enumerate(case.files)
    }
    return find_conflicts_from_tables(
        tables, config.times_xl_maps, source_paths, source_order
    )


def format_conflicts(conflicts: Iterable[Conflict], verbose: bool = False) -> list[str]:
    """Format conflicts for the command-line report."""
    materialised = list(conflicts)
    if not materialised:
        return ["No precedence-sensitive parameter conflicts found."]
    lines = [f"Found {len(materialised)} precedence-sensitive parameter conflict(s):"]
    if not verbose:
        summaries: dict[tuple[str, tuple[str, ...], str], int] = defaultdict(int)
        for conflict in materialised:
            summaries[
                (
                    conflict.table,
                    tuple(source for source, _ in conflict.values),
                    conflict.later_file,
                )
            ] += 1
        for (table, sources, winner), count in sorted(summaries.items()):
            lines.append(
                f"{table}: {count} key(s); "
                f"sources: {', '.join(sources)}; later file: {winner}"
            )
        lines.append("Use --verbose to print every key and value.")
        return lines
    for conflict in materialised:
        key = ", ".join(f"{column}={value}" for column, value in conflict.key)
        lines.append(f"{conflict.table}: {key}")
        lines.extend(
            f"  {source}: {', '.join(values)}" for source, values in conflict.values
        )
        lines.append(f"  later file: {conflict.later_file}")
    return lines
