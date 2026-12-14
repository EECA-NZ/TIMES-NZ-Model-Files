"""Stage published crude oil prices for use in scenario preparation."""

import pandas as pd

from prepare_times_nz.stage_3.oil_price_projections import prepare_oil_price_projections
from prepare_times_nz.utilities.data_in_out import _save_data
from prepare_times_nz.utilities.filepaths import EXTERNAL_DATA, STAGE_3_DATA


def main():
    """Write all WEO crude price points in 2023 USD to a single Stage 3 file."""
    paths = sorted((EXTERNAL_DATA / "iea").glob("weo_*_crude.csv"))
    index_data = pd.read_csv(EXTERNAL_DATA / "fred/usd_deflators.csv")
    prices = prepare_oil_price_projections(
        [pd.read_csv(path) for path in paths], index_data
    )
    _save_data(
        prices,
        "oil_price_projections.csv",
        "Oil price projections in 2023 USD",
        STAGE_3_DATA / "oil_and_gas",
    )


if __name__ == "__main__":
    main()
