"""
This module transforms our processed oil and gas data into three outputs:

1) deliverability forecasts (multiple versions)
2) natural gas fugitive emissions and costs (these are applied to the field processes)
3) imported fuel cost assumptions, incl usd/bbl - NZD/GJ conversions

"""

import numpy as np
import pandas as pd

# identify field name mapped to TIMES
FIELD_MAPPING = {"Kapuni": "MINNGA-KAP"}

# Functions ----------------------------------------------------------------------


def aggregate_fields(df, field_mapping, default="MINNGA-OTH"):
    """
    The input dataframe fields are aggregated for TIMES
    It's either Kapuni, or everyone else
    We then aggregate values together
    """

    df["TechName"] = df["Field"].map(field_mapping).fillna(default)
    cols = [col for col in df.columns if col not in ["Value", "Field"]]
    df = df.groupby(cols)["Value"].sum().reset_index()

    return df


def get_veda_deliverability(df, resource_types):
    """aggregates total deliverability as needed based on the resource types
    Then reshapes to Veda taggable table"""

    # take the resource options you want
    df = df[df["ResourceType"].isin(resource_types)]
    # add together per field/year as needed
    df = df.groupby(["TechName", "Year"])["Value"].sum().reset_index()

    # reshape
    df["Attribute"] = "ACT_BND"
    df = df.rename(columns={"Value": "NI"})
    # df["Region"] = "NI"

    return df


def get_natural_gas_price_forecasts(prices, fuel_codes):
    """Filter the commodity price assumptions for NGA.
    Reshape for Veda
    NOTE: doesn't distinguish by field - we cross join these to all our fields
    """
    df = prices.merge(fuel_codes, on="Fuel", how="left")
    df = df[df["Fuel_TIMES"] == "NGA"]
    # ALERT: INPUTS ARE NZD/GJ ALREADY

    df = df[["Year", "Value"]]

    df["Year"] = "Cost~" + df["Year"].astype(str)

    df = df.pivot_table(index=None, columns="Year", values="Value")

    return df


def get_natural_gas_fugitive_emissions(emissions):
    """Aggregate emissions factors by TIMES field and reshape for Veda."""
    df = emissions.groupby(["TIMES_Field"])["Emissions_Factor"].sum().reset_index()
    df = df.rename(
        columns={"TIMES_Field": "TechName", "Emissions_Factor": "ENV_ACT~GASCO2~NI"}
    )
    return df


def get_nga_paramaters(prices, fuel_codes, emissions):
    """Combines the costs and emissions data for a single table
    Uses the field codes listed in the emissions file
    and attaches costs to all of these
    Ensures output commodity is declared"""
    costs = get_natural_gas_price_forecasts(prices, fuel_codes)
    efs = get_natural_gas_fugitive_emissions(emissions)

    df = efs.merge(costs, how="cross")
    df["Comm-OUT"] = "NGA"

    # ensure the outputs include
    return df


def select_historical_crude_prices(projections, sources_by_year):
    """Select one historical crude price per configured observation year."""
    if "2023" not in sources_by_year:
        raise ValueError("Configure a historical crude price source for 2023")

    historical = projections.loc[projections["Scenario"].eq("Historical")]
    prices = []
    for year, source in sources_by_year.items():
        crude = historical.loc[
            historical["Year"].eq(int(year)) & historical["Source"].eq(source)
        ]
        if len(crude) != 1 or not crude["PriceBaseYear"].eq(2023).all():
            raise ValueError(
                f"Expected one historical price for {year} in 2023 USD from {source}"
            )
        prices.append(crude)
    return pd.concat(prices, ignore_index=True)


def select_crude_prices(projections, source, scenario, last_historical_year):
    """Select one future crude path without overlapping the historical prices."""
    crude = projections.loc[
        projections["Source"].eq(source) & projections["Scenario"].eq(scenario)
    ]
    if crude.empty or not crude["PriceBaseYear"].eq(2023).all():
        raise ValueError(f"Expected {scenario} prices in 2023 USD from {source}")
    if scenario == "Historical" or not crude["Year"].gt(last_historical_year).all():
        raise ValueError(
            f"Expected {scenario} forecast prices after {last_historical_year}"
        )
    return crude


def get_forecast_landed_margins(landed, historical_crude, conversion):
    """Derive petrol and diesel uplifts from the latest common historical year."""
    common = landed.pivot(index="Year", columns="Fuel", values="Value").join(
        historical_crude.set_index("Year")["Price"], how="inner"
    )
    common = common[["Petrol", "Diesel", "Price"]].dropna()
    if common.empty:
        raise ValueError(
            "No common historical year for MBIE petrol, diesel and WEO crude"
        )
    latest = common.loc[common.index.max()]
    landed_usd_per_barrel = (
        latest[["Petrol", "Diesel"]]
        * conversion["litres_per_barrel"]
        / conversion["usd_to_nzd"]
    )
    return (landed_usd_per_barrel - latest["Price"]).to_dict()


def get_crude_product_costs(crude, fuel_codes, properties, conversion, margins):
    """Apply landed margins to one crude path and return import costs in NZD/GJ."""
    crude = crude[["Year", "Price", "Unit"]].copy()
    crude["Year"] = pd.to_numeric(crude["Year"])
    crude["Price"] = pd.to_numeric(crude["Price"])
    if (
        crude.empty
        or not crude["Unit"].eq("USD/bbl").all()
        or not crude["Year"].mod(1).eq(0).all()
        or crude["Year"].duplicated().any()
        or not np.isfinite(crude["Price"]).all()
    ):
        raise ValueError("Expected one finite crude price in USD/bbl per year")

    margins = pd.Series(margins, dtype=float)
    exchange_rate = conversion["usd_to_nzd"]
    litres_per_barrel = conversion["litres_per_barrel"]
    if not (
        np.isfinite(exchange_rate)
        and exchange_rate > 0
        and np.isfinite(litres_per_barrel)
        and litres_per_barrel > 0
    ):
        raise ValueError("Expected positive exchange rate and litres per barrel")
    oil = (
        margins.rename_axis("Fuel").reset_index(name="Margin").merge(crude, how="cross")
    )
    oil["Value"] = (oil["Price"] + oil["Margin"]) * exchange_rate / litres_per_barrel
    return get_landed_product_costs(
        oil[["Fuel", "Year", "Value"]].assign(Unit="NZD/L", PriceBaseYear=2023),
        fuel_codes,
        properties,
    )


def get_landed_product_costs(landed, fuel_codes, properties):
    """Convert landed product prices in 2023 NZD/L to VEDA import costs in NZD/GJ."""
    if (
        landed.empty
        or not landed["Unit"].eq("NZD/L").all()
        or not landed["PriceBaseYear"].eq(2023).all()
        or not np.isfinite(landed["Value"]).all()
        or landed.duplicated(["Fuel", "Year"]).any()
    ):
        raise ValueError(
            "Expected one finite landed cost in 2023 NZD/L per fuel and year"
        )
    oil = landed.merge(
        fuel_codes[["Fuel", "Fuel_TIMES"]], on="Fuel", how="left", validate="m:1"
    )
    if not oil["Fuel_TIMES"].isin(["PET", "DSL", "JET", "FOL"]).all():
        raise ValueError("Unmapped oil product in landed costs")
    oil = oil.merge(
        properties[["Fuel_TIMES", "density_kgpl", "ncv_mjpkg"]],
        on="Fuel_TIMES",
        how="left",
        validate="m:1",
    )
    mj_per_litre = oil["density_kgpl"] * oil["ncv_mjpkg"]
    if not (np.isfinite(mj_per_litre) & mj_per_litre.gt(0)).all():
        raise ValueError("Expected positive fuel energy content")
    oil["Cost"] = oil["Value"] * (1000 / mj_per_litre)
    oil["TechName"] = "IMP" + oil["Fuel_TIMES"]
    oil["Comm-Out"] = oil["Fuel_TIMES"]
    columns = ["TechName", "Comm-Out", "Year", "Cost"]
    return oil.sort_values(["Fuel", "Year"])[columns].reset_index(drop=True)


def get_lpg_import_costs(prices):
    """Read direct LPG import prices, independent of the crude price path."""
    lpg = prices.loc[prices["Fuel"].eq("LPG"), ["Unit", "Year", "Value"]].copy()
    lpg["Year"] = pd.to_numeric(lpg["Year"])
    lpg["Value"] = pd.to_numeric(lpg["Value"])
    if (
        2023 not in set(lpg["Year"])
        or not lpg["Year"].mod(1).eq(0).all()
        or not lpg["Unit"].eq("NZD/GJ").all()
        or lpg["Year"].duplicated().any()
        or not np.isfinite(lpg["Value"]).all()
    ):
        raise ValueError("Expected unique LPG prices in NZD/GJ including 2023")
    lpg = lpg.rename(columns={"Value": "Cost"}).assign(
        TechName="IMPLPG", **{"Comm-Out": "LPG"}
    )
    return lpg[["TechName", "Comm-Out", "Year", "Cost"]].reset_index(drop=True)


def format_import_price_scenario(costs):
    """Format future import COST rows for insertion into the existing processes."""
    future = costs.loc[costs["Year"].gt(2023), ["TechName", "Year", "Cost"]].rename(
        columns={"TechName": "Pset_PN", "Cost": "AllRegions"}
    )
    if future.empty:
        raise ValueError("Expected import costs after 2023 for the scenario table")
    return future.assign(Attribute="COST")[
        ["Attribute", "Pset_PN", "Year", "AllRegions"]
    ]
