"""Unit tests for calibration mapping and comparison, using fake data."""

import pandas as pd
import pytest

from qa_times_nz.calibration.compare import (
    calibration_table,
    map_model_demand,
    summarise,
)

SECTORS = pd.DataFrame(
    {
        "SectorGroup": ["Industry", "Industry", "Residential"],
        "Sector": ["Iron & Steel", "Food", "Detached"],
        "CalibrationSector": ["OtherIndustry", "Food", "Residential"],
    }
)
FUELS = pd.DataFrame({"Fuel": ["Coal", "Wood"], "CalibrationFuel": ["Coal", "Solid"]})


def model_rows(*rows):
    return pd.DataFrame(
        rows, columns=["SectorGroup", "Sector", "Fuel", "Period", "Unit", "Value"]
    )


def observed_rows(*rows):
    return pd.DataFrame(
        rows,
        columns=[
            "SectorGroup",
            "CalibrationSector",
            "CalibrationFuel",
            "Year",
            "Value",
        ],
    )


def test_map_model_demand_rejects_unmapped_labels():
    model = model_rows(("Industry", "Mystery", "Coal", 2023, "PJ", 1.0))
    with pytest.raises(ValueError, match="Mystery"):
        map_model_demand(model, SECTORS, FUELS)


def test_calibration_table_and_summary_use_shared_years_and_rank_misses():
    steady = model_rows(
        ("Industry", "Food", "Coal", 2023, "PJ", 10.0),
        ("Industry", "Iron & Steel", "Coal", 2023, "PJ", 5.0),
        ("Industry", "Food", "Coal", 2030, "PJ", 99.0),  # not observed
    )
    shift = model_rows(("Industry", "Food", "Coal", 2023, "PJ", 12.0))
    observed = observed_rows(
        ("Industry", "Food", "Coal", 2023, 10.0),
        ("Industry", "OtherIndustry", "Coal", 2023, 8.0),
    )
    mapped = {
        "Steady": map_model_demand(steady, SECTORS, FUELS),
        "Shift": map_model_demand(shift, SECTORS, FUELS),
    }
    table = calibration_table(observed, mapped)
    assert set(table.Period) == {2023}

    summary = summarise(table, ["CalibrationSector"], ["Steady", "Shift"])
    # OtherIndustry: observed 8, Steady 5, Shift 0 (absent counts as zero); Food: 10, 10, 12
    assert summary.CalibrationSector.tolist() == ["OtherIndustry", "Food"]
    assert summary["Shift Diff"].tolist() == [-8.0, 2.0]
    assert summary["Steady %"].tolist() == [-37.5, 0.0]


def test_calibration_table_requires_shared_years():
    mapped = map_model_demand(
        model_rows(("Industry", "Food", "Coal", 2030, "PJ", 1.0)), SECTORS, FUELS
    )
    with pytest.raises(ValueError, match="no years"):
        calibration_table(
            observed_rows(("Industry", "Food", "Coal", 2023, 1.0)), {"Steady": mapped}
        )
