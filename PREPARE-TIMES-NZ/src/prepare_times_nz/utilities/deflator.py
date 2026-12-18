"""

Contains deflate_data(), which allows standardising of price values
in dataframes to match defined base years

This requires the input dataframes to include "PriceBaseYear", or the original
base year for the price data to deflate/inflate.


Production calls use Stage 1 Stats NZ CPI/CGPI for NZD values or the annual
BEA implicit GDP price deflator from FRED for USD values. Tests can pass
a small synthetic index table directly.

"""

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from prepare_times_nz.utilities.filepaths import EXTERNAL_DATA, STAGE_1_DATA


def _index_metadata(method: str) -> tuple[Path, str, str]:
    """Return the source path and column metadata for a price index."""
    sources = {
        "cpi": (STAGE_1_DATA / "statsnz/cpi.csv", "CPI_Index", "CPI"),
        "cgpi": (STAGE_1_DATA / "statsnz/cgpi.csv", "CGPI_Index", "CGPI"),
        "us_gdp_deflator": (
            EXTERNAL_DATA / "fred/usd_deflators.csv",
            "GDP_Deflator",
            "US GDP deflator",
        ),
    }
    try:
        path, index_column, label = sources[method]
    except KeyError as error:
        raise ValueError(f"method must be one of {', '.join(sources)}") from error
    return path, index_column, label


def _load_index_data(method: str) -> tuple[pd.DataFrame, str, str]:
    """Load the requested production price index only when it is needed."""
    path, index_column, label = _index_metadata(method)
    return pd.read_csv(path), index_column, label


def deflate_value(
    current_year,
    base_year,
    current_value,
    method="cpi",
    index_data: pd.DataFrame | None = None,
):
    """
    Rebase the current value using the selected price index.

    Parameters:
    - current_year: The year of the current value.
    - base_year: The year to deflate to.
    - current_value: The value to deflate
    - CPI and CGPI cap the current year at the latest observation.
      The US GDP deflator requires both years to be covered exactly.
    Returns:
    - deflated_value: The deflated value.

    When ``index_data`` is omitted, the relevant index file is loaded on demand.
    """

    _, idx_col, label = _index_metadata(method)

    if current_year == base_year:
        return current_value

    if index_data is None:
        idx_df, _, _ = _load_index_data(method)
    else:
        idx_df = index_data

    if method != "us_gdp_deflator":
        current_year = min(current_year, int(idx_df["Year"].max()))

    idx_cur = idx_df.loc[idx_df["Year"] == current_year, idx_col]
    idx_base = idx_df.loc[idx_df["Year"] == base_year, idx_col]

    if method == "us_gdp_deflator":
        indices = pd.concat([idx_cur, idx_base])
        if (
            len(idx_cur) != 1
            or len(idx_base) != 1
            or not (np.isfinite(indices) & indices.gt(0)).all()
        ):
            raise ValueError(
                f"{label} requires one positive finite index value "
                f"for each of {current_year} and {base_year}"
            )

    if idx_cur.empty or idx_base.empty or pd.isna(current_value):
        logging.debug(
            "%s missing for %s->%s; returning NaN", label, current_year, base_year
        )
        return np.nan

    return current_value * (idx_base.iloc[0] / idx_cur.iloc[0])


def deflate_columns_rowwise(
    df: pd.DataFrame,
    col_to_basecol: dict[str, str],
    target_year: int = 2023,
    method: str = "cpi",
    index_data: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """
    Deflate several money columns when *each row* may have a different
    base-year column. Outputs use ``_usd`` for the US GDP deflator and ``_nzd``
    for CPI or CGPI. Rebasing does not exchange currencies.
    """
    missing = [c for c in col_to_basecol.values() if c not in df.columns]
    if missing:
        raise ValueError(f"Base-year column(s) not in DataFrame: {missing}")

    if index_data is None:
        index_data, _, _ = _load_index_data(method)

    suffix = "usd" if method == "us_gdp_deflator" else "nzd"
    for value_col, base_col in col_to_basecol.items():
        if value_col not in df.columns:
            raise ValueError(f"Value column '{value_col}' not found in DataFrame")

        df[f"{value_col}_{suffix}"] = df.apply(
            lambda row, _vc=value_col, _bc=base_col: deflate_value(
                current_year=row[_bc],
                base_year=target_year,
                current_value=row[_vc],
                method=method,
                index_data=index_data,
            ),
            axis=1,
        )
    return df


def deflate_data(
    df: pd.DataFrame,
    base_year: int,
    variables_to_deflate: list[str],
    method: str = "cpi",
    index_data: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """
    Deflate the specified variables in the DataFrame to the base
    year using the chosen deflator function.

    Parameters
    ----------
    variables_to_deflate : list of str Variable names to deflate.
    method : str, optional "cpi" (default), "cgpi", or "us_gdp_deflator".

    Returns
    -------
    DataFrame
        The DataFrame with deflated variables and adjusted PriceBaseYear.
    """

    # Make a copy to avoid SettingWithCopyWarning
    df = df.copy()

    if index_data is None:
        index_data, _, _ = _load_index_data(method)

    for variable in variables_to_deflate:
        if variable not in df.columns:
            raise ValueError(
                f"Variable '{variable}' not found in DataFrame - please review"
            )
    if "PriceBaseYear" not in df.columns:
        raise ValueError("The variable 'PriceBaseYear' not found in DataFrame")

    for variable in variables_to_deflate:
        df[variable] = df.apply(
            lambda row, _var=variable: deflate_value(
                row["PriceBaseYear"],
                base_year,
                row[_var],
                method=method,
                index_data=index_data,
            ),
            axis=1,
        )

    df["PriceBaseYear"] = base_year
    return df
