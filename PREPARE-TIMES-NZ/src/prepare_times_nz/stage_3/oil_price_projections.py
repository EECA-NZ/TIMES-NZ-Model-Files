"""Combine published crude price points in the model's 2023 dollar basis."""

import numpy as np
import pandas as pd

from prepare_times_nz.utilities.deflator import deflate_data


def prepare_oil_price_projections(extracts, index_data):
    """Keep one price in 2023 USD per source, scenario and observation year."""
    if not extracts or any(extract.empty for extract in extracts):
        raise ValueError("Expected non-empty crude oil price extracts")

    prices = pd.concat(extracts, ignore_index=True)
    key = ["Source", "Scenario", "Year"]
    for column in ["Year", "PriceBaseYear", "Price"]:
        prices[column] = pd.to_numeric(prices[column])
    if (
        prices[key].isna().any().any()
        or not prices["Unit"].eq("USD/bbl").all()
        or not prices[["Year", "PriceBaseYear"]].mod(1).eq(0).all().all()
        or not np.isfinite(prices["Price"]).all()
    ):
        raise ValueError(
            "Expected published crude prices in USD/bbl with source, scenario and years"
        )
    if prices.duplicated(key).any():
        raise ValueError("Duplicate crude price for a source, scenario and year")
    return deflate_data(
        prices, 2023, ["Price"], method="us_gdp_deflator", index_data=index_data
    )
