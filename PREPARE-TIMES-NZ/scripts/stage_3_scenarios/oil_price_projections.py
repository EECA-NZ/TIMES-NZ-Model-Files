"""Stage published and custom crude oil prices for scenario preparation."""

import tomllib

import pandas as pd

from prepare_times_nz.stage_3.oil_price_projections import prepare_oil_price_projections
from prepare_times_nz.utilities.data_in_out import _save_data
from prepare_times_nz.utilities.filepaths import (
    ASSUMPTIONS,
    EXTERNAL_DATA,
    STAGE_3_DATA,
)


def main():
    """Write WEO and configured custom price points in 2023 USD."""
    paths = sorted((EXTERNAL_DATA / "iea").glob("weo_*_crude.csv"))
    extracts = [pd.read_csv(path) for path in paths]
    input_dir = ASSUMPTIONS / "oil_and_gas"
    with (input_dir / "oil_price_assumptions.toml").open("rb") as file:
        assumptions = tomllib.load(file)
    for selection in assumptions["scenarios"].values():
        if "file" in selection:
            path = input_dir / selection["file"]
            custom = pd.read_csv(path)
            if not custom["Scenario"].eq(selection["scenario"]).all():
                raise ValueError(f"{path}: expected scenario {selection['scenario']}")
            extracts.append(custom.assign(Source=selection["source"]))
    index_data = pd.read_csv(EXTERNAL_DATA / "fred/usd_deflators.csv")
    prices = prepare_oil_price_projections(extracts, index_data)
    _save_data(
        prices,
        "oil_price_projections.csv",
        "Oil price projections in 2023 USD",
        STAGE_3_DATA / "oil_and_gas",
    )


if __name__ == "__main__":
    main()
