import pandas as pd
import pytest

from prepare_times_nz.stage_4.baseyear.oil_and_gas import (
    get_imported_fuel_costs,
    select_baseline_crude_prices,
)


def test_baseline_selects_only_the_existing_price_years_and_scenarios():
    weo = pd.DataFrame(
        {
            "Year": [2023, 2030, 2040, 2050, 2050],
            "Scenario": ["Historical", "STEPS", "STEPS", "STEPS", "NZE"],
            "Price": [80, 75, 70, 65, 20],
            "PriceBaseYear": 2023,
        }
    )
    crude = select_baseline_crude_prices(weo)
    assert list(zip(crude["Year"], crude["Price"])) == [
        (2023, 80),
        (2030, 75),
        (2050, 65),
    ]


def test_baseline_rejects_prices_in_another_currency_year():
    weo = pd.DataFrame(
        {
            "Year": [2023, 2030, 2050],
            "Scenario": ["Historical", "STEPS", "STEPS"],
            "Price": [80, 75, 65],
            "PriceBaseYear": 2024,
        }
    )
    with pytest.raises(ValueError, match="2023 USD"):
        select_baseline_crude_prices(weo)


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
