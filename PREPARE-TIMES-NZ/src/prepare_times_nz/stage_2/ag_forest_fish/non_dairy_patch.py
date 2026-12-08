"""
Rebuild the base-year Non-Dairy Agriculture, Fishing and Forestry patch from the EEUD.

Replaces the hardcoded `livestock_horticulture_irrigation_patch.xlsx` values so the
patch follows the EEUD vintage. Pure dataframe functions: no file I/O.

Method (per EEUD sector and fuel listed in the patch rows table):
1. Diesel and electricity are reconciled to MBIE: the target total is the MBIE
   entry total minus the other EEUD sectors in that MBIE entry. Other fuels are
   taken straight from the EEUD.
2. The target is spread across EEUD end uses in proportion to the EEUD.
3. Each patch row takes its listed EEUD end uses, then applies its SplitMethod:
   - none: the whole amount.
   - bottom_up: Horticulture / Livestock share of the farm-level estimates.
   - irrigation_area: Horticulture / Livestock share of non-dairy irrigated area.
"""

from __future__ import annotations

import pandas as pd

from prepare_times_nz.stage_2.common.align_eeud_sectors import GROUP_COLS
from prepare_times_nz.utilities.energy_balance import get_balance_value, select_gross_pj

# shortcut: sector lists are hardcoded, update if the EEUD sector mapping changes.
# EEUD sector -> (MBIE energy balance entry, other EEUD sectors inside that entry)
MBIE_ENTRIES = {
    "Non-Dairy Agriculture": (
        "Agriculture",
        ["Dairy Cattle Farming", "Indoor Cropping"],
    ),
    "Fishing, Hunting and Trapping": ("Fishing", []),
    "Forestry and Logging": ("Forestry and Logging", []),
}
NON_DAIRY_SECTOR = "Non-Dairy Agriculture"
RECONCILED_FUELS = ["Diesel", "Electricity"]
# Patch row Sector -> column name used in the estimates and irrigation shares
SECTOR_KEY = {
    "Horticulture (Outdoor)": "Horticulture",
    "Livestock Farming": "Livestock",
}
OUTPUT_COLUMNS = [*GROUP_COLS, "Value"]


def irrigation_shares(areas: pd.DataFrame) -> dict[str, float]:
    """Livestock and Horticulture shares of non-dairy irrigated area."""
    land_use_cols = [c for c in areas.columns if c not in ("Region", "Area_ha")]
    hectares = areas[land_use_cols].mul(areas["Area_ha"], axis=0).sum()
    livestock = hectares["Sheep and Beef"]
    horticulture = hectares.drop(["Dairy", "Sheep and Beef"]).sum()
    total = livestock + horticulture
    return {"Livestock": livestock / total, "Horticulture": horticulture / total}


def sector_shares(
    estimates: pd.DataFrame, irrigation_areas: pd.DataFrame
) -> dict[str, dict]:
    """Horticulture/Livestock shares for each non-trivial SplitMethod."""
    bottom_up = {}
    for _, est in estimates.iterrows():
        total = est["Horticulture"] + est["Livestock"]
        bottom_up[est["Fuel"]] = {
            "Horticulture": est["Horticulture"] / total,
            "Livestock": est["Livestock"] / total,
        }
    return {
        "bottom_up": bottom_up,
        "irrigation_area": irrigation_shares(irrigation_areas),
    }


def _sector_share(method: str, sector: str, fuel: str, shares: dict) -> float:
    """Share of the row's EEUD amount that belongs to this row's sector."""
    if method == "none":
        return 1.0
    key = SECTOR_KEY[sector]
    if method == "irrigation_area":
        return shares["irrigation_area"][key]
    if method == "bottom_up":
        return shares["bottom_up"][fuel][key]
    raise ValueError(f"Unknown SplitMethod {method!r}")


def _target_total(
    eeud_year: pd.DataFrame,
    mbie_year: pd.DataFrame,
    eeud_sector: str,
    fuel: str,
    eeud_total: float,
) -> float:
    """MBIE-reconciled total for diesel/electricity, otherwise the EEUD total."""
    if fuel not in RECONCILED_FUELS:
        return eeud_total
    mbie_entry, other_sectors = MBIE_ENTRIES[eeud_sector]
    others = eeud_year.loc[
        eeud_year["Sector"].isin(other_sectors) & (eeud_year["Fuel"] == fuel), "Value"
    ].sum()
    target = get_balance_value(mbie_year, mbie_entry, fuel) - others
    if target < 0:
        raise ValueError(
            f"MBIE {mbie_entry} {fuel} is smaller than other EEUD sectors."
        )
    return target


def _eeud_end_uses(
    eeud_year: pd.DataFrame, eeud_sector: str, fuel: str, rows: pd.DataFrame
) -> pd.Series:
    """EEUD value by end use, checking every end use is claimed by a patch row."""
    by_end_use = (
        eeud_year.loc[
            (eeud_year["Sector"] == eeud_sector) & (eeud_year["Fuel"] == fuel)
        ]
        .groupby("EndUse")["Value"]
        .sum()
    )
    listed = {e for cell in rows["EEUDEndUses"] for e in cell.split("|")}
    unlisted = set(by_end_use.index) - listed
    if unlisted:
        raise ValueError(
            f"EEUD {eeud_sector} {fuel} end uses missing from patch rows: {unlisted}"
        )
    if by_end_use.sum() <= 0:
        raise ValueError(f"No EEUD {eeud_sector} {fuel} demand.")
    return by_end_use


def _sector_anzsic(eeud_year: pd.DataFrame, eeud_sector: str) -> str:
    """The single SectorANZSIC code the EEUD uses for this sector."""
    anzsic = eeud_year.loc[eeud_year["Sector"] == eeud_sector, "SectorANZSIC"].unique()
    if len(anzsic) != 1:
        raise ValueError(f"Expected one SectorANZSIC for {eeud_sector}: {anzsic}")
    return anzsic[0]


def _build_group(
    rows: pd.DataFrame,
    *,
    eeud_year: pd.DataFrame,
    mbie_year: pd.DataFrame,
    shares: dict,
) -> pd.DataFrame:
    """Patch rows for one EEUD sector and fuel."""
    eeud_sector, fuel = rows["EEUDSector"].iloc[0], rows["Fuel"].iloc[0]
    by_end_use = _eeud_end_uses(eeud_year, eeud_sector, fuel, rows)
    target = _target_total(eeud_year, mbie_year, eeud_sector, fuel, by_end_use.sum())
    scale = target / by_end_use.sum()

    group = rows.copy()
    # reindex: a listed end use absent from the EEUD this year counts as zero
    group["Value"] = [
        by_end_use.reindex(cell.split("|")).sum()
        * scale
        * _sector_share(method, sector, fuel, shares)
        for cell, method, sector in zip(
            group["EEUDEndUses"], group["SplitMethod"], group["Sector"]
        )
    ]
    if abs(group["Value"].sum() - target) > 1e-9:
        raise ValueError(
            f"Patch rows for {eeud_sector} {fuel} sum to {group['Value'].sum()}, "
            f"expected {target}. Check SplitMethod shares sum to 1."
        )
    group["SectorANZSIC"] = _sector_anzsic(eeud_year, eeud_sector)
    return group


def build_non_dairy_patch(
    eeud: pd.DataFrame,
    mbie: pd.DataFrame,
    patch_rows: pd.DataFrame,
    shares: dict,
    year: int,
) -> pd.DataFrame:
    """
    Build patch rows (PJ) for `year`.

    eeud: ag_forest_fish EEUD in PJ, already MBIE-reconciled for other sectors.
    mbie: MBIE energy balance (all years/units); gross PJ for `year` is selected here.
    shares: output of `sector_shares`.
    """
    eeud_year = eeud[eeud["Year"] == year]
    mbie_year = select_gross_pj(mbie, year)
    # The original Non-Dairy rows are replaced, so none may go unpatched.
    eeud_groups = eeud_year[eeud_year["Sector"] == NON_DAIRY_SECTOR]
    eeud_groups = set(zip(eeud_groups["Sector"], eeud_groups["Fuel"]))
    unpatched = eeud_groups - set(zip(patch_rows["EEUDSector"], patch_rows["Fuel"]))
    if unpatched:
        raise ValueError(
            f"EEUD sector/fuel groups missing from patch rows: {sorted(unpatched)}"
        )
    groups = [
        _build_group(rows, eeud_year=eeud_year, mbie_year=mbie_year, shares=shares)
        for _, rows in patch_rows.groupby(["EEUDSector", "Fuel"])
    ]
    out = pd.concat(groups, ignore_index=True)
    out["Year"] = year
    out["Unit"] = "PJ"
    return out[OUTPUT_COLUMNS]
