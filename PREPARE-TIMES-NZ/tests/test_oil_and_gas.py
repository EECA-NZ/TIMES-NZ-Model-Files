import pandas as pd
import pytest

from prepare_times_nz.stage_3.oil_price_projections import prepare_oil_price_projections
from prepare_times_nz.stage_4.baseyear.oil_and_gas import (
    format_import_price_scenario,
    get_crude_product_costs,
    get_forecast_landed_margins,
    get_landed_product_costs,
    get_lpg_import_costs,
    select_crude_prices,
    select_historical_crude_prices,
)


def test_preparing_extracts_rebases_by_currency_year_not_observation_year():
    older = pd.DataFrame(
        {
            "Source": ["Outlook A", "Outlook A"],
            "Scenario": ["Historical", "STEPS"],
            "Year": [2023, 2050],
            "Price": [80, 75],
            "Unit": "USD/bbl",
            "PriceBaseYear": 2023,
        }
    )
    newer = older.iloc[[1]].assign(Source="Outlook B", PriceBaseYear=2024, Price=100)
    index = pd.DataFrame({"Year": [2023, 2024], "GDP_Deflator": [100.0, 125.0]})
    combined = prepare_oil_price_projections([older, newer], index)
    expected = pd.concat([older, newer], ignore_index=True).assign(
        Price=[80.0, 75.0, 80.0], PriceBaseYear=2023
    )
    pd.testing.assert_frame_equal(combined, expected)
    with pytest.raises(ValueError, match="Duplicate crude price"):
        prepare_oil_price_projections([older, older], index)


def test_historical_crude_uses_the_configured_source_for_each_year():
    weo = pd.DataFrame(
        {
            "Source": ["Outlook A", "Outlook B", "Outlook A", "Outlook B", "Outlook C"],
            "Year": [2023, 2024, 2024, 2024, 2025],
            "Scenario": [
                "Historical",
                "Historical",
                "Historical",
                "STEPS",
                "Historical",
            ],
            "Price": [80, 77, 79, 75, 68],
            "PriceBaseYear": 2023,
        }
    )
    sources = {"2023": "Outlook A", "2024": "Outlook B", "2025": "Outlook C"}
    historical = select_historical_crude_prices(weo, sources)
    assert historical.set_index("Year")["Price"].to_dict() == {
        2023: 80,
        2024: 77,
        2025: 68,
    }

    for invalid in (
        weo.drop(index=1),
        pd.concat([weo, weo.iloc[[1]]]),
        weo.assign(PriceBaseYear=weo["Year"]),
    ):
        with pytest.raises(ValueError, match="2024 in 2023 USD from Outlook B"):
            select_historical_crude_prices(invalid, sources)


def test_future_crude_selects_only_the_requested_path():
    weo = pd.DataFrame(
        {
            "Source": ["Outlook A"] * 5 + ["Outlook B"],
            "Year": [2023, 2035, 2040, 2060, 2060, 2060],
            "Scenario": [
                "Historical",
                "Selected",
                "Selected",
                "Selected",
                "NZE",
                "Selected",
            ],
            "Price": [80, 75, 70, 65, 20, 90],
            "PriceBaseYear": 2023,
        }
    )
    crude = select_crude_prices(weo, "Outlook A", "Selected", 2025)
    assert list(zip(crude["Year"], crude["Price"])) == [
        (2035, 75),
        (2040, 70),
        (2060, 65),
    ]
    assert select_crude_prices(weo, "Outlook B", "Selected", 2025)[
        "Price"
    ].tolist() == [90]
    with pytest.raises(ValueError, match="forecast prices after 2035"):
        select_crude_prices(weo, "Outlook A", "Selected", 2035)


def test_baseline_rejects_prices_in_another_currency_year():
    weo = pd.DataFrame(
        {
            "Source": "Outlook A",
            "Year": [2023, 2030, 2050],
            "Scenario": ["Historical", "STEPS", "STEPS"],
            "Price": [80, 75, 65],
            "PriceBaseYear": 2024,
        }
    )
    with pytest.raises(ValueError, match="2023 USD"):
        select_crude_prices(weo, "Outlook A", "STEPS", 2025)


@pytest.fixture
def import_inputs():
    crude = pd.DataFrame({"Year": [2030, 2040], "Price": [50, 70], "Unit": "USD/bbl"})
    fuels = pd.DataFrame(
        {
            "Fuel": ["Petrol", "Diesel", "Aviation Fuel", "Fuel Oil"],
            "Fuel_TIMES": ["PET", "DSL", "JET", "FOL"],
        }
    )
    properties = pd.DataFrame(
        {
            "Fuel_TIMES": fuels["Fuel_TIMES"],
            "density_kgpl": 1.0,
            "ncv_mjpkg": [20, 40, 20, 20],
        }
    )
    conversion = {"usd_to_nzd": 2, "litres_per_barrel": 100}
    margins = {"Petrol": 10, "Diesel": 30, "Aviation Fuel": 20, "Fuel Oil": 0}
    return crude, fuels, properties, conversion, margins


def test_mbie_history_is_direct_and_forecast_uses_latest_common_year(import_inputs):
    crude, fuels, properties, conversion, _ = import_inputs
    landed = pd.DataFrame(
        {
            "Fuel": ["Petrol", "Diesel"] * 3,
            "Year": [2023, 2023, 2024, 2024, 2025, 2025],
            "Value": [1.8, 2.0, 1.4, 1.8, 1.0, 1.1],
            "Unit": "NZD/L",
            "PriceBaseYear": 2023,
        }
    )
    history = get_landed_product_costs(landed, fuels, properties)
    assert history.set_index(["TechName", "Year"]).loc[
        ("IMPDSL", 2025), "Cost"
    ] == pytest.approx(27.5)

    historical_crude = pd.DataFrame({"Year": [2024, 2023, 2026], "Price": [60, 75, 50]})
    margins = get_forecast_landed_margins(landed, historical_crude, conversion)
    assert margins == pytest.approx({"Petrol": 10, "Diesel": 30})
    forecast = get_crude_product_costs(crude, fuels, properties, conversion, margins)
    assert forecast.set_index(["TechName", "Year"]).loc[
        ("IMPDSL", 2030), "Cost"
    ] == pytest.approx(40)
    with pytest.raises(ValueError, match="No common historical year"):
        get_forecast_landed_margins(landed, historical_crude.iloc[[2]], conversion)


def test_import_costs_follow_crude_with_fuel_specific_margins_and_conversion(
    import_inputs,
):
    costs = get_crude_product_costs(*import_inputs)
    assert costs.set_index(["TechName", "Comm-Out", "Year"])["Cost"].to_dict() == {
        ("IMPPET", "PET", 2030): 60,
        ("IMPPET", "PET", 2040): 80,
        ("IMPDSL", "DSL", 2030): 40,
        ("IMPDSL", "DSL", 2040): 50,
        ("IMPJET", "JET", 2030): 70,
        ("IMPJET", "JET", 2040): 90,
        ("IMPFOL", "FOL", 2030): 50,
        ("IMPFOL", "FOL", 2040): 70,
    }


def test_future_lpg_costs_are_separate_from_historical_and_natural_gas():
    prices = pd.DataFrame(
        {
            "Fuel": ["LPG", "LPG", "Natural Gas"],
            "Unit": "NZD/GJ",
            "Year": [2023, 2030, 2030],
            "Value": [40, 35, 9],
        }
    )
    lpg = get_lpg_import_costs(prices)
    assert lpg.loc[lpg["Year"].eq(2023), "Cost"].item() == 40
    assert format_import_price_scenario(lpg).to_dict("records") == [
        {"Attribute": "COST", "Pset_PN": "IMPLPG", "Year": 2030, "AllRegions": 35}
    ]
    with pytest.raises(ValueError, match="costs after 2023"):
        format_import_price_scenario(lpg.loc[lpg["Year"].eq(2023)])


def test_duplicate_crude_years_are_rejected(import_inputs):
    crude, *inputs = import_inputs
    with pytest.raises(ValueError, match="one finite crude price"):
        get_crude_product_costs(pd.concat([crude, crude]), *inputs)


def test_missing_product_properties_are_rejected(import_inputs):
    crude, fuels, properties, conversion, margins = import_inputs
    with pytest.raises(ValueError, match="positive fuel energy content"):
        get_crude_product_costs(crude, fuels, properties.iloc[1:], conversion, margins)
