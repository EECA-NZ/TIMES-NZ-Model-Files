"""Compile the exported charts into one self-contained HTML report."""

from base64 import b64encode
from csv import DictReader
from html import escape
from pathlib import Path

BUILD = Path(__file__).resolve().parent / "build"


def embed_chart(filename, title, *, heading="h2", note=""):
    """Embed a standalone SVG with its heading and optional caption."""
    image = b64encode((BUILD / filename).read_bytes()).decode("ascii")
    caption = f"<p>{note}</p>" if note else ""
    return (
        f"<{heading}>{title}</{heading}>{caption}"
        f'<img src="data:image/svg+xml;base64,{image}" alt="{title}">'
    )


def system_cost_table():
    """Render the saved model objectives as a scenario comparison."""
    with (BUILD / "system_costs.csv").open(encoding="utf-8", newline="") as file:
        costs = {row["Scenario"]: float(row["Cost (NZDb)"]) for row in DictReader(file)}
    baseline = costs["Steady"]
    rows = []
    for scenario, cost in costs.items():
        delta = cost - baseline
        difference = f"{delta:+,.2f}" if delta else "0.00"
        rows.append(
            f'<tr><th scope="row">{escape(scenario)}</th>'
            f"<td>{cost:,.2f}</td><td>{difference}</td></tr>"
        )
    return (
        "<section><h2>Total system costs</h2>"
        "<p>The TIMES objective is the discounted system cost over the model horizon, "
        "not an annual cost.</p>"
        '<table><thead><tr><th scope="col">Scenario</th>'
        '<th scope="col">Cost (NZ$ billion)</th>'
        '<th scope="col">Difference from Steady (NZ$ billion)</th></tr></thead>'
        f"<tbody>{''.join(rows)}</tbody></table></section>"
    )


def main():
    """Embed the SVGs in report order without rerunning the analysis."""
    sections = []
    for filename, title, note in [
        (
            "crude_prices.svg",
            "Input crude oil prices",
            "Crude price paths from the current preparation inputs, including "
            "WEO 2026 CPS (Current Policies Scenario) and the custom EECA SHOCK.",
        ),
        (
            "emissions.svg",
            "Total modelled emissions",
            "National modelled emissions by period, in Mt CO2e.",
        ),
        (
            "emissions_budgets.svg",
            "Emissions by budget period",
            "The dotted marks show Steady at zero. Each year uses the emissions "
            "rate of its TIMES model period. These are modelled differences, "
            "not a national budget compliance assessment.",
        ),
        (
            "oil_demand.svg",
            "Total oil product demand",
            "Final demand for diesel, fuel oil, jet fuel, LPG and petrol, in PJ.",
        ),
        (
            "ev_uptake.svg",
            "Electric vehicle uptake",
            "Battery-electric vehicles as a share of the modelled fleet, not new sales. "
            "Heavy trucks are the TIMES category over 30 tonnes gross vehicle mass. "
            "Plug-in hybrids are not counted as battery-electric.",
        ),
    ]:
        sections.append(f"<section>{embed_chart(filename, title, note=note)}</section>")
    generation = [
        embed_chart(
            "electricity_generation.svg", "Total electricity generation", heading="h3"
        ),
        embed_chart("wind_generation.svg", "Wind generation", heading="h3"),
        embed_chart("solar_generation.svg", "Solar generation", heading="h3"),
        embed_chart(
            "diesel_generation.svg",
            "Diesel generation",
            heading="h3",
            note="Electricity output from diesel peakers, not diesel fuel use.",
        ),
    ]
    sections.append(
        "<section><h2>Electricity generation</h2>"
        + "\n".join(generation)
        + "</section>"
    )
    sections.append(
        "<section><h2>Electricity demand</h2>"
        + embed_chart(
            "electricity_demand.svg", "Total electricity demand", heading="h3"
        )
        + embed_chart(
            "transport_electricity_demand.svg",
            "Transport electricity demand",
            heading="h3",
        )
        + "</section>"
    )
    sections.append(system_cost_table())
    output = BUILD / "diesel_sensitivity.html"
    runs = escape((BUILD / "runs.txt").read_text(encoding="utf-8"))
    output.write_text(
        """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Diesel sensitivity: oil price scenarios</title>
<style>
body { max-width: 52rem; margin: 2rem auto; padding: 0 1rem; font: 1rem/1.5 system-ui; }
section { margin-block: 2rem; }
img { display: block; width: 100%; }
table { border-collapse: collapse; }
th, td { padding: .3rem .8rem; border-bottom: 1px solid #ccc; text-align: left; }
td { text-align: right; }
</style>
<h1>Diesel sensitivity: oil price scenarios</h1>
<p>Latest completed, postprocessed runs:</p>
""" + f"<pre>{runs}</pre>\n" + "\n".join(sections) + "\n</html>\n",
        encoding="utf-8",
    )
    print(output)


if __name__ == "__main__":
    main()
