"""Map model demand to MBIE calibration labels and compare it with observed data."""

import pandas as pd


def map_model_demand(model, sector_map, fuel_map):
    """Add calibration labels to model demand; every model label must be mapped."""
    if not model.Unit.eq("PJ").all():
        raise ValueError(f"Expected model demand in PJ: {sorted(model.Unit.unique())}")
    mapped = model.merge(
        sector_map, on=["SectorGroup", "Sector"], how="left", validate="many_to_one"
    ).merge(fuel_map, on="Fuel", how="left", validate="many_to_one")
    for labels, missing in [
        (["SectorGroup", "Sector"], mapped.CalibrationSector.isna()),
        (["Fuel"], mapped.CalibrationFuel.isna()),
    ]:
        if missing.any():
            unmapped = mapped.loc[missing, labels].drop_duplicates()
            raise ValueError(f"Unmapped model labels:\n{unmapped.to_string()}")
    return mapped


KEYS = ["SectorGroup", "CalibrationSector", "CalibrationFuel"]


def calibration_table(observed, mapped_by_scenario):
    """Finest-grain PJ by key and period: Observed plus one column per scenario.

    Only periods present in the observed data and every scenario are kept; a key
    missing from one side within those periods counts as zero.
    """
    frames = {"Observed": observed.rename(columns={"Year": "Period"})}
    frames.update(mapped_by_scenario)
    years = set.intersection(*(set(frame.Period) for frame in frames.values()))
    if not years:
        raise ValueError("Observed and scenario demand share no years")
    columns = [
        frame[frame.Period.isin(years)]
        .groupby([*KEYS, "Period"])
        .Value.sum()
        .rename(name)
        for name, frame in frames.items()
    ]
    return pd.concat(columns, axis=1).fillna(0.0).reset_index()


def summarise(table, keys, scenarios):
    """Sum to coarser keys, add difference columns, and put the largest misses first."""
    out = table.groupby([*keys, "Period"], as_index=False)[
        ["Observed", *scenarios]
    ].sum()
    for scenario in scenarios:
        out[f"{scenario} Diff"] = out[scenario] - out.Observed
        out[f"{scenario} %"] = (
            out[f"{scenario} Diff"] / out.Observed.mask(out.Observed.eq(0)) * 100
        )
    diffs = out[[f"{scenario} Diff" for scenario in scenarios]].abs().max(axis=1)
    out["_worst"] = diffs.groupby([out[key] for key in keys]).transform("max")
    out = out.sort_values(
        ["_worst", *keys, "Period"], ascending=[False] + [True] * (len(keys) + 1)
    )
    return out.drop(columns="_worst").reset_index(drop=True)
