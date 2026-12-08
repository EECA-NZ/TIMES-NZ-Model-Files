import json

import pandas as pd
import pytest

from solve_times_nz import postprocessing
from solve_times_nz.postprocessing import (
    _annual_periods,
    _scenario_name,
    batteries,
    battery_flows,
    carbon_costs,
    demand_flex_flows,
    electricity_demand_by_timeslice,
    electricity_generation,
    energy_demand,
    energy_service_demand,
    energy_service_demand_by_timeslice,
    generation_by_timeslice,
    grid_capacity,
    objective_function,
    snapshot_metadata,
    technology_capacity,
    transport_capacity,
    transport_energy_demand,
    transport_energy_service_demand,
)


def test_scenario_name_uses_versioned_case_directory(tmp_path):
    assert (
        _scenario_name(
            {"scenario_name": "steady-v3.0.9"},
            tmp_path / "manifest.json",
        )
        == "steady-v3.0.9"
    )


@pytest.mark.parametrize(
    "years", [[2030, 2040], ["2030", "2040"], [2030.0, 2040.0], []]
)
def test_annual_periods_accepts_integer_years_without_changing_input(years):
    periods = pd.Series(years, name="Period")
    original = periods.copy()

    result = _annual_periods(periods)

    assert result.tolist() == ([2030, 2040] if years else [])
    assert result.dtype == "int64"
    pd.testing.assert_series_equal(periods, original)


@pytest.mark.parametrize(
    "period", ["-", "NONE", None, pd.NA, "2030.5", 2030.5, float("inf"), float("-inf")]
)
def test_annual_periods_rejects_missing_fractional_and_non_year_values(period):
    with pytest.raises(ValueError):
        _annual_periods(pd.Series([period]))


@pytest.mark.parametrize(
    "failure", [None, "calculation", "write", "period", "summary", "summary_write"]
)
def test_postprocess_marks_complete_only_after_all_writes(
    tmp_path, monkeypatch, failure
):
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "scenario_name": "steady-v3.0.9",
                "postprocessing": {"status": "completed"},
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "results.vd").touch()
    (tmp_path / "postprocessed").mkdir()
    old_output = tmp_path / "postprocessed/energy_demand.parquet"
    old_output.write_bytes(b"old flat output")
    stale_summary = tmp_path / "postprocessed/summaries/stale.parquet"
    stale_summary.parent.mkdir()
    stale_summary.write_bytes(b"old summary")
    stale_csv = stale_summary.parent / "demand/stale.csv"
    stale_csv.parent.mkdir()
    stale_csv.write_text("old CSV summary")
    snapshot = tmp_path / "postprocessed/metadata/fuel_labels.csv"
    snapshot.parent.mkdir()
    snapshot.write_text("metadata snapshot")
    frame = pd.DataFrame({"Period": ["2030"], "Value": [1.0]})
    raw = pd.DataFrame({"Period": ["2030", "-", "NONE"], "PV": [1.0, 2.0, 3.0]})
    monkeypatch.setattr(postprocessing, "read_vd", lambda _: raw.copy())
    functions = (
        "electricity_generation",
        "energy_demand",
        "energy_service_demand",
        "electricity_demand_by_timeslice",
        "energy_service_demand_by_timeslice",
        "generation_by_timeslice",
        "transport_energy_demand",
        "transport_energy_service_demand",
        "transport_capacity",
        "technology_capacity",
        "objective_function",
        "primary_energy",
        "batteries",
        "grid_capacity",
        "battery_flows",
        "demand_flex_flows",
        "emissions",
        "carbon_costs",
    )
    for name in functions:
        monkeypatch.setattr(postprocessing, name, lambda *_: frame.copy())
    monkeypatch.setattr(
        postprocessing, "objective_function", lambda *_: frame.drop(columns="Period")
    )

    monkeypatch.setattr(postprocessing, "_metadata", lambda *_: pd.DataFrame())
    monkeypatch.setattr(
        postprocessing,
        "build_summaries",
        lambda *_: {"demand/annual.csv": frame.copy()},
    )

    def fail(*_args, **_kwargs):
        raise ValueError("synthetic failure")

    if failure == "calculation":
        monkeypatch.setattr(postprocessing, "energy_demand", fail)
    if failure == "write":
        monkeypatch.setattr(pd.DataFrame, "to_parquet", fail)
    if failure == "summary":
        monkeypatch.setattr(postprocessing, "build_summaries", fail)
    if failure == "summary_write":
        write = pd.DataFrame.to_csv

        def fail_summary(dataframe, destination, **kwargs):
            if "summaries" in destination.parts:
                fail()
            return write(dataframe, destination, **kwargs)

        monkeypatch.setattr(pd.DataFrame, "to_csv", fail_summary)
    if failure == "period":
        monkeypatch.setattr(
            postprocessing, "energy_demand", lambda *_: frame.assign(Period="2030.5")
        )
    if failure:
        message = (
            "integer annual periods" if failure == "period" else "synthetic failure"
        )
        with pytest.raises(ValueError, match=message):
            postprocessing.postprocess_run(tmp_path, tmp_path)
        assert json.loads(manifest_path.read_text())["postprocessing"] == {
            "status": "running"
        }
        assert old_output.read_bytes() == b"old flat output"
        assert stale_summary.read_bytes() == b"old summary"
        assert stale_csv.read_text() == "old CSV summary"
        if failure == "summary_write":
            monkeypatch.setattr(pd.DataFrame, "to_csv", write)
            output = postprocessing.postprocess_run(tmp_path, tmp_path)
            retried = json.loads(manifest_path.read_text())["postprocessing"]
            assert retried["status"] == "completed"
            assert "summaries/demand/annual.csv" in retried["files"]
            assert not stale_summary.exists()
            assert not stale_csv.exists()
    else:
        output = postprocessing.postprocess_run(tmp_path, tmp_path)
        status = json.loads(manifest_path.read_text())["postprocessing"]
        assert status["status"] == "completed"
        assert status["completed_at"]
        assert set(status["files"]) == {
            path.relative_to(output).as_posix()
            for path in output.rglob("*")
            if path.is_file() and path.relative_to(output).parts[0] != "metadata"
        }
        assert (output / "raw_results.parquet").is_file()
        assert (output / "labelled/energy_demand.parquet").is_file()
        assert not (output / "energy_demand.parquet").exists()
        assert not stale_summary.exists()
        assert not stale_csv.exists()
        assert not (tmp_path / "postprocessed.tmp").exists()
        assert snapshot.read_text() == "metadata snapshot"
        assert "summaries/demand/annual.csv" in status["files"]
        pd.testing.assert_frame_equal(
            pd.read_csv(output / "summaries/demand/annual.csv"),
            frame.assign(Period=2030),
        )
        assert pd.read_parquet(output / "raw_results.parquet")["Period"].tolist() == [
            "2030",
            "-",
            "NONE",
        ]
        assert "Period" not in pd.read_parquet(
            output / "labelled/objective_function.parquet"
        )
        for path in (output / "labelled").glob("*.parquet"):
            if path.name != "objective_function.parquet":
                assert pd.read_parquet(path)["Period"].dtype == "int64"


def _metadata(tmp_path):
    pd.DataFrame(
        {
            "Process": ["ELC_HYD"],
            "ProcessGroup": ["Electricity generation"],
            "PlantName": ["Hydro"],
            "TechnologyGroup": ["Hydro"],
            "Technology": ["Hydro"],
        }
    ).to_csv(tmp_path / "electricity_generation_processes.csv", index=False)
    pd.DataFrame(
        {
            "Process": ["DMD"],
            "EndUse": ["Space heating"],
            "Sector": ["Residential"],
        }
    ).to_csv(tmp_path / "demand_processes.csv", index=False)
    pd.DataFrame(
        {"Commodity": ["ELC"], "Fuel": ["Electricity"], "CommodityGroup": ["Energy"]}
    ).to_csv(tmp_path / "energy_commodities.csv", index=False)
    pd.DataFrame(
        {"Commodity": ["ELCCO2"], "CommodityGroup": ["Energy Emissions"]}
    ).to_csv(tmp_path / "emissions_commodities.csv", index=False)
    pd.DataFrame(
        {
            "Process": ["ELC_BAT_2H"],
            "TechnologyGroup": ["Utility-scale battery"],
            "Technology": ["Utility battery (2 hour)"],
        }
    ).to_csv(tmp_path / "battery_processes.csv", index=False)
    pd.DataFrame(
        {
            "Process": ["G_ELC_HV", "TB_ELC_NI_SI_01"],
            "TechnologyGroup": ["Electricity grid"] * 2,
            "Technology": ["Transmission", "HVDC link"],
        }
    ).to_csv(tmp_path / "grid_processes.csv", index=False)
    pd.DataFrame(
        {
            "Process": ["JD-WH_LOW-FLEX"],
            "TechnologyGroup": ["Demand flex"],
            "Technology": ["Ripple control"],
        }
    ).to_csv(tmp_path / "demand_flex_processes.csv", index=False)
    pd.DataFrame({"commname": ["DMDOUT"], "csets": ["DEM"], "unit": ["PJ"]}).to_csv(
        tmp_path / "commodity_units.csv", index=False
    )
    pd.DataFrame(
        {"TimeSlice": ["ANNUAL", "SUM-WK-D"], "YearFraction": [1.0, 0.5]}
    ).to_csv(tmp_path / "timeslices.csv", index=False)


def test_core_outputs_apply_prep_metadata(tmp_path):
    _metadata(tmp_path)
    results = pd.DataFrame(
        {
            "Attribute": [
                "VAR_FOut",
                "VAR_FIn",
                "VAR_FOut",
                "VAR_Cap",
                "VAR_FIn",
                "VAR_FOut",
            ],
            "Process": [
                "ELC_HYD",
                "ELC_HYD",
                "ELC_HYD",
                "ELC_HYD",
                "DMD",
                "DMD",
            ],
            "Commodity": ["ELC", "ELC", "ELCCO2", "-", "ELC", "DMDOUT"],
            "PV": [3.0, 2.0, 1.0, 4.0, 2.0, 1.0],
            "Scenario": ["steady-v3.0.9"] * 6,
            "Region": ["NI"] * 6,
            "Vintage": [2023] * 6,
            "TimeSlice": ["ANNUAL"] * 6,
            "Period": [2023] * 6,
        }
    )

    generation = electricity_generation(results, tmp_path)
    demand = energy_demand(results, tmp_path)
    service = energy_service_demand(results, tmp_path)

    assert generation[["Variable", "Unit", "Value"]].to_dict("records") == [
        {"Variable": "Electricity generation", "Unit": "PJ", "Value": 3.0},
        {"Variable": "Electricity fuel use", "Unit": "PJ", "Value": 2.0},
        {
            "Variable": "Electricity generation emissions",
            "Unit": "kt CO2e",
            "Value": 1.0,
        },
        {"Variable": "Electricity generation capacity", "Unit": "GW", "Value": 4.0},
    ]
    assert demand[["Variable", "Unit", "Value"]].to_dict("records") == [
        {"Variable": "Energy demand", "Unit": "PJ", "Value": 2.0}
    ]
    assert service[["Variable", "Unit", "Value"]].to_dict("records") == [
        {"Variable": "Energy service demand", "Unit": "PJ", "Value": 1.0}
    ]


def test_demand_timeslice_outputs_use_prep_year_fractions(tmp_path):
    _metadata(tmp_path)
    pd.DataFrame({"Process": ["OLD_FEEDER"], "Commodity": ["Electricity"]}).to_csv(
        tmp_path / "distribution_processes.csv", index=False
    )
    results = pd.DataFrame(
        {
            "Attribute": ["VAR_FIn", "VAR_FOut"] * 2,
            "Process": ["DMD"] * 4,
            "Commodity": ["ELC", "DMDOUT"] * 2,
            "PV": [1.0, 2.0] * 2,
            "Scenario": ["steady-v3.0.9"] * 4,
            "Region": ["NI"] * 4,
            "Vintage": [2023, 2023, 2024, 2024],
            "TimeSlice": ["SUM-WK-D"] * 4,
            "Period": [2023, 2023, 2024, 2024],
        }
    )

    electricity = electricity_demand_by_timeslice(results, tmp_path)
    service = energy_service_demand_by_timeslice(results, tmp_path)

    expected_gw = 277.777777778 / (0.5 * 24 * 365)
    assert electricity[["Variable", "Unit", "Value"]].to_dict("records") == [
        {
            "Variable": "Average output",
            "Unit": "GW",
            "Value": pytest.approx(expected_gw),
        }
    ]
    assert service[["Variable", "Unit", "Value"]].to_dict("records") == [
        {
            "Variable": "Average output",
            "Unit": "GW",
            "Value": pytest.approx(2 * expected_gw),
        }
    ]


@pytest.mark.parametrize("vehicle_slice", ["ANNUAL", "SUM-WK-D"])
def test_road_charging_timeslices_count_grid_input_once(tmp_path, vehicle_slice):
    _metadata(tmp_path)
    pd.DataFrame(
        [
            ("EV", "Road Transport", "Bus", "High"),
            ("LEGACY_EV", "Road Transport", "Car", "Low"),
        ],
        columns=["Process", "Sector", "EndUse", "Utilisation"],
    ).to_csv(tmp_path / "demand_processes.csv", index=False)
    pd.DataFrame(
        {"Commodity": ["GRID_ELC", "BUS_ELC"], "Fuel": ["Electricity"] * 2}
    ).to_csv(tmp_path / "energy_commodities.csv", index=False)
    pd.DataFrame(
        [("CHARGER", "GRID_ELC", "BUS_ELC", "Bus charging")],
        columns=[
            "Process",
            "TimesliceInputCommodity",
            "TimesliceOutputCommodity",
            "TimesliceLabel",
        ],
    ).to_csv(tmp_path / "distribution_processes.csv", index=False)
    results = pd.DataFrame(
        [
            ("VAR_FIn", "LEGACY_EV", "GRID_ELC", "SUM-WK-D", 2023, 1.0),
            ("VAR_FIn", "LEGACY_EV", "GRID_ELC", "SUM-WK-D", 2024, 1.0),
            ("VAR_FIn", "EV", "BUS_ELC", vehicle_slice, 2024, 2.0),
            ("VAR_FIn", "CHARGER", "GRID_ELC", "SUM-WK-D", 2024, 2.0),
            ("VAR_FOut", "CHARGER", "BUS_ELC", "SUM-WK-D", 2024, 2.0),
            ("VAR_FIn", "CHARGER", "OTHER_FUEL", "SUM-WK-D", 2024, 3.0),
        ],
        columns=["Attribute", "Process", "Commodity", "TimeSlice", "Period", "PV"],
    )

    sliced = electricity_demand_by_timeslice(results, tmp_path).set_index("Process")
    gw_per_pj = 277.777777778 / (0.5 * 24 * 365)
    assert sliced["Value"].to_dict() == pytest.approx(
        {"LEGACY_EV": gw_per_pj, "CHARGER": 2 * gw_per_pj}
    )
    assert sliced.loc["CHARGER", "EndUse"] == "Bus charging"
    assert set(sliced["Period"]) == {2024}
    assert energy_demand(results, tmp_path).set_index("Process").loc[
        "EV", ["Utilisation", "Value"]
    ].tolist() == ["High", 2.0]

    if vehicle_slice == "ANNUAL":
        without_grid_input = results.drop(index=3)
        with pytest.raises(ValueError, match="must not use the ANNUAL timeslice"):
            electricity_demand_by_timeslice(without_grid_input, tmp_path)


def test_generation_by_timeslice_uses_prep_year_fractions(tmp_path):
    _metadata(tmp_path)
    results = pd.DataFrame(
        {
            "Attribute": ["VAR_FOut"] * 2,
            "Process": ["ELC_HYD"] * 2,
            "Commodity": ["ELC"] * 2,
            "PV": [1.0, 2.0],
            "Scenario": ["steady-v3.0.9"] * 2,
            "Region": ["NI"] * 2,
            "Vintage": [2023, 2024],
            "TimeSlice": ["SUM-WK-D"] * 2,
            "Period": [2023, 2024],
        }
    )

    result = generation_by_timeslice(results, tmp_path)

    expected_gw = 2 * 277.777777778 / (0.5 * 24 * 365)
    assert result[["Variable", "Unit", "Value"]].to_dict("records") == [
        {
            "Variable": "Average output",
            "Unit": "GW",
            "Value": pytest.approx(expected_gw),
        }
    ]


def test_transport_capacity_and_objective_outputs_use_prep_metadata(tmp_path):
    _metadata(tmp_path)
    pd.DataFrame(
        {
            "ProcessGroup": ["Demand", "Demand"],
            "Process": ["DMD", "T_C_CAR_LOW"],
            "CommodityOut": ["DMDOUT", "T_C_CAR"],
            "SectorGroup": ["Residential", "Transport"],
            "Sector": ["Residential", "Road Transport"],
            "EnduseGroup": ["Space heating", "Light vehicles"],
            "EndUse": ["Space heating", "Light vehicles"],
            "TechnologyGroup": ["Heating", "Battery Electric Vehicle"],
            "Technology": ["Electric resistance", "Battery Electric Vehicle"],
            "Utilisation": [None, "Low"],
        }
    ).to_csv(tmp_path / "demand_processes.csv", index=False)
    pd.DataFrame({"Commodity": ["T_C_CAR"]}).to_csv(
        tmp_path / "demand_commodities.csv", index=False
    )
    pd.DataFrame(
        {
            "commname": ["DMDOUT", "T_C_CAR"],
            "csets": ["DEM", "DEM"],
            "unit": ["PJ", "BVkm"],
        }
    ).to_csv(tmp_path / "commodity_units.csv", index=False)
    pd.DataFrame(
        {"techname": ["DMD"], "sets": ["DMD"], "tact": ["PJ"], "tcap": ["GW"]}
    ).to_csv(tmp_path / "process_units.csv", index=False)
    results = pd.DataFrame(
        {
            "Attribute": ["VAR_FIn", "VAR_FOut", "VAR_Cap", "VAR_Cap", "ObjZ"],
            "Process": ["T_C_CAR_LOW", "T_C_CAR_LOW", "T_C_CAR_LOW", "DMD", "-"],
            "Commodity": ["ELC", "T_C_CAR", "-", "-", "-"],
            "PV": [2.0, 3.0, 4.0, 5.0, 1_500.0],
            "Scenario": ["steady-v3.0.9"] * 5,
            "Region": ["NI"] * 5,
            "Vintage": [2024] * 5,
            "TimeSlice": ["SUM-WK-D"] * 5,
            "Period": [2024] * 5,
        }
    )

    results = pd.concat(
        [results, results.iloc[[1]].assign(Process="DMD", Commodity="DMDOUT", PV=6.0)],
        ignore_index=True,
    )

    service = energy_service_demand(results, tmp_path)
    assert service[["Commodity", "Unit", "Value"]].to_dict("records") == [
        {"Commodity": "DMDOUT", "Unit": "PJ", "Value": 6.0}
    ]
    transport_service = transport_energy_service_demand(results, tmp_path)
    assert transport_service[["Commodity", "Unit", "Value"]].to_dict("records") == [
        {"Commodity": "T_C_CAR", "Unit": "BVkm", "Value": 3.0}
    ]
    assert len(transport_energy_demand(results, tmp_path)) == 1
    assert transport_capacity(results, tmp_path)["Unit"].tolist() == ["000vehicles"]
    assert technology_capacity(results, tmp_path)["Unit"].tolist() == ["GW"]
    assert objective_function(results)["Value"].tolist() == [1.5]


@pytest.mark.parametrize("period", [2030, "2030"])
def test_carbon_costs_preserve_measure_names_units_and_values(period):
    results = pd.DataFrame(
        {
            "Scenario": ["steady-v3.0.9"] * 3,
            "Period": [period] * 3,
            "Region": ["NI"] * 3,
            "Commodity": ["TOTCO2"] * 3,
            "Attribute": ["VAR_FOut", "VAR_FOut", "Cost_Comx"],
            "PV": [60.0, 40.0, 5.0],
        }
    )

    result = carbon_costs(results)

    assert result[["Variable", "Unit", "Value"]].to_dict("records") == [
        {"Variable": "Total CO2 emissions", "Unit": "kt CO2", "Value": 100.0},
        {"Variable": "Carbon cost", "Unit": "Mio NZD", "Value": 5.0},
        {"Variable": "Carbon price", "Unit": "NZD/t CO2", "Value": 50.0},
    ]
    assert (
        result[["Scenario", "Period", "Region", "Commodity"]].to_dict("records")
        == [
            {
                "Scenario": "steady-v3.0.9",
                "Period": 2030,
                "Region": "NI",
                "Commodity": "TOTCO2",
            }
        ]
        * 3
    )


def test_snapshot_metadata_copies_csvs_once(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    (source / "labels.csv").write_text("Code\nA\n", encoding="utf-8")
    (source / "energy_commodities.csv").write_text(
        "Commodity,Fuel,Renewable\nBIM,Biomethane,Renewable\n", encoding="utf-8"
    )
    run_dir = tmp_path / "run"

    snapshot = snapshot_metadata(source, run_dir)
    (source / "labels.csv").write_text("Code\nB\n", encoding="utf-8")

    assert snapshot == run_dir / "postprocessed/metadata"
    assert (snapshot / "labels.csv").read_text(encoding="utf-8") == "Code\nA\n"
    assert pd.read_csv(snapshot / "energy_commodities.csv")["Renewable"].tolist() == [
        "Renewable"
    ]


@pytest.mark.parametrize("period", [None, "2030.5", "NONE"])
def test_carbon_costs_rejects_invalid_periods_before_grouping(period):
    results = pd.DataFrame(
        {"Commodity": ["TOTCO2"], "Attribute": ["VAR_FOut"], "Period": [period]}
    )
    with pytest.raises(ValueError):
        carbon_costs(results)


@pytest.mark.parametrize(
    "function",
    [
        electricity_demand_by_timeslice,
        energy_service_demand_by_timeslice,
        generation_by_timeslice,
    ],
)
def test_timeslice_outputs_validate_periods_before_removing_base_year(
    function, monkeypatch, tmp_path
):
    frame = pd.DataFrame(
        {
            "Period": ["2023.5"],
            "Attribute": ["VAR_FIn"],
            "Process": ["DMD"],
            "Commodity": ["ELC"],
            "Variable": ["Electricity generation"],
            "Fuel": ["Electricity"],
            "TimeSlice": ["SUM-WK-D"],
        }
    )
    for name in ["energy_demand", "energy_service_demand", "electricity_generation"]:
        monkeypatch.setattr(postprocessing, name, lambda *_: frame.copy())
    monkeypatch.setattr(
        postprocessing, "_timeslice_average", lambda data, _: data.copy()
    )
    with pytest.raises(ValueError, match="integer annual periods"):
        function(frame, tmp_path)


def test_batteries_publish_legacy_capacity_and_flow_outputs(tmp_path):
    _metadata(tmp_path)
    data = pd.DataFrame(
        {
            "Attribute": ["VAR_Cap", "VAR_FIn", "VAR_FOut"],
            "Process": ["ELC_BAT_2H"] * 3,
            "Commodity": ["-", "ELC", "ELC"],
            "PV": [1.2, 0.8, 0.6],
            "Scenario": ["steady-v3.0.9"] * 3,
            "Region": ["NI"] * 3,
            "Period": [2030] * 3,
            "TimeSlice": ["ANNUAL"] * 3,
            "Vintage": [2029] * 3,
        }
    )

    capacity = batteries(data, tmp_path)
    flows = battery_flows(data, tmp_path)

    assert capacity[["Technology", "Variable", "Unit", "Value"]].to_dict("records") == [
        {
            "Technology": "Utility battery (2 hour)",
            "Variable": "Capacity",
            "Unit": "GW",
            "Value": 1.2,
        },
    ]
    assert flows[["Technology", "Variable", "Unit", "Value"]].to_dict("records") == [
        {
            "Technology": "Utility battery (2 hour)",
            "Variable": "Battery charging",
            "Unit": "PJ",
            "Value": 0.8,
        },
        {
            "Technology": "Utility battery (2 hour)",
            "Variable": "Battery discharging",
            "Unit": "PJ",
            "Value": 0.6,
        },
    ]


def test_grid_capacity_keeps_islands_and_drops_unlabelled_processes(tmp_path):
    _metadata(tmp_path)
    data = pd.DataFrame(
        {
            "Attribute": ["VAR_Cap"] * 3,
            "Process": ["G_ELC_HV", "G_ELC_HV", "ELC_HYD"],
            "Commodity": ["-"] * 3,
            "PV": [5.0, 2.5, 9.0],
            "Scenario": ["steady-v3.0.9"] * 3,
            "Region": ["NI", "SI", "NI"],
            "Period": [2030] * 3,
            "TimeSlice": ["ANNUAL"] * 3,
            "Vintage": ["-"] * 3,
        }
    )
    capacity = grid_capacity(data, tmp_path)
    assert capacity[["Technology", "Region", "Unit", "Value"]].to_dict("records") == [
        {"Technology": "Transmission", "Region": "NI", "Unit": "GW", "Value": 5.0},
        {"Technology": "Transmission", "Region": "SI", "Unit": "GW", "Value": 2.5},
    ]


def test_demand_flex_flows_publish_legacy_labels(tmp_path):
    _metadata(tmp_path)
    data = pd.DataFrame(
        {
            "Attribute": ["VAR_FIn", "VAR_FOut"],
            "Process": ["JD-WH_LOW-FLEX"] * 2,
            "Commodity": ["JD-HWATER_C-WH_LOW"] * 2,
            "PV": [0.8, 0.6],
            "Scenario": ["steady-v3.0.9"] * 2,
            "Region": ["NI"] * 2,
            "Period": [2030] * 2,
            "TimeSlice": ["SUM-WK-D"] * 2,
            "Vintage": [2029] * 2,
        }
    )

    result = demand_flex_flows(data, tmp_path)

    assert result[["Variable", "Technology", "Unit", "Value"]].to_dict("records") == [
        {
            "Variable": "Demand flex input",
            "Technology": "Ripple control",
            "Unit": "PJ",
            "Value": 0.8,
        },
        {
            "Variable": "Demand flex output",
            "Technology": "Ripple control",
            "Unit": "PJ",
            "Value": 0.6,
        },
    ]


def test_emissions_exclude_international_transport(tmp_path):
    pd.DataFrame(
        {"Commodity": ["TRACO2"], "CommodityGroup": ["Energy Emissions"]}
    ).to_csv(tmp_path / "emissions_commodities.csv", index=False)
    pd.DataFrame(
        {
            "Process": ["T_DOM", "T_INT"],
            "EndUse": ["Domestic Aviation", "International Aviation"],
            "Sector": ["Air Transport"] * 2,
        }
    ).to_csv(tmp_path / "demand_processes.csv", index=False)
    for name in ("electricity_generation_processes", "primary_production_processes"):
        pd.DataFrame({"Process": []}).to_csv(tmp_path / f"{name}.csv", index=False)
    results = pd.DataFrame(
        {
            "Attribute": ["VAR_FOut"] * 2,
            "Process": ["T_DOM", "T_INT"],
            "Commodity": ["TRACO2"] * 2,
            "PV": [1.0, 5.0],
        }
    )
    result = postprocessing.emissions(results, tmp_path)
    assert result["Process"].tolist() == ["T_DOM"]
