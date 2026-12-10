"""Prepare national load curves, year fractions, and RBS demand profiles.

National GXP data calibrates base-year electricity demand by island. RBS data
provides residential end-use curves and road charging curves with assumed limits
on additional shifting to night. Outputs are written to settings/load_curves.
"""

import pandas as pd

from prepare_times_nz.stage_0.stage_0_settings import BASE_YEAR
from prepare_times_nz.stage_2.load_curves import national_curves, residential_curves
from prepare_times_nz.stage_2.load_curves.transport_curves import (
    prepare_transport_curves,
)
from prepare_times_nz.utilities.filepaths import ASSUMPTIONS, STAGE_1_DATA, STAGE_2_DATA
from prepare_times_nz.utilities.timeslices import get_hour_to_time_map

if __name__ == "__main__":
    national_curves.main()
    residential_curves.main()
    curve_dir = STAGE_2_DATA / "settings/load_curves"
    transport = prepare_transport_curves(
        pd.read_parquet(STAGE_1_DATA / "res_baseline/power_demand_by_tou.parquet"),
        pd.read_csv(curve_dir / "yrfr.csv"),
        pd.read_csv(ASSUMPTIONS / "transport_demand/charging_curves.csv"),
        BASE_YEAR,
        get_hour_to_time_map(),
    )
    transport.to_csv(curve_dir / "transport_curves.csv", index=False)
