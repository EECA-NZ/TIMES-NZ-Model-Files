"""Prepare VEDA base-year primary supply inputs."""

import tomllib

import pandas as pd

from prepare_times_nz.stage_4.baseyear import oil_and_gas
from prepare_times_nz.stage_4.biofuels import main as biofuels_veda
from prepare_times_nz.stage_4.hydrogen_electrolysers import main as hydrogen_veda
from prepare_times_nz.utilities.data_in_out import _save_data
from prepare_times_nz.utilities.filepaths import (
    ASSUMPTIONS,
    CONCORDANCES,
    STAGE_1_DATA,
    STAGE_3_DATA,
    STAGE_4_DATA,
)

OUTPUT_LABEL = "Oil & Gas for Veda"


def gas_veda(inputs, output, prices, fuel_codes):
    """Write VEDA inputs for natural gas deliverability and production."""
    fields = pd.read_csv(STAGE_3_DATA / "oil_and_gas/domestic_gas_projections.csv")
    emissions = pd.read_csv(inputs / "fugitive_emission_factors.csv")
    fields = oil_and_gas.aggregate_fields(fields, oil_and_gas.FIELD_MAPPING)
    df_2p = oil_and_gas.get_veda_deliverability(fields, resource_types=["2P"])
    df_all = oil_and_gas.get_veda_deliverability(fields, resource_types=["2P", "2C"])
    gas_parameters = oil_and_gas.get_nga_paramaters(prices, fuel_codes, emissions)

    _save_data(df_2p, "deliverability_forecasts_2p.csv", OUTPUT_LABEL, output)
    _save_data(df_all, "deliverability_forecasts_2p_and_2c.csv", OUTPUT_LABEL, output)
    gas_parameters.to_csv(output / "natural_gas_production_parameters.csv", index=False)


def oil_veda(inputs, output, prices, fuel_codes):
    """Write fixed historical import costs shared by all scenarios."""
    projections = pd.read_csv(STAGE_3_DATA / "oil_and_gas/oil_price_projections.csv")
    landed = pd.read_csv(STAGE_1_DATA / "mbie/landed_fuel_costs.csv")
    properties = pd.read_csv(inputs / "fuel_properties.csv")
    with (inputs / "oil_price_assumptions.toml").open("rb") as file:
        assumptions = tomllib.load(file)

    historical = oil_and_gas.select_historical_crude_prices(
        projections, assumptions["historical"]
    )
    lpg = oil_and_gas.get_lpg_import_costs(prices)
    base_costs = pd.concat(
        [
            oil_and_gas.get_landed_product_costs(
                landed.loc[landed["Year"].ge(2023)], fuel_codes, properties
            ),
            oil_and_gas.get_crude_product_costs(
                historical,
                fuel_codes,
                properties,
                assumptions["conversion"],
                assumptions["landed_margin_usd_per_barrel"],
            ),
            lpg.loc[lpg["Year"].eq(2023)],
        ]
    )
    _save_data(base_costs, "imported_fuel_costs.csv", OUTPUT_LABEL, output)


def main():
    """Prepare VEDA inputs for primary fuel supply."""
    inputs = ASSUMPTIONS / "oil_and_gas"
    output = STAGE_4_DATA / "base_year_pri"
    prices = pd.read_csv(inputs / "commodity_prices.csv")
    fuel_codes = pd.read_csv(CONCORDANCES / "oil_and_gas/fuel_codes.csv")
    gas_veda(inputs, output, prices, fuel_codes)
    oil_veda(inputs, output, prices, fuel_codes)
    biofuels_veda()
    hydrogen_veda()


if __name__ == "__main__":
    main()
