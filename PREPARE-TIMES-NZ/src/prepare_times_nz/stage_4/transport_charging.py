"""Separate electricity charging profiles from annual vehicle service demand."""

import pandas as pd

CHARGING_GROUPS = {
    "T_P_Car": "LPV",
    "T_P_Mcy": "LPV",
    "T_C_Car": "Freight",
    "T_F_LTrk": "Freight",
    "T_F_MTrk": "Freight",
    "T_F_HTrk": "Freight",
    "T_P_Bus": "Bus",
}


def route_transport_charging(parameters):
    """Replace road electricity inputs after fuel-specific parameter matching."""
    parameters = parameters.copy()
    groups = parameters["Comm-Out"].map(CHARGING_GROUPS)
    electric = parameters["Comm-In"].eq("TRAELC") & groups.notna()
    parameters.loc[electric, "Comm-In"] = "TRA_CHG_" + groups[electric]
    return parameters


def build_charging_tables(curves, yrfr, base_year):
    """Build charging feeders and annual flow-fraction bounds for both regions."""
    groups = list(dict.fromkeys(CHARGING_GROUPS.values()))
    if set(curves["ChargingGroup"]) != set(groups):
        raise ValueError("Charging curves must cover every road charging group")
    commodities = pd.DataFrame(
        {
            "CommName": ["TRA_CHG_" + group for group in groups],
            "Csets": "NRG",
            "Unit": "PJ",
            "LimType": "FX",
            "CTSLvl": "ANNUAL",
        }
    )
    processes = pd.DataFrame(
        {
            "TechName": ["FTE_TRA_CHG_" + group for group in groups],
            "Sets": "PRE",
            "Tact": "PJ",
            "Tcap": "PJa",
            "TsLvl": "DAYNITE",
        }
    )
    parameters = pd.DataFrame(
        {
            "TechName": processes["TechName"],
            "Comm-In": "TRAELC",
            "Comm-Out": commodities["CommName"],
            "EFF": 1,
            "LIFE": 100,
        }
    )
    bounds = []
    base_parents = (
        yrfr.assign(Parent=yrfr["TimeSlice"].str.rsplit("-", n=1).str[0])
        .groupby("Parent")["YRFR"]
        .sum()
    )
    for group in groups:
        curve = curves.loc[curves["ChargingGroup"].eq(group)]
        # Parent totals prevent shifting charging between seasons or day types.
        parents = curve.groupby("Parent")["LoadCurve"].sum()
        rows = [
            (base_year, ts, limit, value)
            for ts, value in yrfr[["TimeSlice", "YRFR"]].itertuples(
                index=False, name=None
            )
            for limit in ["LO", "UP"]
        ]
        rows += [
            (base_year, ts + "-", "FX", value) for ts, value in base_parents.items()
        ]
        rows += [
            (base_year + 1, ts + "-", "FX", value) for ts, value in parents.items()
        ]
        for row in curve.itertuples(index=False):
            rows.extend(
                [
                    (base_year + 1, row.TimeSlice, "LO", row.Lower),
                    (base_year + 1, row.TimeSlice, "UP", row.Upper),
                ]
            )
        frame = pd.DataFrame(rows, columns=["Year", "TimeSlice", "LimType", "Value"])
        frame["Attribute"] = "FLO_FR"
        frame["Pset_PN"] = "FTE_TRA_CHG_" + group
        frame["Cset_CN"] = "TRAELC"
        # GAMS treats numeric zero as absent; EPS keeps zero flow bounds active.
        frame["NI"] = frame["Value"].replace(0, "EPS")
        frame["SI"] = frame["NI"]
        frame = frame.drop(columns="Value")
        bounds.append(frame)
    return {
        "charging_commodities.csv": commodities,
        "charging_processes.csv": processes,
        "charging_parameters.csv": parameters,
        "charging_bounds.csv": pd.concat(bounds, ignore_index=True),
    }
