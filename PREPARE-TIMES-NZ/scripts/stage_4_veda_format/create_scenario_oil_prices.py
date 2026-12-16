"""Prepare VEDA oil product import price scenarios."""

import tomllib

import pandas as pd

from prepare_times_nz.stage_4.baseyear import oil_and_gas
from prepare_times_nz.utilities.data_in_out import _save_data
from prepare_times_nz.utilities.filepaths import (
    ASSUMPTIONS,
    CONCORDANCES,
    STAGE_3_DATA,
    STAGE_4_DATA,
)


def main():
    """
    Write future LPG costs and one import-cost table per configured crude path.
    Note: parameters are in the oil_price_assumptions.toml file - change those there
    """
    inputs = ASSUMPTIONS / "oil_and_gas"
    output = STAGE_4_DATA / "scen_oil_prices"
    prices = pd.read_csv(inputs / "commodity_prices.csv")
    fuel_codes = pd.read_csv(CONCORDANCES / "oil_and_gas/fuel_codes.csv")
    projections = pd.read_csv(STAGE_3_DATA / "oil_and_gas/oil_price_projections.csv")
    properties = pd.read_csv(inputs / "fuel_properties.csv")
    with (inputs / "oil_price_assumptions.toml").open("rb") as file:
        assumptions = tomllib.load(file)

    lpg = oil_and_gas.get_lpg_import_costs(prices)
    future_lpg = oil_and_gas.format_import_price_scenario(lpg)
    _save_data(future_lpg, "lpg_import_costs.csv", "Oil & Gas for Veda", output)

    last_historical_year = max(map(int, assumptions["historical"]))
    for name, path in assumptions["scenarios"].items():
        crude = oil_and_gas.select_crude_prices(
            projections, path["source"], path["scenario"], last_historical_year
        )
        costs = oil_and_gas.get_crude_product_costs(
            crude, fuel_codes, properties, assumptions
        )
        _save_data(
            oil_and_gas.format_import_price_scenario(costs),
            f"oil_price_{name}.csv",
            "Oil & Gas for Veda",
            output,
        )


if __name__ == "__main__":
    main()
