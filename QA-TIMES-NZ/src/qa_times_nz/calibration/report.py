"""Build the calibration report page and its full CSV from the two resolved inputs."""

import html

from qa_times_nz.calibration.compare import (
    KEYS,
    calibration_table,
    map_model_demand,
    summarise,
)
from qa_times_nz.calibration.inputs import (
    load_concordances,
    load_model_demand,
    load_observed,
)

ROLES = ["baseline", "candidate"]
SCENARIOS = ["Baseline", "Candidate"]  # internal column names, shown as input labels
VIEWS = [
    ("calibration_groups", "Sector group totals", ["SectorGroup"]),
    (
        "calibration_group_fuels",
        "Sector group by fuel",
        ["SectorGroup", "CalibrationFuel"],
    ),
    ("calibration_sectors", "Sector totals", ["SectorGroup", "CalibrationSector"]),
]


def build_calibration(inputs):
    """Return the fine-grain table of observed and both inputs' demand, in PJ."""
    sectors, fuels = load_concordances()
    mapped = {}
    for scenario, role in zip(SCENARIOS, ROLES):
        try:
            mapped[scenario] = map_model_demand(
                load_model_demand(inputs[role]), sectors, fuels
            )
        except ValueError as error:
            raise ValueError(f"{inputs[role]['label']}: {error}") from error
    return calibration_table(load_observed(), mapped)


def full_table(table):
    """The complete sector x fuel comparison, for the CSV beside the report."""
    return summarise(table, KEYS, SCENARIOS)


def _html_table(frame, labels):
    names = dict(zip(SCENARIOS, labels))
    columns = {
        column: next(
            (column.replace(s, names[s]) for s in SCENARIOS if s in column), column
        )
        for column in frame
    }
    columns["Period"] = "Year"
    columns["Observed"] = "Observed (MBIE, net PJ)"
    return (
        '<div class="table-scroll">'
        + frame.rename(columns=columns).to_html(
            index=False, border=0, float_format=lambda value: f"{value:,.2f}"
        )
        + "</div>"
    )


def render_calibration_page(table, labels):
    """One page of summary views; the largest misses are listed first in each."""
    links = "".join(
        f'<a href="#{key}">{html.escape(title)}</a>' for key, title, _ in VIEWS
    )
    sections = "".join(
        f'<section id="{key}" class="report-section"><h2>{html.escape(title)}</h2>'
        f"{_html_table(summarise(table, keys, SCENARIOS), labels)}</section>"
        for key, title, keys in VIEWS
    )
    return (
        '<div id="calibration" class="page section-page">'
        '<nav aria-label="Calibration sections"><strong>Page contents</strong>'
        f'{links}</nav><div class="page-content">'
        "<p>Annual demand compared with the MBIE energy balance (net PJ). "
        "Diff is input minus MBIE. The NoDetail sector is a lumped industry block "
        "that is only checked at sector group level. "
        "The full sector by fuel table is in the calibration CSV beside this report."
        f"</p>{sections}</div></div>"
    )
