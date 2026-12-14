"""Combine published crude price points without changing their currency basis."""

import numpy as np
import pandas as pd


def combine_oil_price_projections(extracts):
    """Keep one price per source, scenario and year, with source metadata."""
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
    return prices
