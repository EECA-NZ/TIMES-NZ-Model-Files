"""Tests for precedence-sensitive source-workbook conflict reporting."""

from types import SimpleNamespace

import pandas as pd

from solve_times_nz.conflicts import find_conflicts_from_tables, format_conflicts


def _mapping() -> SimpleNamespace:
    return SimpleNamespace(
        xl_name="Attributes",
        times_name="PRC_ACTC",
        times_cols=["REG", "PRC", "VALUE"],
        xl_cols=["region", "process", "value"],
        col_map={"REG": "region", "PRC": "process", "VALUE": "value"},
        filter_rows={},
    )


def test_reports_different_values_for_one_parameter_key() -> None:
    tables = {
        "Attributes": pd.DataFrame(
            {
                "region": ["NI", "NI"],
                "process": ["P1", "P1"],
                "value": [1, 2],
                "source_filename": ["base", "scenario"],
            }
        )
    }

    conflicts = find_conflicts_from_tables(
        tables, [_mapping()], {"base": "Base.xlsx", "scenario": "Scen_Test.xlsx"}
    )

    assert len(conflicts) == 1
    assert conflicts[0].table == "PRC_ACTC"
    assert conflicts[0].values == (("Base.xlsx", ("1",)), ("Scen_Test.xlsx", ("2",)))
    assert conflicts[0].current_winner == "Scen_Test.xlsx"


def test_ignores_identical_values_and_one_source_duplicates() -> None:
    tables = {
        "Attributes": pd.DataFrame(
            {
                "region": ["NI", "NI", "SI", "SI"],
                "process": ["P1", "P1", "P2", "P2"],
                "value": [1, 1, 2, 3],
                "source_filename": ["base", "scenario", "base", "base"],
            }
        )
    }

    conflicts = find_conflicts_from_tables(tables, [_mapping()], {})

    assert conflicts == []
    assert format_conflicts(conflicts) == [
        "No precedence-sensitive parameter conflicts found."
    ]


def test_compact_report_groups_conflicts_by_parameter_and_sources() -> None:
    tables = {
        "Attributes": pd.DataFrame(
            {
                "region": ["NI", "NI", "SI", "SI"],
                "process": ["P1", "P1", "P2", "P2"],
                "value": [1, 2, 3, 4],
                "source_filename": ["base", "scenario", "base", "scenario"],
            }
        )
    }

    conflicts = find_conflicts_from_tables(tables, [_mapping()], {})

    assert format_conflicts(conflicts) == [
        "Found 2 precedence-sensitive parameter conflict(s):",
        "PRC_ACTC: 2 key(s); sources: base, scenario; current-order winner: scenario",
        "Use --verbose to print every key and value.",
    ]
