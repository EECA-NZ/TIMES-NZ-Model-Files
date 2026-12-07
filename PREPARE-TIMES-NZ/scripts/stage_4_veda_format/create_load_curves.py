"""
Orchestrates building of Veda files for demand projections
"""

import pandas as pd

from prepare_times_nz.stage_0.stage_0_settings import BASE_YEAR
from prepare_times_nz.stage_4.load_curves import main as load_curves
from prepare_times_nz.stage_4.transport_charging import build_charging_tables
from prepare_times_nz.utilities.filepaths import STAGE_2_DATA, STAGE_4_DATA


def main():
    """
    Creates veda files for load curves
    (also known as the COM_FR scenarios)
    As well as the technology AFs for some technologies
    """
    load_curves()
    curve_dir = STAGE_2_DATA / "settings/load_curves"
    tables = build_charging_tables(
        pd.read_csv(curve_dir / "transport_curves.csv"),
        pd.read_csv(curve_dir / "yrfr.csv"),
        BASE_YEAR,
    )
    for filename, table in tables.items():
        table.to_csv(STAGE_4_DATA / "scen_com_fr" / filename, index=False)


if __name__ == "__main__":
    main()
