"""Load the observed MBIE table, the TIMES concordances and model demand."""

from pathlib import Path

import pandas as pd

REPOSITORY_ROOT = Path(__file__).resolve().parents[4]
OBSERVED_PATH = (
    REPOSITORY_ROOT
    / "PREPARE-TIMES-NZ/data_intermediate/historical_calibration"
    / "mbie_gross_demand_balance_calibration.csv"
)
CONCORDANCE_DIR = (
    REPOSITORY_ROOT / "PREPARE-TIMES-NZ/data_raw/concordances/mbie_balance_calibration"
)

OBSERVED_KEY = ["SectorGroup", "CalibrationSector", "CalibrationFuel", "Year"]
SECTOR_MAP_COLUMNS = ["SectorGroup", "Sector", "CalibrationSector"]
FUEL_MAP_COLUMNS = ["Fuel", "CalibrationFuel"]
MODEL_COLUMNS = ["Scenario", "SectorGroup", "Sector", "Fuel", "Period", "Unit", "Value"]


def _read(path: Path, columns: list[str], key: list[str]) -> pd.DataFrame:
    """Read a CSV, require its columns, and require unique keys and no blanks."""
    frame = pd.read_csv(path, encoding="utf-8-sig", keep_default_na=False)
    missing = set(columns) - set(frame.columns)
    if missing:
        raise ValueError(f"Missing columns {sorted(missing)} in {path}")
    frame = frame[columns]
    if (frame == "").any().any():
        raise ValueError(f"Blank values in {path}")
    if frame.duplicated(key).any():
        raise ValueError(f"Duplicate {key} rows in {path}")
    return frame


def load_observed(path: Path = OBSERVED_PATH) -> pd.DataFrame:
    """Read the PREPARE calibration table; it must hold a single unit."""
    frame = _read(path, [*OBSERVED_KEY, "Unit", "Value"], OBSERVED_KEY)
    if set(frame.Unit) != {"Gross PJ"}:
        raise ValueError(f"Expected Gross PJ in {path}: {sorted(frame.Unit.unique())}")
    return frame.astype({"Year": int, "Value": float})


def load_concordances(directory: Path = CONCORDANCE_DIR) -> tuple[pd.DataFrame, ...]:
    """Return the model (sector map, fuel map) to calibration labels."""
    sectors = _read(
        directory / "times_sector_calibration.csv",
        SECTOR_MAP_COLUMNS,
        ["SectorGroup", "Sector"],
    )
    fuels = _read(directory / "times_fuel_calibration.csv", FUEL_MAP_COLUMNS, ["Fuel"])
    return sectors, fuels


def load_model_demand(selected: dict) -> pd.DataFrame:
    """Read one resolved input's labelled energy demand for its scenario."""
    relative = "labelled/energy_demand.parquet"
    if relative not in selected["files"]:
        raise ValueError(f"{relative} is not declared in {selected['manifest_path']}")
    path = selected["result_root"] / relative
    if not path.is_file():
        raise FileNotFoundError(f"Missing labelled energy demand: {path}")
    frame = pd.read_parquet(path, columns=MODEL_COLUMNS)
    return frame.loc[frame.Scenario.eq(selected["scenario"])].drop(columns="Scenario")
