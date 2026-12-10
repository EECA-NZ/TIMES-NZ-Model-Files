"""Build the calibration report page and its full CSV from the two resolved inputs."""

import html

import numpy as np
import pandas as pd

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
ROUNDING_TOLERANCE_PJ = 1e-6  # first pass; raise if matches show as differences


def build_calibration(inputs):
    """Return the fine-grain table of observed and both inputs' demand, in PJ."""
    sectors, fuels = load_concordances()
    observed = load_observed()
    mapped = {}
    for scenario, role in zip(SCENARIOS, ROLES):
        model = load_model_demand(inputs[role])
        # Only observed years are compared, so labels used only in other years are irrelevant.
        model = model[model.Period.isin(observed.Year)]
        try:
            mapped[scenario] = map_model_demand(model, sectors, fuels)
        except ValueError as error:
            raise ValueError(f"{inputs[role]['label']}: {error}") from error
    return calibration_table(observed, mapped)


def _highlight_2023(table_html, periods):
    """Tag the body rows for 2023 with a CSS class; body rows follow the periods' order."""
    head, body = table_html.split("<tbody>")
    first, *rows = body.split("<tr>")
    tagged = [
        f'<tr class="year-2023">{row}' if period == 2023 else f"<tr>{row}"
        for row, period in zip(rows, periods)
    ]
    return f"{head}<tbody>{first}{''.join(tagged)}"


def _detail_accordion(detail, scenario, label):
    """Sector x fuel rows for one scenario that miss MBIE, largest absolute diff first."""
    diff = f"{scenario} Diff"
    rows = detail[detail[diff].abs() > ROUNDING_TOLERANCE_PJ]
    rows = rows.iloc[
        np.lexsort((-rows[diff].abs().to_numpy(), rows.Period.to_numpy()))
    ]  # year ascending, then largest absolute delta first
    rows = rows[[*KEYS[1:], "Period", "Observed", scenario, diff, f"{scenario} %"]]
    rows.columns = [*KEYS[1:], "Period", "Observed", "Model", "Delta", "% difference"]
    table = (
        _highlight_2023(
            rows.to_html(
                index=False,
                border=0,
                float_format=lambda v: f"{v:,.4f}",
                formatters={
                    "% difference": lambda v: f"{v:.2f}%" if pd.notna(v) else "N/A"
                },
            ),
            rows.Period,
        )
        if len(rows)
        else "<p>All rows match MBIE within rounding tolerance.</p>"
    )
    return (
        f"<details><summary>Detailed differences ({html.escape(label)})</summary>"
        f'<div class="table-scroll detail-scroll">{table}</div></details>'
    )


def _fmt(value, spec, suffix=""):
    return f"{value:{spec}}{suffix}" if pd.notna(value) else "N/A"


def _cells(part, column, diff_column=None):
    """Formatted values for one summary row.

    With diff_column, `column` is a % row and shows '-' where the PJ difference
    is within rounding tolerance.
    """
    if diff_column is None:
        return [_fmt(v, ",.2f") for v in part[column]]
    close = part[diff_column].abs() <= ROUNDING_TOLERANCE_PJ
    return [
        "-" if match else _fmt(v, "+.1f", "%") for v, match in zip(part[column], close)
    ]


def _summary_table(part, labels):
    """Years as columns; observed, then each scenario's value and % difference."""
    rows = [
        ("Observed (MBIE, gross PJ)", "Observed", None, True),
        (labels[0], SCENARIOS[0], None, False),
        (
            f"{labels[0]} difference (%)",
            f"{SCENARIOS[0]} %",
            f"{SCENARIOS[0]} Diff",
            False,
        ),
        (labels[1], SCENARIOS[1], None, False),
        (
            f"{labels[1]} difference (%)",
            f"{SCENARIOS[1]} %",
            f"{SCENARIOS[1]} Diff",
            False,
        ),
    ]
    part = part.sort_values("Period")
    years = "".join(f"<th>{year}</th>" for year in part.Period)
    body = ""
    for name, column, diff_column, bold in rows:
        cells = "".join(f"<td>{c}</td>" for c in _cells(part, column, diff_column))
        name = html.escape(name)
        name = f"<strong>{name}</strong>" if bold else name
        body += f'<tr><th scope="row">{name}</th>{cells}</tr>'
    return (
        '<div class="table-scroll"><table>'
        f"<thead><tr><th></th>{years}</tr></thead><tbody>{body}</tbody></table></div>"
    )


def _group_tables(table, labels):
    """Per sector group: the summary table, then a detailed differences accordion each."""
    summary = summarise(table, ["SectorGroup"], SCENARIOS)
    detail = summarise(table, KEYS, SCENARIOS)
    return {
        group: _summary_table(part, labels)
        + "".join(
            _detail_accordion(detail[detail.SectorGroup == group], scenario, label)
            for scenario, label in zip(SCENARIOS, labels)
        )
        for group, part in summary.groupby("SectorGroup")
    }


def render_calibration_page(table, labels):
    """One calibration page with a '<group> demand' section per sector group."""
    links, sections = "", ""
    for number, (group, content) in enumerate(_group_tables(table, labels).items()):
        key, title = f"calibration_{number}", html.escape(f"{group} demand")
        links += f'<a href="#{key}">{title}</a>'
        sections += (
            f'<section id="{key}" class="report-section"><h2>{title}</h2>'
            f"{content}</section>"
        )
    return (
        '<div id="calibration" class="page section-page">'
        '<nav aria-label="Calibration sections"><strong>Page contents</strong>'
        f'{links}</nav><div class="page-content">'
        "<p>Annual demand compared with the MBIE energy balance (gross PJ). "
        "Comparisons are made at the <code>CalibrationSector</code> level, which is the highest "
        "level of sectoral detail shared by TIMES-NZ and the MBIE balance tables. "
        "Individual differences are listed under each summary table."
        "<br><br>"
        "Transport data includes international demand for aviation and shipping."
        f"</p>{sections}</div></div>"
    )
