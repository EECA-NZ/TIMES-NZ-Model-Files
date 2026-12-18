"""Export comparison charts for the latest diesel sensitivity runs."""

import json
import tomllib
from datetime import datetime
from math import isfinite
from pathlib import Path

import pandas as pd
from matplotlib.backends.backend_svg import FigureCanvasSVG
from matplotlib.figure import Figure

BUILD = Path(__file__).resolve().parent / "build"
SOLVES = BUILD.parents[3] / "SOLVE-TIMES-NZ/build/solves"
PREP = BUILD.parents[3] / "PREPARE-TIMES-NZ"
CASES = {
    "STEPS": "steady",
    "NZE": "steady-low-oil-price",
    "CPS": "steady-high-oil-price",
    "SHOCK": "steady-oil-price-shock",
}
LINE_STYLES = {"Historical": "k-", "STEPS": "-", "NZE": "--", "CPS": ":", "SHOCK": "-."}
RESULT_LABELS = {
    "STEPS": "Steady",
    "NZE": "Low oil price",
    "CPS": "High oil price",
    "SHOCK": "Oil price shock",
}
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
    """Read the configured PREP price paths for the selected cases."""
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
    for label in CASES:
        selection = assumptions["scenarios"][label]
        future = prices.xs(
            (selection["scenario"], selection["source"]), level=["Scenario", "Source"]
        )
        series[label] = pd.concat([historical, future], verify_integrity=True).drop(
            historical.index[:-1]
        )
    series["Historical"] = historical
    return pd.DataFrame(series).sort_index()


def load_series(runs, summary, unit, **filters):
    """Read one value per model period for each selected run."""
    series = {}
    for label, run in runs.items():
        path = run / "postprocessed/summaries" / summary
        data = pd.read_csv(path)
        for column, value in filters.items():
            data = data.loc[data[column].eq(value)]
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


def plot_series(ax, data, title, unit, *, results=False):
    """Plot all cases with consistent scenario styling."""
    for label in data:
        points = data[label].dropna()
        ax.plot(
            points.index,
            points,
            LINE_STYLES.get(label, "-"),
            marker=".",
            label=RESULT_LABELS[label] if results else label,
        )
    ax.set(title=title, xlabel="Year", ylabel=unit)
    ax.xaxis.get_major_locator().set_params(integer=True)
    ax.grid(axis="y", alpha=0.25)
    ax.legend()


def export_chart(figure, name):
    """Write both formats from the same figure."""
    figure.savefig(BUILD / f"{name}.svg")
    figure.savefig(BUILD / f"{name}.png", dpi=200)


def save_chart(data, name, title, unit, *, results=False):
    """Plot and export one comparison chart."""
    figure = Figure(figsize=(8, 4), layout="constrained")
    FigureCanvasSVG(figure)
    plot_series(figure.add_subplot(), data, title, unit, results=results)
    export_chart(figure, name)


def diesel_generation(data, periods):
    """Sum diesel peaker electricity output in TWh, including zero dispatch."""
    output = data.loc[
        data["Variable"].eq("Electricity generation")
        & data["Technology"].eq("Diesel peaker")
    ]
    if (
        not output["Unit"].eq("PJ").all()
        or not output["Period"].isin(periods).all()
        or output["Value"].isna().any()
    ):
        raise ValueError("Expected diesel peaker output in PJ for modelled periods")
    return output.groupby("Period")["Value"].sum().reindex(periods, fill_value=0) / 3.6


def save_generation_charts(runs):
    """Export national electricity generation, then wind, solar and diesel."""
    total = load_series(runs, "electricity/electricity_generation.csv", "TWh")
    save_chart(
        total,
        "electricity_generation",
        "Total electricity generation",
        "TWh",
        results=True,
    )
    for technology in ("Wind", "Solar"):
        generation = load_series(
            runs,
            "electricity/electricity_generation_by_technology_group.csv",
            "TWh",
            TechnologyGroup=technology,
        )
        save_chart(
            generation,
            f"{technology.lower()}_generation",
            f"{technology} generation",
            "TWh",
            results=True,
        )
    diesel = pd.DataFrame(
        {
            label: diesel_generation(
                pd.read_parquet(run / "postprocessed/labelled/elec_generation.parquet"),
                total.index,
            )
            for label, run in runs.items()
        }
    )
    save_chart(diesel, "diesel_generation", "Diesel generation", "TWh", results=True)


def save_electricity_demand_charts(runs):
    """Export national and transport electricity demand."""
    total = load_series(runs, "electricity/electricity_demand.csv", "TWh")
    transport = load_series(
        runs,
        "electricity/electricity_demand_by_sector_group.csv",
        "TWh",
        SectorGroup="Transport",
    )
    save_chart(
        total, "electricity_demand", "Total electricity demand", "TWh", results=True
    )
    save_chart(
        transport,
        "transport_electricity_demand",
        "Transport electricity demand",
        "TWh",
        results=True,
    )


def save_system_costs(runs):
    """Export the TIMES objective value for each selected run."""
    costs = {}
    for label, run in runs.items():
        path = run / "postprocessed/summaries/indicators/objective_function.csv"
        data = pd.read_csv(path)
        if (
            len(data) != 1
            or data["Variable"].item() != "Objective Function"
            or data["Unit"].item() != "NZDb"
            or not isfinite(data["Value"].item())
        ):
            raise ValueError(f"{path}: expected one finite objective value in NZDb")
        costs[RESULT_LABELS[label]] = data["Value"].item()
    pd.Series(costs, name="Cost (NZDb)").to_csv(
        BUILD / "system_costs.csv", index_label="Scenario"
    )


def emissions_budget_totals(emissions, durations):
    """Weight milestone emissions by years overlapping each budget."""
    if not durations.gt(0).all() or not durations.mod(1).eq(0).all():
        raise ValueError("Expected positive whole-year TIMES period durations")
    ends = emissions.index[0] + durations.cumsum() - 1
    starts = ends - durations + 1
    if ((starts + ends) // 2).tolist() != emissions.index.tolist():
        raise ValueError("TIMES period durations do not match the saved milestones")

    totals = {}
    for budget, first in enumerate((2026, 2031, 2036, 2041), start=2):
        last = first + 4
        years = (ends.clip(upper=last) - starts.clip(lower=first) + 1).clip(lower=0)
        if years.sum() != 5:
            raise ValueError(f"TIMES periods do not cover all years in EB{budget}")
        totals[f"EB{budget} ({first}-{last})"] = emissions.mul(
            years.to_numpy(), axis=0
        ).sum()
    return pd.DataFrame.from_dict(totals, orient="index")


def plot_emissions_budget_deltas(ax, totals):
    """Compare each sensitivity with Steady at zero in every budget period."""
    deltas = totals.drop(columns="STEPS").sub(totals["STEPS"], axis=0)
    positions = range(len(deltas))
    width = 0.24
    for index, label in enumerate(deltas, start=1):
        offset = (index - (len(deltas.columns) + 1) / 2) * width
        bars = ax.bar(
            [position + offset for position in positions],
            deltas[label],
            width,
            label=RESULT_LABELS[label],
            color=f"C{index}",
        )
        ax.bar_label(bars, fmt="%+.2f", padding=3, fontsize=9)
    half_group = width * len(deltas.columns) / 2 + 0.03
    ax.hlines(
        [0] * len(positions),
        [position - half_group for position in positions],
        [position + half_group for position in positions],
        colors="black",
        linestyles="dotted",
        label="Steady baseline",
        zorder=3,
    )
    ax.set_xticks(positions, deltas.index)
    ax.set(xlabel="Budget period", ylabel="Difference from Steady (Mt CO2e)")
    ax.margins(y=0.15)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1), ncols=4)


def save_emissions_budgets(emissions):
    """Export budget-period totals and chart the differences from Steady."""
    durations = pd.read_csv(
        PREP / "data_intermediate/stage_4_veda_format/sys_settings/active_periods.csv"
    ).squeeze("columns")
    totals = emissions_budget_totals(emissions, durations)
    rows = [
        (budget, RESULT_LABELS[label], total, total - row["STEPS"])
        for budget, row in totals.iterrows()
        for label, total in row.items()
    ]
    pd.DataFrame(
        rows, columns=["Budget", "Scenario", "Emissions", "Difference from Steady"]
    ).to_csv(BUILD / "emissions_budgets.csv", index=False)
    figure = Figure(figsize=(8, 4), layout="constrained")
    FigureCanvasSVG(figure)
    plot_emissions_budget_deltas(figure.add_subplot(), totals)
    export_chart(figure, "emissions_budgets")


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
        plot_series(
            ax,
            data,
            fleet,
            "Battery-electric fleet (%)" if index == 1 else "",
            results=True,
        )
        ax.set_ylim(0, 100)
    export_chart(figure, "ev_uptake")


def main():
    """Compare assumptions and annual model outputs for the selected runs."""
    runs = latest_runs(SOLVES)
    crude = load_crude_prices()
    emissions = load_series(runs, "emissions/emissions.csv", "Mt CO2e")
    demand = load_series(
        runs, "demand/total_demand_by_fuel.csv", "PJ", Fuel="Oil products"
    )
    BUILD.mkdir(parents=True, exist_ok=True)
    save_chart(crude, "crude_prices", "Input crude oil prices", "2023 USD/bbl")
    save_chart(
        emissions, "emissions", "Total modelled emissions", "Mt CO2e", results=True
    )
    save_chart(demand, "oil_demand", "Total oil product demand", "PJ", results=True)
    save_ev_chart(runs)
    save_generation_charts(runs)
    save_electricity_demand_charts(runs)
    save_system_costs(runs)
    save_emissions_budgets(emissions)
    (BUILD / "runs.txt").write_text(
        "".join(f"{RESULT_LABELS[label]}: {run.name}\n" for label, run in runs.items()),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
