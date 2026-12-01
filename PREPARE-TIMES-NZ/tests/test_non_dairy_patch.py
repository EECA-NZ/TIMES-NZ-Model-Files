"""Unit tests for the Non-Dairy patch builder, using fake data."""

import pandas as pd
import pytest

from prepare_times_nz.stage_2.ag_forest_fish.non_dairy_patch import (
    build_non_dairy_patch,
    irrigation_shares,
    sector_shares,
)

YEAR = 2023
LABELS = {
    "EEUDSector": "Non-Dairy Agriculture",
    **{
        c: "x"
        for c in [
            "SectorGroup",
            "FuelGroup",
            "TechnologyGroup",
            "Technology",
            "EnduseGroup",
            "EndUse",
            "Transport",
        ]
    },
}


def _patch_rows():
    """Diesel mobile split bottom_up; electricity irrigation split by area."""
    rows = [
        ("Horticulture (Outdoor)", "Diesel", "Motive Power, Mobile", "bottom_up"),
        ("Livestock Farming", "Diesel", "Motive Power, Mobile", "bottom_up"),
        ("Other Agriculture", "Diesel", "Process Heat", "none"),
        ("Horticulture (Outdoor)", "Electricity", "Pumping", "irrigation_area"),
        ("Livestock Farming", "Electricity", "Pumping", "irrigation_area"),
        ("Other Agriculture", "Petrol", "Motive Power, Stationary", "none"),
    ]
    return pd.DataFrame(
        [
            {**LABELS, "Sector": s, "Fuel": f, "EEUDEndUses": e, "SplitMethod": m}
            for s, f, e, m in rows
        ]
    )


def _eeud(extra=()):
    rows = [
        ("Non-Dairy Agriculture", "Diesel", "Motive Power, Mobile", 8.0),
        ("Non-Dairy Agriculture", "Diesel", "Process Heat", 2.0),
        ("Non-Dairy Agriculture", "Electricity", "Pumping", 1.0),
        ("Non-Dairy Agriculture", "Petrol", "Motive Power, Stationary", 0.5),
        ("Dairy Cattle Farming", "Diesel", "Motive Power, Mobile", 3.0),
        ("Dairy Cattle Farming", "Electricity", "Pumping", 1.0),
        *extra,
    ]
    df = pd.DataFrame(rows, columns=["Sector", "Fuel", "EndUse", "Value"])
    df["Year"] = YEAR
    df["SectorANZSIC"] = "A01"
    return df


def _mbie(diesel=10.0, electricity=1.5):
    rows = [
        ("Agriculture", "Diesel", diesel),
        ("Agriculture", "Electricity", electricity),
    ]
    df = pd.DataFrame(rows, columns=["Entry", "Fuel", "Value"])
    df["Year"] = YEAR
    df["Unit"] = "Gross PJ"
    return df


ESTIMATES = pd.DataFrame(
    {
        "Fuel": ["Diesel", "Electricity"],
        "Horticulture": [1.0, 1.0],
        "Livestock": [3.0, 1.0],
    }
)
AREAS = pd.DataFrame(
    {
        "Region": ["A", "B"],
        "Area_ha": [100, 100],
        "Dairy": [0.5, 0.5],
        "Sheep and Beef": [0.25, 0.25],
        "Fruit": [0.25, 0.25],
    }
)


def _build(eeud=None, mbie=None):
    return build_non_dairy_patch(
        _eeud() if eeud is None else eeud,
        _mbie() if mbie is None else mbie,
        _patch_rows(),
        sector_shares(ESTIMATES, AREAS),
        YEAR,
    )


def _value(out, sector, fuel):
    """Total patch value for one sector and fuel."""
    return out.loc[(out["Sector"] == sector) & (out["Fuel"] == fuel), "Value"].sum()


def test_irrigation_shares_use_non_dairy_area_only():
    """Irrigation shares use non dairy area only."""
    assert irrigation_shares(AREAS) == {"Livestock": 0.5, "Horticulture": 0.5}


def test_reconciled_fuels_sum_to_mbie_minus_other_sectors():
    """Reconciled fuels sum to mbie minus other sectors."""
    out = _build()
    # Diesel: MBIE 10 - Dairy 3 = 7, split 8:2 EEUD end uses, then 1:3 bottom-up
    assert out.groupby("Fuel")["Value"].sum()["Diesel"] == pytest.approx(7.0)
    assert _value(out, "Other Agriculture", "Diesel") == pytest.approx(1.4)
    assert _value(out, "Livestock Farming", "Diesel") == pytest.approx(4.2)
    # Electricity: MBIE 1.5 - Dairy 1 = 0.5, split 50/50 by irrigated area
    assert _value(out, "Livestock Farming", "Electricity") == pytest.approx(0.25)


def test_unreconciled_fuel_is_taken_directly_from_eeud():
    """Unreconciled fuel is taken directly from eeud."""
    assert _value(_build(), "Other Agriculture", "Petrol") == pytest.approx(0.5)


def test_new_eeud_values_flow_through():
    """New eeud values flow through."""
    eeud = _eeud()
    eeud.loc[eeud["Fuel"] == "Petrol", "Value"] = 0.1
    assert _value(_build(eeud=eeud), "Other Agriculture", "Petrol") == pytest.approx(
        0.1
    )


def test_unlisted_eeud_end_use_raises():
    """Unlisted eeud end use raises."""
    eeud = _eeud([("Non-Dairy Agriculture", "Petrol", "Unmapped", 0.2)])
    with pytest.raises(ValueError, match="missing from patch rows"):
        _build(eeud=eeud)


def test_unlisted_eeud_fuel_group_raises():
    """Unlisted eeud fuel group raises."""
    eeud = _eeud([("Non-Dairy Agriculture", "LPG", "Process Heat", 0.2)])
    with pytest.raises(ValueError, match="groups missing from patch rows"):
        _build(eeud=eeud)


def test_other_sectors_may_have_unpatched_fuels():
    """Fishing/Forestry patch rows cover only some fuels, so they are not checked."""
    eeud = _eeud([("Forestry and Logging", "Diesel", "Process Heat", 0.2)])
    assert not _build(eeud=eeud).empty


def test_mbie_below_other_sectors_raises():
    """Mbie below other sectors raises."""
    with pytest.raises(ValueError, match="smaller than other EEUD sectors"):
        _build(mbie=_mbie(diesel=2.0))
