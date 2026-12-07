"""Charging shapes conserve energy and only permit bounded shifts to night."""

import numpy as np
import pandas as pd
import pytest

from prepare_times_nz.stage_2.load_curves.transport_curves import (
    prepare_transport_curves,
)
from prepare_times_nz.stage_4.transport_charging import (
    build_charging_tables,
    route_transport_charging,
)


@pytest.fixture
def inputs():
    hours = {
        hour: "P" if hour == 18 else "D" if 7 <= hour < 18 else "N"
        for hour in range(24)
    }
    rows = [
        (season, day, hour)
        for season in ["Summer", "Autumn", "Winter", "Spring"]
        for day in ["WD", "WE"]
        for hour in range(24)
    ]
    rbs = pd.DataFrame(rows, columns=["Season", "DayType", "Hour"])
    rbs = rbs.assign(Region="NZ", Year=2023, EndUseCategory="Transport", Power=1.0)
    yrfr = pd.DataFrame(
        [
            (f"{season}-{day}-{tod}", count / (8 * 24))
            for season in ["SUM", "FAL", "WIN", "SPR"]
            for day in ["WK", "WE"]
            for tod, count in [("D", 11), ("N", 12), ("P", 1)]
        ],
        columns=["TimeSlice", "YRFR"],
    )
    assumptions = pd.DataFrame(
        {
            "ChargingGroup": ["LPV", "Freight", "Bus"],
            "FlatShare": [0, 0.5, 1],
            "BaselineNightShift": [0.5, 0.25, 0.25],
            "AdditionalNightShift": [0.2, 0.1, 0.1],
        }
    )
    return rbs, yrfr, assumptions, hours


def prepare(inputs):
    rbs, yrfr, assumptions, hours = inputs
    return prepare_transport_curves(rbs, yrfr, assumptions, 2023, hours)


def test_flat_profile_shifts_energy_to_night_with_bounded_extra_flex(inputs):
    curves = prepare(inputs)
    assert np.allclose(curves.groupby("ChargingGroup").LoadCurve.sum(), 1)
    assert np.allclose(
        curves.groupby(["ChargingGroup", "Parent"]).LoadCurve.sum(), 1 / 8
    )
    lpv = curves[curves.ChargingGroup.eq("LPV")].set_index("TimeSlice")
    assert lpv.loc["SUM-WK-N", "LoadCurve"] == pytest.approx(0.75 / 8)
    assert lpv.loc["SUM-WK-P", "LoadCurve"] == pytest.approx(0.5 / (8 * 24))
    offnight = ~lpv.index.str.endswith("-N")
    assert np.allclose(lpv.loc[offnight, "Lower"], lpv.loc[offnight, "LoadCurve"] * 0.8)
    assert np.allclose(lpv.loc[offnight, "Upper"], lpv.loc[offnight, "LoadCurve"])
    assert lpv.loc["SUM-WK-N", "Upper"] == pytest.approx(0.8 / 8)


def test_rbs_shape_is_retained_but_freight_and_bus_blend_toward_flat(inputs):
    rbs, yrfr, assumptions, hours = inputs
    rbs.loc[rbs.Hour.eq(0), "Power"] = 25
    assumptions[["BaselineNightShift", "AdditionalNightShift"]] = 0
    curves = prepare(inputs)
    night = curves[curves.TimeSlice.eq("SUM-WK-N")].set_index("ChargingGroup").LoadCurve
    assert night["LPV"] > night["Freight"] > night["Bus"]
    assert night["Freight"] == pytest.approx((night["LPV"] + night["Bus"]) / 2)


@pytest.mark.parametrize(
    "problem", ["missing", "duplicate", "negative", "zero", "assumption"]
)
def test_invalid_source_or_assumptions_fail(inputs, problem):
    rbs, yrfr, assumptions, hours = inputs
    if problem == "missing":
        rbs = rbs.iloc[1:]
    elif problem == "duplicate":
        rbs = pd.concat([rbs, rbs.iloc[:1]])
    elif problem == "negative":
        rbs.loc[0, "Power"] = -1
    elif problem == "zero":
        rbs["Power"] = 0
    else:
        assumptions.loc[0, "AdditionalNightShift"] = 1.1
    with pytest.raises(ValueError):
        prepare_transport_curves(rbs, yrfr, assumptions, 2023, hours)


def test_model_bounds_preserve_base_year_and_parent_totals(inputs):
    curves = prepare(inputs)
    tables = build_charging_tables(curves, inputs[1], 2023)
    bounds = tables["charging_bounds.csv"]
    assert bounds.NI.equals(bounds.SI)
    base = bounds[bounds.Year.eq(2023)]
    base = base[~base.TimeSlice.str.endswith("-")]
    assert set(base.LimType) == {
        "LO",
        "UP",
    }  # No lingering fixed leaf bounds after 2023.
    assert np.allclose(base.groupby(["Pset_PN", "LimType"]).NI.sum(), 1)
    future = bounds[bounds.Year.eq(2024)]
    parents = future[future.LimType.eq("FX")]
    assert len(parents) == 3 * 8
    assert np.allclose(parents.groupby("Pset_PN").NI.sum(), 1)
    assert parents.TimeSlice.str.endswith("-").all()
    assert set(tables["charging_commodities.csv"].CTSLvl) == {"ANNUAL"}
    assert set(tables["charging_processes.csv"].TsLvl) == {"DAYNITE"}


def test_only_road_electricity_is_routed_through_charging():
    parameters = pd.DataFrame(
        {
            "Comm-In": ["TRAELC", "TRAPET", "TRAELC", "TRAELC", "TRAELC"],
            "Comm-Out": ["T_P_Car", "T_P_Car", "T_F_HTrk", "T_P_Rail", "T_P_Bus"],
            "EFF": [1, 2, 3, 4, 5],
        }
    )
    result = route_transport_charging(parameters)
    assert result["Comm-In"].tolist() == [
        "TRA_CHG_LPV",
        "TRAPET",
        "TRA_CHG_Freight",
        "TRAELC",
        "TRA_CHG_Bus",
    ]
    assert result.EFF.equals(parameters.EFF)
    assert parameters.loc[0, "Comm-In"] == "TRAELC"


def test_zero_bounds_are_exported_as_active_gams_bounds(inputs):
    inputs[2]["BaselineNightShift"] = 1
    curves = prepare(inputs)
    bounds = build_charging_tables(curves, inputs[1], 2023)["charging_bounds.csv"]
    future_day = bounds[bounds.Year.eq(2024) & bounds.TimeSlice.str.endswith("-D")]
    assert future_day.NI.eq("EPS").all()
