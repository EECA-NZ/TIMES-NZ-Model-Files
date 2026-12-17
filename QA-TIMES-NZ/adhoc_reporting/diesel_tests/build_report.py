"""Compile the exported charts into one self-contained HTML report."""

from base64 import b64encode
from html import escape
from pathlib import Path

BUILD = Path(__file__).resolve().parent / "build"


def main():
    """Embed the SVGs in report order without rerunning the analysis."""
    sections = []
    for filename, title, note in [
        (
            "crude_prices.svg",
            "Input crude oil prices",
            "WEO 2026 CPS (Current Policies Scenario) and the custom EECA SHOCK "
            "path are shown for price comparison only. Neither has a run below.",
        ),
        (
            "emissions.svg",
            "Total modelled emissions",
            "National modelled emissions by period, in Mt CO2e.",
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
        image = b64encode((BUILD / filename).read_bytes()).decode("ascii")
        caption = f"<p>{note}</p>" if note else ""
        sections.append(
            f"<section><h2>{title}</h2>{caption}"
            f'<img src="data:image/svg+xml;base64,{image}" alt="{title}"></section>'
        )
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
</style>
<h1>Diesel sensitivity: oil price scenarios</h1>
<p>Latest completed, postprocessed runs:</p>
""" + f"<pre>{runs}</pre>\n" + "\n".join(sections) + "\n</html>\n",
        encoding="utf-8",
    )
    print(output)


if __name__ == "__main__":
    main()
