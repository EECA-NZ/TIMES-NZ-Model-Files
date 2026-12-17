"""Export comparison charts for the latest diesel sensitivity runs."""

import json
import tomllib
from datetime import datetime
from pathlib import Path

import pandas as pd
from matplotlib.backends.backend_svg import FigureCanvasSVG
from matplotlib.figure import Figure

BUILD = Path(__file__).resolve().parent / "build"
SOLVES = BUILD.parents[3] / "SOLVE-TIMES-NZ/build/solves"
PREP = BUILD.parents[3] / "PREPARE-TIMES-NZ"
CASES = {
    "STEPS": "steady",
    "NZE": "steady-cheap-oil",
}
LINE_STYLES = {"Historical": "k-", "STEPS": "-", "NZE": "--", "CPS": ":"}
EV_FLEETS = ("Light Passenger Vehicle", "Heavy Truck")


def latest_runs(solves):
    """Pick each case's latest completed solve with completed post-processing."""
    candidates = {case: [] for case in CASES.values()}
    for path in solves.glob("*/manifest.json"):
        manifest = json.loads(path.read_text(encoding="utf-8"))
        case = manifest.get("case_name")
        execution = manifest.get("execution", {})
        if (
            case in candidates
            and execution.get("status") == "completed"
            and manifest.get("postprocessing", {}).get("status") == "completed"
        ):
            candidates[case].append(
                (datetime.fromisoformat(execution["completed_at"]), path.parent)
            )
    runs = {}
    for label, case in CASES.items():
        if not candidates[case]:
            raise FileNotFoundError(
                f"No completed, postprocessed run for {case} in {solves}"
            )
        runs[label] = max(candidates[case])[1]
    return runs


def load_crude_prices():
    """Read configured PREP paths and add WEO 2026 CPS for comparison."""
    data = pd.read_csv(
        PREP
        / "data_intermediate/stage_3_scenario_data/oil_and_gas/oil_price_projections.csv"
    )
    if not (data["Unit"].eq("USD/bbl") & data["PriceBaseYear"].eq(2023)).all():
        raise ValueError("Expected Stage 3 crude prices in 2023 USD/bbl")
    with (
        PREP / "data_raw/coded_assumptions/oil_and_gas/oil_price_assumptions.toml"
    ).open("rb") as file:
        assumptions = tomllib.load(file)
    prices = data.set_index(["Scenario", "Source", "Year"])["Price"]
    historical_keys = [
        ("Historical", source, int(year))
        for year, source in assumptions["historical"].items()
    ]
    historical = (
        prices.loc[historical_keys].droplevel(["Scenario", "Source"]).sort_index()
    )
    series = {}
    selections = {
        label: selection
        for label, selection in assumptions["scenarios"].items()
        if label != "ARC"
    }
    selections["CPS"] = {"scenario": "CPS", "source": "IEA World Energy Outlook 2026"}
    for label, selection in selections.items():
        future = prices.xs(
            (selection["scenario"], selection["source"]), level=["Scenario", "Source"]
        )
        series[label] = pd.concat([historical, future], verify_integrity=True).drop(
            historical.index[:-1]
        )
    series["Historical"] = historical
    return pd.DataFrame(series).sort_index()


def load_series(runs, summary, unit, fuel=None):
    """Read one value per model period for each selected run."""
    series = {}
    for label, run in runs.items():
        path = run / "postprocessed/summaries" / summary
        data = pd.read_csv(path)
        if fuel is not None:
            data = data.loc[data["Fuel"].eq(fuel)]
        if (
            data.empty
            or not data["Unit"].eq(unit).all()
            or data["Period"].duplicated().any()
        ):
            raise ValueError(f"{path}: expected one {unit} value per period")
        series[label] = data.set_index("Period")["Value"]
    comparison = pd.DataFrame(series).sort_index()
    if comparison.isna().any().any():
        raise ValueError(
            f"{summary}: missing values or mismatched periods between runs"
        )
    return comparison


def bev_share(fleet):
    """Calculate battery-electric fleet share by period and vehicle class."""
    fleet = fleet.loc[fleet["EndUse"].isin(EV_FLEETS)]
    if (
        not fleet["Unit"].eq("Thousand vehicles").all()
        or (fleet["Value"].isna() | fleet["Value"].lt(0)).any()
    ):
        raise ValueError("Expected non-negative fleet counts in thousand vehicles")
    keys = ["Period", "EndUse"]
    total = fleet.groupby(keys)["Value"].sum().unstack().reindex(columns=EV_FLEETS)
    if total.empty or total.isna().any().any() or total.le(0).any().any():
        raise ValueError(
            "Expected a positive fleet for both vehicle classes in each period"
        )
    bev = fleet["Value"].where(fleet["TechnologyGroup"].eq("BEV"), 0)
    electric = fleet.assign(Value=bev).groupby(keys)["Value"].sum().unstack()
    return 100 * electric[total.columns] / total


def plot_series(ax, data, title, unit):
    """Plot all cases with consistent scenario styling."""
    for label in data:
        points = data[label].dropna()
        ax.plot(
            points.index, points, LINE_STYLES.get(label, "-"), marker=".", label=label
        )
    ax.set(title=title, xlabel="Year", ylabel=unit)
    ax.xaxis.get_major_locator().set_params(integer=True)
    ax.grid(axis="y", alpha=0.25)
    ax.legend()


def save_chart(data, filename, title, unit):
    """Write a standalone SVG and return its figure."""
    figure = Figure(figsize=(8, 4), layout="constrained")
    FigureCanvasSVG(figure)
    plot_series(figure.add_subplot(), data, title, unit)
    figure.savefig(BUILD / filename)
    return figure


def save_ev_chart(runs):
    """Write side-by-side fleet-share charts on a common scale."""
    shares = {
        label: bev_share(
            pd.read_csv(
                run / "postprocessed/summaries/transport/transport_capacity.csv"
            )
        )
        for label, run in runs.items()
    }
    figure = Figure(figsize=(8, 3.5), layout="constrained")
    FigureCanvasSVG(figure)
    for index, fleet in enumerate(EV_FLEETS, start=1):
        ax = figure.add_subplot(1, 2, index)
        data = pd.DataFrame({label: share[fleet] for label, share in shares.items()})
        if data.isna().any().any():
            raise ValueError(f"{fleet}: mismatched fleet periods between runs")
        plot_series(ax, data, fleet, "Battery-electric fleet (%)" if index == 1 else "")
        ax.set_ylim(0, 100)
    figure.savefig(BUILD / "ev_uptake.svg")


def main():
    """Compare assumptions and annual model outputs for the selected runs."""
    runs = latest_runs(SOLVES)
    crude = load_crude_prices()
    emissions = load_series(runs, "emissions/emissions.csv", "Mt CO2e")
    demand = load_series(
        runs, "demand/total_demand_by_fuel.csv", "PJ", fuel="Oil products"
    )
    BUILD.mkdir(parents=True, exist_ok=True)
    crude_chart = save_chart(
        crude, "crude_prices.svg", "Input crude oil prices", "2023 USD/bbl"
    )
    crude_chart.savefig(BUILD / "crude_prices.png", dpi=200)
    save_chart(emissions, "emissions.svg", "Total modelled emissions", "Mt CO2e")
    save_chart(demand, "oil_demand.svg", "Total oil product demand", "PJ")
    save_ev_chart(runs)
    (BUILD / "runs.txt").write_text(
        "".join(f"{label}: {run.name}\n" for label, run in runs.items()),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
