"""Read the MBIE energy balance and concordances; write the calibration table."""

import pandas as pd

from prepare_times_nz.reporting_metadata.calibration import build_balance_calibration
from prepare_times_nz.utilities.data_in_out import _save_data
from prepare_times_nz.utilities.filepaths import (
    CONCORDANCES,
    DATA_INTERMEDIATE,
    STAGE_1_DATA,
)

CONCORDANCE_DIR = CONCORDANCES / "mbie_balance_calibration"
OUTPUT_DIR = DATA_INTERMEDIATE / "historical_calibration"


def main() -> None:
    """Build the MBIE balance calibration table."""
    balance = pd.read_csv(STAGE_1_DATA / "mbie" / "energy_balance.csv")
    sector_map = pd.read_csv(CONCORDANCE_DIR / "mbie_sector_calibration.csv")
    fuel_map = pd.read_csv(CONCORDANCE_DIR / "mbie_fuel_calibration.csv")

    calibration = build_balance_calibration(balance, sector_map, fuel_map)

    _save_data(
        calibration,
        "mbie_gross_demand_balance_calibration.csv",
        label="Saving MBIE balance calibration data",
        filepath=OUTPUT_DIR,
    )


if __name__ == "__main__":
    main()
