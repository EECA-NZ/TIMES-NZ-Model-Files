"""Unit tests for calibration loaders, using small fake files."""

import pytest

from qa_times_nz.calibration.inputs import load_concordances, load_observed

OBSERVED = (
    "SectorGroup,CalibrationSector,CalibrationFuel,Year,Unit,Value\n"
    "Residential,Residential,Coal,2023,Gross PJ,1.5\n"
    "Residential,Residential,Coal,2022,Gross PJ,2.0\n"
)


def write(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8-sig")
    return path


def test_load_observed_reads_typed_rows(tmp_path):
    frame = load_observed(write(tmp_path, "obs.csv", OBSERVED))
    assert frame.Year.tolist() == [2023, 2022]
    assert frame.Value.sum() == 3.5


@pytest.mark.parametrize(
    "text",
    [
        OBSERVED + "Residential,Residential,Coal,2023,Gross PJ,9\n",  # duplicate key
        OBSERVED + "Residential,Residential,Gas,2023,Net PJ,9\n",  # two units
        OBSERVED.replace("Coal,2022", ",2022"),  # blank label
        OBSERVED.replace(",Unit", ",Units"),  # missing column
    ],
)
def test_load_observed_rejects_bad_files(tmp_path, text):
    with pytest.raises(ValueError):
        load_observed(write(tmp_path, "obs.csv", text))


def test_load_concordances_rejects_duplicate_model_sector(tmp_path):
    write(
        tmp_path,
        "times_sector_calibration.csv",
        "SectorGroup,Sector,CalibrationSector\nA,S,X\nA,S,Y\n",
    )
    write(tmp_path, "times_fuel_calibration.csv", "Fuel,CalibrationFuel\nCoal,Coal\n")
    with pytest.raises(ValueError, match="Duplicate"):
        load_concordances(tmp_path)
