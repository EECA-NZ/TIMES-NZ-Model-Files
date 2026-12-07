"""RBS home charging profiles with explicit assumptions for managed charging."""

import numpy as np
import pandas as pd


# pylint: disable=too-many-locals
def prepare_transport_curves(rbs, yrfr, assumptions, base_year, hour_map):
    """Return annual charging shares and bounds, retaining season/day totals."""
    # shortcut: shifts support D/N/P only, update when time-of-day categories change.
    if set(hour_map) != set(range(24)) or set(hour_map.values()) != {"D", "N", "P"}:
        raise ValueError("Charging requires all 24 hours mapped to day, night and peak")
    data = rbs.loc[
        (rbs["Region"] == "NZ")
        & (rbs["Year"] == base_year)
        & (rbs["EndUseCategory"] == "Transport")
    ].copy()
    seasons = {"Summer": "SUM", "Autumn": "FAL", "Winter": "WIN", "Spring": "SPR"}
    days = {"WD": "WK", "WE": "WE"}
    expected = pd.MultiIndex.from_product(
        [seasons, days, range(24)], names=["Season", "DayType", "Hour"]
    )
    actual = pd.MultiIndex.from_frame(data[["Season", "DayType", "Hour"]])
    if actual.has_duplicates or set(actual) != set(expected):
        raise ValueError(
            "Expected one complete NZ Transport hourly profile for the base year"
        )
    if not np.isfinite(data["Power"]).all() or (data["Power"] < 0).any():
        raise ValueError("RBS charging power must be finite and non-negative")
    data["TimeSlice"] = (
        data["Season"].map(seasons)
        + "-"
        + data["DayType"].map(days)
        + "-"
        + data["Hour"].map(hour_map)
    )
    fractions = yrfr.set_index("TimeSlice")["YRFR"]
    power = data.groupby("TimeSlice")["Power"].mean()
    if (
        fractions.index.has_duplicates
        or set(power.index) != set(fractions.index)
        or not np.isfinite(fractions).all()
        or (fractions <= 0).any()
        or not np.isclose(fractions.sum(), 1)
    ):
        raise ValueError(
            "YRFR must cover the charging timeslices with positive shares summing to one"
        )
    energy = power * fractions
    if energy.sum() <= 0:
        raise ValueError("RBS charging profile has no energy")
    rbs_curve = energy / energy.sum()
    if assumptions["ChargingGroup"].duplicated().any():
        raise ValueError("Charging groups must be unique")
    shares = assumptions[["FlatShare", "BaselineNightShift", "AdditionalNightShift"]]
    if (
        not np.isfinite(shares).all().all()
        or not ((shares >= 0) & (shares <= 1)).all().all()
    ):
        raise ValueError("Charging assumptions must be fractions between zero and one")

    outputs = []
    for row in assumptions.itertuples(index=False):
        curve = (1 - row.FlatShare) * rbs_curve + row.FlatShare * fractions
        curve = curve.rename("LoadCurve").reset_index()
        curve["Parent"] = curve["TimeSlice"].str.rsplit("-", n=1).str[0]
        night = curve["TimeSlice"].str.endswith("-N")
        shifted = curve["LoadCurve"].where(~night, 0) * row.BaselineNightShift
        curve["LoadCurve"] -= shifted
        totals = shifted.groupby(curve["Parent"]).transform("sum")
        curve.loc[night, "LoadCurve"] += totals[night]
        extra = curve["LoadCurve"].where(~night, 0) * row.AdditionalNightShift
        curve["Lower"] = curve["LoadCurve"] - extra
        curve["Upper"] = curve["LoadCurve"]
        totals = extra.groupby(curve["Parent"]).transform("sum")
        curve.loc[night, "Upper"] += totals[night]
        curve["ChargingGroup"] = row.ChargingGroup
        outputs.append(curve)
    return pd.concat(outputs, ignore_index=True)
