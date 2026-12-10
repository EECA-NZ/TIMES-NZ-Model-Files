"""Pure transformations for the MBIE energy balance calibration table."""

import pandas as pd

SECTOR_MAP_COLUMNS = {"Entry", "BalanceCategory", "SectorGroup", "CalibrationSector"}
FUEL_MAP_COLUMNS = {"Fuel", "CalibrationFuel"}
OUTPUT_KEYS = [
    "SectorGroup",
    "CalibrationSector",
    "CalibrationFuel",
    "Year",
    "Unit",
]


def _check_map(mapping: pd.DataFrame, key: str, columns: set[str], name: str) -> None:
    """Require the expected columns and one row per key."""
    missing = columns - set(mapping.columns)
    if missing:
        raise ValueError(f"{name} is missing columns: " + ", ".join(sorted(missing)))
    if mapping[key].duplicated().any():
        raise ValueError(f"{name} has duplicate {key} rows")


def build_balance_calibration(
    balance: pd.DataFrame,
    sector_map: pd.DataFrame,
    fuel_map: pd.DataFrame,
    unit: str = "Gross PJ",
) -> pd.DataFrame:
    """Return MBIE demand and international bunkers labelled for TIMES calibration.

    Every balance entry and fuel must appear in its map, so a new MBIE
    category fails here instead of being dropped. Only `unit` rows are kept
    (Gross and Net PJ differ by calorific basis). Fuels are summed to their
    calibration fuel; rows are one per sector group, calibration sector,
    calibration fuel, year and unit. Lumped-block entries keep their sector
    group under the OtherIndustry calibration sector.
    """
    _check_map(sector_map, "Entry", SECTOR_MAP_COLUMNS, "Sector map")
    _check_map(fuel_map, "Fuel", FUEL_MAP_COLUMNS, "Fuel map")

    unmapped_entries = set(balance["Entry"]) - set(sector_map["Entry"])
    if unmapped_entries:
        raise ValueError(
            "Unmapped MBIE entries: " + ", ".join(sorted(unmapped_entries))
        )
    unmapped_fuels = set(balance["Fuel"]) - set(fuel_map["Fuel"])
    if unmapped_fuels:
        raise ValueError("Unmapped MBIE fuels: " + ", ".join(sorted(unmapped_fuels)))

    demand_entries = sector_map.loc[
        sector_map["BalanceCategory"].isin(["Demand", "International transport"])
    ]
    blank = demand_entries.loc[
        demand_entries[["SectorGroup", "CalibrationSector"]].isna().any(axis=1),
        "Entry",
    ]
    if not blank.empty:
        raise ValueError("Demand entries need a group: " + ", ".join(sorted(blank)))
    if unit not in set(balance["Unit"]):
        raise ValueError(f"Balance has no {unit} rows")
    demand = (
        balance[balance["Unit"] == unit]
        .merge(
            demand_entries[["Entry", "SectorGroup", "CalibrationSector"]], on="Entry"
        )
        .merge(fuel_map[["Fuel", "CalibrationFuel"]], on="Fuel")
    )

    # A demand row with a fuel we have excluded would be silently lost
    if demand["CalibrationFuel"].isna().any():
        lost = demand.loc[demand["CalibrationFuel"].isna(), "Fuel"].unique()
        raise ValueError("Demand rows use unmapped fuels: " + ", ".join(sorted(lost)))

    return (
        demand.groupby(OUTPUT_KEYS, as_index=False)["Value"]
        .sum()
        .sort_values(OUTPUT_KEYS, ignore_index=True)
    )
