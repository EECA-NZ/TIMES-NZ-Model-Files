import pandas as pd
import pytest

from prepare_times_nz.stage_3.oil_price_projections import prepare_oil_price_projections
from prepare_times_nz.stage_4.baseyear.oil_and_gas import (
    get_imported_fuel_costs,
    select_baseline_crude_prices,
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


def test_baseline_uses_all_projection_years_from_the_selected_source_and_scenario():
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
    crude = select_baseline_crude_prices(weo, "Outlook A", "Selected")
    assert list(zip(crude["Year"], crude["Price"])) == [
        (2023, 80),
        (2035, 75),
        (2040, 70),
        (2060, 65),
    ]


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
        select_baseline_crude_prices(weo, "Outlook A", "STEPS")


@pytest.fixture
def import_inputs():
    crude = pd.DataFrame({"Year": [2030, 2040], "Price": [50, 70], "Unit": "USD/bbl"})
    prices = pd.DataFrame(
        {
            "Fuel": ["LPG", "Natural Gas"],
            "Unit": "NZD/GJ",
            "Year": 2030,
            "Value": [35, 9],
        }
    )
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
    assumptions = {
        "conversion": {"usd_to_nzd": 2, "litres_per_barrel": 100},
        "landed_margin_usd_per_barrel": {
            "Petrol": 10,
            "Diesel": 30,
            "Aviation Fuel": 20,
            "Fuel Oil": 0,
        },
    }
    return crude, prices, fuels, properties, assumptions


def test_import_costs_follow_crude_with_fuel_specific_margins_and_conversion(
    import_inputs,
):
    costs = get_imported_fuel_costs(*import_inputs)
    assert costs.set_index(["TechName", "Comm-Out", "Year"])["Cost"].to_dict() == {
        ("IMPPET", "PET", 2030): 60,
        ("IMPPET", "PET", 2040): 80,
        ("IMPDSL", "DSL", 2030): 40,
        ("IMPDSL", "DSL", 2040): 50,
        ("IMPJET", "JET", 2030): 70,
        ("IMPJET", "JET", 2040): 90,
        ("IMPFOL", "FOL", 2030): 50,
        ("IMPFOL", "FOL", 2040): 70,
        ("IMPLPG", "LPG", 2030): 35,
    }


def test_duplicate_crude_years_are_rejected(import_inputs):
    crude, *inputs = import_inputs
    with pytest.raises(ValueError, match="one finite crude price"):
        get_imported_fuel_costs(pd.concat([crude, crude]), *inputs)


def test_missing_product_properties_are_rejected(import_inputs):
    crude, prices, fuels, properties, assumptions = import_inputs
    with pytest.raises(ValueError, match="positive fuel energy content"):
        get_imported_fuel_costs(crude, prices, fuels, properties.iloc[1:], assumptions)
