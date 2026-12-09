"""Unit tests for the MBIE balance calibration table."""

import pandas as pd
import pytest

from prepare_times_nz.reporting_metadata.calibration import build_balance_calibration

SECTOR_MAP = pd.DataFrame(
    {
        "Entry": ["Residential", "Basic Metals", "Imports"],
        "BalanceCategory": ["Demand", "Demand", "Supply"],
        "SectorGroup": ["Residential", "Industry", None],
        "CalibrationSector": ["Residential", "OtherIndustry", None],
    }
)
FUEL_MAP = pd.DataFrame(
    {
        "Fuel": ["Lignite", "Bituminous", "Hydro"],
        "CalibrationFuel": ["Coal", "Coal", None],
    }
)


def balance(rows):
    """Fake balance with Entry, Fuel and Value; other columns are constant."""
    data = pd.DataFrame(rows, columns=["Entry", "Fuel", "Value"])
    return data.assign(Year=2023, Unit="Gross PJ")


def test_keeps_demand_rows_only_and_adds_groups():
    data = balance(
        [
            ("Residential", "Lignite", 1.0),
            ("Residential", "Bituminous", 0.5),
            ("Basic Metals", "Bituminous", 2.0),
            ("Imports", "Hydro", 9.0),
        ]
    )

    result = build_balance_calibration(data, SECTOR_MAP, FUEL_MAP)

    assert result["Value"].sum() == 3.5
    assert {"Fuel", "Entry"}.isdisjoint(result.columns)
    # Coal types in the same sector are summed into one row
    residential = result[result["SectorGroup"] == "Residential"]
    assert residential["Value"].tolist() == [1.5]
    assert set(result["CalibrationFuel"]) == {"Coal"}
    # Lumped block keeps its group under the OtherIndustry calibration sector
    lumped = result[result["SectorGroup"] == "Industry"].iloc[0]
    assert lumped["CalibrationSector"] == "OtherIndustry"
    assert lumped["Value"] == 2.0


def test_demand_entry_without_group_raises():
    blank = SECTOR_MAP.copy()
    blank.loc[1, "CalibrationSector"] = None
    with pytest.raises(ValueError, match="Demand entries need a group: Basic Metals"):
        build_balance_calibration(
            balance([("Residential", "Lignite", 1.0)]), blank, FUEL_MAP
        )


def test_adds_international_bunkers_to_domestic_transport_by_fuel():
    sectors = pd.DataFrame(
        {
            "Entry": ["Transport", "International transport"],
            "BalanceCategory": ["Demand", "International transport"],
            "SectorGroup": "Transport",
            "CalibrationSector": "Transport",
        }
    )
    fuels = pd.DataFrame(
        {
            "Fuel": ["Av. Fuel/Kero", "Fuel Oil", "Diesel", "Others"],
            "CalibrationFuel": ["Jet fuel", "Fuel oil", "Diesel", "Other fuels"],
        }
    )
    data = balance(
        [
            ("Transport", "Av. Fuel/Kero", 2.0),
            ("International transport", "Av. Fuel/Kero", 4.0),
            ("Transport", "Fuel Oil", 1.0),
            ("International transport", "Fuel Oil", 3.0),
            ("International transport", "Diesel", 0.5),
            ("International transport", "Others", 0.25),
        ]
    )

    result = build_balance_calibration(data, sectors, fuels)

    assert set(zip(result.SectorGroup, result.CalibrationSector)) == {
        ("Transport", "Transport")
    }
    assert result.set_index("CalibrationFuel").Value.to_dict() == {
        "Jet fuel": 6.0,
        "Fuel oil": 4.0,
        "Diesel": 0.5,
        "Other fuels": 0.25,
    }


def test_unmapped_entry_or_fuel_raises():
    with pytest.raises(ValueError, match="Unmapped MBIE entries: Mining"):
        build_balance_calibration(
            balance([("Mining", "Lignite", 1.0)]), SECTOR_MAP, FUEL_MAP
        )
    with pytest.raises(ValueError, match="Unmapped MBIE fuels: Wind"):
        build_balance_calibration(
            balance([("Residential", "Wind", 1.0)]), SECTOR_MAP, FUEL_MAP
        )


def test_demand_row_with_excluded_fuel_raises():
    with pytest.raises(ValueError, match="Demand rows use unmapped fuels: Hydro"):
        build_balance_calibration(
            balance([("Residential", "Hydro", 1.0)]), SECTOR_MAP, FUEL_MAP
        )


def test_duplicate_map_rows_raise():
    doubled = pd.concat([SECTOR_MAP, SECTOR_MAP.iloc[[0]]])
    with pytest.raises(ValueError, match="duplicate Entry"):
        build_balance_calibration(
            balance([("Residential", "Lignite", 1.0)]), doubled, FUEL_MAP
        )


def test_only_requested_unit_is_kept():
    gross = balance([("Residential", "Lignite", 1.0)])
    net = gross.assign(Unit="Net PJ", Value=1.1)

    result = build_balance_calibration(pd.concat([net, gross]), SECTOR_MAP, FUEL_MAP)

    assert result["Unit"].tolist() == ["Gross PJ"]
    assert result["Value"].tolist() == [1.0]
    with pytest.raises(ValueError, match="no Net PJ rows"):
        build_balance_calibration(gross, SECTOR_MAP, FUEL_MAP, unit="Net PJ")
