"""Prepare VEDA oil product import price scenarios."""

import tomllib

import pandas as pd

from prepare_times_nz.stage_4.baseyear import oil_and_gas
from prepare_times_nz.utilities.data_in_out import _save_data
from prepare_times_nz.utilities.filepaths import (
    ASSUMPTIONS,
    CONCORDANCES,
    STAGE_1_DATA,
    STAGE_3_DATA,
    STAGE_4_DATA,
)

INPUT_DIR = ASSUMPTIONS / "oil_and_gas"


def write_lpg_scenario(output):
    """Write the independent future LPG prices."""
    prices = pd.read_csv(INPUT_DIR / "commodity_prices.csv")
    lpg = oil_and_gas.get_lpg_import_costs(prices)
    future_lpg = oil_and_gas.format_import_price_scenario(lpg)
    _save_data(future_lpg, "lpg_import_costs.csv", "Oil & Gas for Veda", output)


def main():
    """
    Write future LPG costs and one import-cost table per configured crude path.
    Note: parameters are in the oil_price_assumptions.toml file - change those there
    """
    output = STAGE_4_DATA / "scen_oil_prices"
    fuel_codes = pd.read_csv(CONCORDANCES / "oil_and_gas/fuel_codes.csv")
    projections = pd.read_csv(STAGE_3_DATA / "oil_and_gas/oil_price_projections.csv")
    landed = pd.read_csv(STAGE_1_DATA / "mbie/landed_fuel_costs.csv")
    properties = pd.read_csv(INPUT_DIR / "fuel_properties.csv")
    with (INPUT_DIR / "oil_price_assumptions.toml").open("rb") as file:
        assumptions = tomllib.load(file)

    historical = oil_and_gas.select_historical_crude_prices(
        projections, assumptions["historical"]
    )
    conversion = assumptions["conversion"]
    margins = assumptions["landed_margin_usd_per_barrel"] | (
        oil_and_gas.get_forecast_landed_margins(landed, historical, conversion)
    )
    last_historical_year = max(historical["Year"].max(), landed["Year"].max())
    for name, path in assumptions["scenarios"].items():
        crude = oil_and_gas.select_crude_prices(
            projections, path["source"], path["scenario"], last_historical_year
        )
        costs = oil_and_gas.get_crude_product_costs(
            crude, fuel_codes, properties, conversion, margins
        )
        _save_data(
            oil_and_gas.format_import_price_scenario(costs),
            f"oil_price_{name}.csv",
            "Oil & Gas for Veda",
            output,
        )
    write_lpg_scenario(output)


if __name__ == "__main__":
    main()
