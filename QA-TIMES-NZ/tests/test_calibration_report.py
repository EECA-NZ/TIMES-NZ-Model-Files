"""Unit tests for the calibration report layout, using fake data."""

import pandas as pd

from qa_times_nz.calibration.compare import KEYS, summarise
from qa_times_nz.calibration.report import SCENARIOS, _detail_accordion, _group_tables

TABLE = pd.DataFrame(
    {
        "SectorGroup": ["Industry", "Industry", "Transport"],
        "CalibrationSector": ["Food", "Food", "Road"],
        "CalibrationFuel": ["Coal", "Coal", "Petrol"],
        "Period": [2023, 2024, 2023],
        "Observed": [10.0, 20.0, 5.0],
        "Baseline": [11.0, 20.0, 5.0],
        "Candidate": [12.0, 18.0, 0.0],
    }
)


def test_group_tables_have_years_as_columns_and_rows_in_requested_order():
    tables = _group_tables(TABLE, ["Old", "New"])
    assert list(tables) == ["Industry", "Transport"]
    industry = tables["Industry"].split("</table>")[0]
    assert industry.index("2023") < industry.index("2024")
    order = [
        "<strong>Observed",
        "Old</th>",
        "Old difference",
        "New</th>",
        "New difference",
    ]
    positions = [industry.index(text) for text in order]
    assert positions == sorted(positions)
    assert "+10.0%" in industry and "-10.0%" in industry


def test_detail_accordion_sorts_by_year_then_absolute_delta_with_plain_column_names():
    table = pd.DataFrame(
        {
            "SectorGroup": ["Industry"] * 3,
            "CalibrationSector": ["Food", "Food", "Dairy"],
            "CalibrationFuel": ["Coal", "Coal", "Coal"],
            "Period": [2024, 2023, 2023],
            "Observed": [10.0, 10.0, 10.0],
            "Baseline": [10.0, 10.0, 10.0],
            "Candidate": [30.0, 11.0, 5.0],  # deltas: +20 (2024), +1 and -5 (2023)
        }
    )
    industry = summarise(table, KEYS, SCENARIOS)
    html = _detail_accordion(industry, "Candidate", "New")
    assert "Detailed differences (New)" in html
    for name in ["Observed", "Model", "Delta", "% difference"]:
        assert f"<th>{name}</th>" in html
    order = [
        html.index(text)
        for text in ["<td>-5.0000</td>", "<td>1.0000</td>", "<td>20.0000</td>"]
    ]
    assert order == sorted(order)


def test_detail_accordion_leaves_out_rows_that_match_within_tolerance():
    table = TABLE.assign(Candidate=[10.0, 25.0, 5.0])  # Industry 2023 matches exactly
    industry = summarise(table, KEYS, SCENARIOS).query("SectorGroup == 'Industry'")
    html = _detail_accordion(industry, "Candidate", "New")
    assert "<td>2024</td>" in html and "<td>2023</td>" not in html
    assert "<td>25.00%</td>" in html
    assert 'class="year-2023"' not in html  # only 2024 is left here


def test_detail_accordion_tags_2023_rows():
    table = TABLE.assign(Candidate=[12.0, 25.0, 0.0])
    industry = summarise(table, KEYS, SCENARIOS).query("SectorGroup == 'Industry'")
    html = _detail_accordion(industry, "Candidate", "New")
    assert html.count('<tr class="year-2023">') == 1
    assert html.index('<tr class="year-2023">') < html.index("<td>2023</td>")
    matched = summarise(TABLE, KEYS, SCENARIOS).assign(**{"Candidate Diff": 0.0})
    assert "match MBIE" in _detail_accordion(matched, "Candidate", "New")


def test_summary_percentages_show_dash_when_matching_within_tolerance():
    table = TABLE.assign(Candidate=[10.0, 25.0, 5.0])  # Industry 2023 matches
    html = _group_tables(table, ["Old", "New"])["Industry"]
    assert "<td>-</td>" in html and "<td>+25.0%</td>" in html
