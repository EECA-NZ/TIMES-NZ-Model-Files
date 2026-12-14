"""Stage published crude oil prices for use in scenario preparation."""

import pandas as pd

from prepare_times_nz.stage_3.oil_price_projections import combine_oil_price_projections
from prepare_times_nz.utilities.data_in_out import _save_data
from prepare_times_nz.utilities.filepaths import EXTERNAL_DATA, STAGE_3_DATA


def main():
    """Write all WEO crude price points to a single Stage 3 file."""
    paths = sorted((EXTERNAL_DATA / "iea").glob("weo_*_crude.csv"))
    prices = combine_oil_price_projections([pd.read_csv(path) for path in paths])
    _save_data(
        prices,
        "oil_price_projections.csv",
        "Published oil prices",
        STAGE_3_DATA / "oil_and_gas",
    )


if __name__ == "__main__":
    main()
