"""
doit build file for PREPARE-TIMES-NZ
====================================

This is the build recipe (doit) for PREPARE-TIMES-NZ. It orchestrates raw data
extraction -> baseyear calibration -> scenario growth -> VEDA artefacts.

Expected directories (under DATA_INTERMEDIATE):
  - stage_0_config/
  - stage_1_input_data/
  - stage_2_baseyear_data/
  - stage_3_scenario_data/
  - stage_4_veda_format/

Run:
    doit            # execute everything required for the VEDA workbooks
    doit list       # list all defined tasks
    doit clean      # remove generated artefacts

Pipeline stages
--------------
* Stage-0: TOML -> explicit 'stage_0_config/'
* Stage-1: raw extractions -> 'stage_1_input_data/'
* Stage-2: base-year calculations -> 'stage_2_baseyear_data/'
* Stage-3: scenario growth assumptions -> 'stage_3_scenario_data/'
* Stage-4: VEDA-ready CSVs + final Excel workbooks -> 'stage_4_veda_format/', 'output/'

Each task lists real CSV/parquet artefacts as 'targets' so *doit* re-runs a
step only when:
  * any of its inputs (scripts, upstream data) changed, or
  * its outputs are missing / deleted.

Note:

* The script globs contents of folders like `data_intermediate`. Keep these clean and
run `doit` twice to ensure that all output data is picked up.

* Not all output files are listed for each script - only key / sentinel outputs.

"""

import sys
from os import PathLike
from pathlib import Path
from typing import Iterator

from prepare_times_nz.utilities.filepaths import (
    ASSUMPTIONS,
    CONCORDANCES,
    DATA_INTERMEDIATE,
    DATA_RAW,
    EXTERNAL_DATA,
    OUTPUT_LOCATION,
    PREP_LOCATION,
    STAGE_0_SCRIPTS,
    STAGE_1_SCRIPTS,
    STAGE_2_SCRIPTS,
    STAGE_3_SCRIPTS,
    STAGE_4_SCRIPTS,
)

##########################################
# Constants

# Running 'doit' runs the full chain.
DOIT_CONFIG = {
    "verbosity": 2,
    "dep_file": ".cache/doit/db",
    "default_tasks": [
        "stage_5_build_excel",
        "postprocessing_metadata",
        "postprocessing_calibration",  # observed demand read by qa-times-nz generate_qa
    ],
}

# Pattern to identify datasets
GLOB_PATTERN = "*.*"

# Intermediate data directories
S0_DIR = "stage_0_config"
S1_DIR = "stage_1_input_data"
S2_DIR = "stage_2_baseyear_data"
S3_DIR = "stage_3_scenario_data"
S4_DIR = "stage_4_veda_format"

# Active interpreter
PY = sys.executable

# Stage-0: TOML -> config_metadata.csv
CONFIG_DIR = DATA_INTERMEDIATE / S0_DIR
CONFIG_META_CSV = CONFIG_DIR / "config_metadata.csv"


##########################################
# Helpers


def _run(script: str) -> str:
    """Return a shell command that invokes *script* with the current Python.

    We generate a string instead of a list so that *doit* passes it straight to
    the shell, which keeps quoting simple and honours the active virtual-env.
    """
    return f'"{PY}" "{script}"'


def _intermediate_out(rel_path: str, *sub):
    """
    Convenience helper to construct an absolute path to an output file
    """
    return Path(DATA_INTERMEDIATE, *sub, rel_path)


def _out(rel_path: str) -> Path:
    """Absolute path for a workbook under OUTPUT_LOCATION"""
    return OUTPUT_LOCATION / rel_path


def _files_in_path(path: str | PathLike, pattern: str = GLOB_PATTERN) -> list[Path]:
    """
    Recursively list *all* files inside the given path

    Parameters
    ----------
    path : str | PathLike
        root path. Broader applicability than _files_in_stage


    Returns
    -------
    list[Path]
        Absolute ``Path`` objects for every file found.
    """
    return [p for p in path.rglob(pattern) if p.is_file()]


def _files_in_stage(
    stage_dir: str | PathLike, pattern: str = GLOB_PATTERN
) -> list[Path]:
    """
    Recursively list *all* files inside the given staging directory.

    Parameters
    ----------
    stage_dir : str | PathLike
        Directory name relative to DATA_INTERMEDIATE - e.g. S2_DIR

    Returns
    -------
    list[Path]
        Absolute ``Path`` objects for every file found.
    """
    root = DATA_INTERMEDIATE / stage_dir
    return _files_in_path(root, pattern=pattern)


##########################################
# Dependency Definitions
##########################################


# Stage-0 inputs:
STAGE_0_INPUTS = _files_in_path((DATA_RAW / "user_config"))
ASSUMPTION_INPUTS = _files_in_path(ASSUMPTIONS)
CONCORDANCE_INPUTS = _files_in_path(CONCORDANCES)


# Raw data input to stage 1

STAGE_1_INPUTS: dict[str, list[Path]] = {
    "extract_rbs_data": _files_in_path(DATA_RAW / "external_data/res_baseline_study"),
    "extract_ea_data": _files_in_path(DATA_RAW / "external_data/electricity_authority"),
    "extract_eeud": _files_in_path(DATA_RAW / "eeca_data/eeud"),
    "extract_gic_data": _files_in_path(DATA_RAW / "external_data/gic"),
    "extract_mbie_data": _files_in_path(DATA_RAW / "external_data/mbie")
    + [PREP_LOCATION / "src/prepare_times_nz/stage_1/mbie.py"],
    "extract_nrel_data": _files_in_path(DATA_RAW / "external_data/nrel"),
    "extract_snz_data": _files_in_path(DATA_RAW / "external_data/statsnz"),
    # Transport inputs
    "extract_fleet_vkt_pj_data": _files_in_path(DATA_RAW / "eeca_data/eeud")
    + _files_in_path(DATA_RAW / "external_data/mbie")
    + _files_in_path(DATA_RAW / "external_data/mot")
    + _files_in_path(DATA_RAW / "external_data/kiwirail"),
    "extract_mvr_fleet_data": _files_in_path(DATA_RAW / "external_data/nzta"),
    "extract_vkt_tertile_shares": _files_in_path(DATA_RAW / "external_data/mot"),
    "extract_vehicle_costs_data": _files_in_path(DATA_RAW / "eeca_data/eeud")
    + _files_in_path(DATA_RAW / "eeca_data/tcoe")
    + _files_in_path(DATA_RAW / "external_data/mbie")
    + _files_in_path(DATA_RAW / "external_data/mot")
    + _files_in_path(DATA_RAW / "external_data/kiwirail")
    + _files_in_path(DATA_RAW / "external_data/nrel"),
    "extract_vehicle_future_costs_data": _files_in_path(
        DATA_RAW / "external_data/nrel"
    ),
}


# Stage-1: raw -> stage_1_input_data
STAGE_1: dict[str, list[str]] = {
    "extract_eeud": ["eeud/eeud.csv"],
    "extract_ea_data": [
        "electricity_authority/emi_md.parquet",
        "electricity_authority/emi_distributed_solar.csv",
        "electricity_authority/emi_nsp_concordances.csv",
    ],
    "extract_mbie_data": [
        "mbie/gen_stack.csv",
        "mbie/energy_balance.csv",
        "mbie/unallocated_onsite_generation.csv",
        "mbie/electricity_demand_totals.csv",
        "mbie/mbie_ele_generation_gwh.csv",
        "mbie/mbie_ele_generation_pj.csv",
        "mbie/mbie_ele_only_generation.csv",
        "mbie/mbie_generation_capacity.csv",
        "mbie/mbie_gas_non_energy.csv",
        "mbie/landed_fuel_costs.csv",
        "mbie/natural_gas_forecasts.csv",
        "mbie/lpg_forecasts.csv",
        "mbie/oil_forecasts.csv",
        "mbie/contingent_reserves.csv",
    ],
    "extract_nrel_data": ["nrel/future_electricity_costs.csv"],
    "extract_rbs_data": ["res_baseline/power_demand_by_tou.parquet"],
    "extract_snz_data": ["statsnz/cpi.csv", "statsnz/cgpi.csv"],
    "extract_gic_data": ["gic/gic_production_consumption.csv"],
    "extract_mvr_fleet_data": ["fleet_vkt_pj/vehicle_counts_2023.csv"],
    "extract_fleet_vkt_pj_data": ["fleet_vkt_pj/vkt_by_vehicle_type_and_fuel_2023.csv"],
    "extract_vkt_tertile_shares": ["fleet_vkt_pj/vkt_in_utils_2023.csv"],
    "extract_vehicle_costs_data": ["vehicle_costs/vehicle_costs_by_type_fuel_2023.csv"],
}

# Specific dependencies between Stage-1 scripts
STAGE_1_DEPS: dict[str, list[str]] = {
    "extract_eeud": ["mbie/unallocated_onsite_generation.csv"],
    "extract_fleet_vkt_pj_data": [
        # extract_mvr_fleet_data's output
        "fleet_vkt_pj/vehicle_counts_2023.csv",
        # extract_mbie_data's output
        "mbie/energy_balance.csv",
    ],
    "extract_vehicle_costs_data": [
        # extract_snz_data's output
        "statsnz/cpi.csv",
        "statsnz/cgpi.csv",
    ],
    "extract_vehicle_future_costs_data": [
        # extract_vehicle_costs_data's output
        "vehicle_costs/vehicle_costs_by_type_fuel_2023.csv",
    ],
}

# Stage-2: base-year calculations
STAGE_2: dict[str, list[str]] = {
    "baseyear_electricity_generation": ["electricity/base_year_electricity_supply.csv"],
    "baseyear_industry_demand": ["industry/baseyear_industry_demand.csv"],
    "baseyear_commercial_demand": ["commercial/baseyear_commercial_demand.csv"],
    "baseyear_transport_demand": ["transport/transport_demand_2023.csv"],
    "baseyear_residential_demand": ["residential/baseyear_residential_demand.csv"],
    "baseyear_ag_forest_fish_demand": [
        "ag_forest_fish/baseyear_ag_forest_fish_demand.csv"
    ],
    "settings/load_curves": [
        "settings/load_curves/base_year_load_curve.csv",
        "settings/load_curves/transport_curves.csv",
    ],
}

# Stage-3: scenario and subres files
STAGE_3: dict[str, list[str]] = {
    "demand_projections": ["demand_projections/industrial_demand_index.csv"],
    "supply_projections": ["oil_and_gas/domestic_gas_projections.csv"],
    "oil_price_projections": ["oil_and_gas/oil_price_projections.csv"],
    "electricity/solar_prepare_epw": ["electricity/solar_af/prepared_epw/.prepared"],
    "electricity/solar_run_hourly_profiles": [
        "electricity/solar_af/hourly/all_scenarios_hourly_long.csv"
    ],
    "electricity/solar_build_curves": [
        "electricity/solar_af/timeslices/solar_availability_factors.csv",
        "electricity/renewable_curves.csv",
    ],
    # subres
    "electricity/electricity_new_gen_tech": ["electricity/future_generation_tech.csv"],
    "transport/extract_vehicle_future_costs_data": [
        "transport/vehicle_costs_by_type_fuel_projected_2023.csv"
    ],
    # scenarios
    "electricity/wem_wcm": ["wem_user_constraints/uc_wem.csv"],
    "electricity/distributed_solar_forecasts": [
        "distributed_solar/steady_distributed_solar_forecasts.csv"
    ],
}

STAGE_3_INPUTS: dict[str, list[Path]] = {
    "oil_price_projections": _files_in_path(EXTERNAL_DATA / "iea", "weo_*_crude.csv")
    + [
        EXTERNAL_DATA / "fred/usd_deflators.csv",
        PREP_LOCATION / "src/prepare_times_nz/stage_3/oil_price_projections.py",
        PREP_LOCATION / "src/prepare_times_nz/utilities/deflator.py",
    ],
    "electricity/solar_prepare_epw": _files_in_path(DATA_RAW / "external_data/niwa"),
}

STAGE_3_DEPS: dict[str, list[str]] = {
    "electricity/solar_run_hourly_profiles": ["electricity/solar_prepare_epw"],
    "electricity/solar_build_curves": ["electricity/solar_run_hourly_profiles"],
    "electricity/wem_wcm": ["electricity/solar_build_curves"],
}

DOC_TABLE_OUTPUTS = [
    PREP_LOCATION
    / "docs/source/model_methodology/electricity/tables/solar_availability_dist.csv",
    PREP_LOCATION
    / "docs/source/model_methodology/electricity/tables/solar_availability_dist_bifacial.csv",
    PREP_LOCATION
    / "docs/source/model_methodology/electricity/tables/solar_availability_utility_track.csv",
]

# Stage-4 scripts that also read stage-1 files directly
STAGE_4_DEPS: dict[str, list[str]] = {
    "create_baseyear_elc_files": ["mbie/electricity_demand_totals.csv"],
    "create_baseyear_pri_files": ["mbie/landed_fuel_costs.csv"],
    "create_scenario_oil_prices": ["mbie/landed_fuel_costs.csv"],
}

# Stage-4: VEDA-format CSVs. Sentinel target(s) per script
STAGE_4: dict[str, list[str]] = {
    # base years
    "create_baseyear_elc_files": [
        "base_year_elc/existing_tech_capacity.csv",
        "base_year_elc/statistical_difference_parameters.csv",
    ],
    "create_baseyear_demand_files": ["base_year_ind/industry_baseyear_details.csv"],
    "create_baseyear_pri_files": [
        "base_year_pri/deliverability_forecasts_2p.csv",
        "base_year_pri/imported_fuel_costs.csv",
    ],
    # new techs (subres files)
    "create_newtechs_tra_files": ["subres_tra/future_transport_processes.csv"],
    "create_newtechs_elc_files": ["subres_elc/genstack/Steady_process.csv"],
    "create_newtechs_com_files": ["subres_com/future_commercial_processes.csv"],
    "create_newtechs_agr_files": ["subres_agr/future_agriculture_processes.csv"],
    "create_newtechs_ind_files": ["subres_ind/future_industry_processes.csv"],
    # settings
    "create_settings": ["sys_settings/active_periods.csv"],
    "create_common_constraints": ["sys_settings/banned_techs.csv"],
    # scenario files
    "create_standard_scenarios": ["scen_carbon_prices/carbon_price_steady.csv"],
    "create_scenario_oil_prices": [
        "scen_oil_prices/lpg_import_costs.csv",
        "scen_oil_prices/oil_price_STEPS.csv",
        "scen_oil_prices/oil_price_NZE.csv",
        "scen_oil_prices/oil_price_ARC.csv",
        "scen_oil_prices/oil_price_SHOCK.csv",
    ],
    "create_dem_proj_files": ["scen_demand/driver_allocations.csv"],
    "create_load_curves": [
        "scen_com_fr/com_fr_industry.csv",
        "scen_com_fr/charging_commodities.csv",
        "scen_com_fr/charging_processes.csv",
        "scen_com_fr/charging_parameters.csv",
        "scen_com_fr/charging_bounds.csv",
    ],
}

# Stage-5: final Excel workbooks.
STAGE_5: dict[str, list[str]] = {
    "write_excel": [
        "SysSettings.xlsx",
        "VT_TIMESNZ_ELC.xlsx",
        "VT_TIMESNZ_TRA.xlsx",
        "SuppXLS/Scen_OilPrice_STEPS.xlsx",
        "SuppXLS/Scen_OilPrice_NZE.xlsx",
        "SuppXLS/Scen_OilPrice_ARC.xlsx",
        "SuppXLS/Scen_OilPrice_SHOCK.xlsx",
    ],
}


###############################################################################
# Stage-0: TOML -> config_metadata.csv
###############################################################################


def task_stage_0_parse_tomls():
    """User-config TOMLs -> 'config_metadata.csv' + normalised *.TOMLs.

    Returns the *doit* task dictionary expected by the runtime.  The task is
    considered *up-to-date* when 'config_metadata.csv' exists and is newer than
    **both** the raw TOMLs *and* its own Python script.
    """
    script = STAGE_0_SCRIPTS / "parse_tomls.py"
    return {
        "actions": [_run(str(script))],
        "file_dep": STAGE_0_INPUTS + [script],
        "uptodate": [False],
        "targets": [CONFIG_META_CSV],
        "clean": True,
    }


###############################################################################
# Stage-1: raw -> stage_1_input_data
###############################################################################


def task_stage_1_extract() -> Iterator[dict]:
    """Stage-1: extractor scripts (one sub-task per source)."""
    for stem, rel_outs in STAGE_1.items():
        script = STAGE_1_SCRIPTS / f"{stem}.py"
        extra_in = [_intermediate_out(p, S1_DIR) for p in STAGE_1_DEPS.get(stem, [])]
        input_files = list(STAGE_1_INPUTS.get(stem, []))
        yield {
            "name": stem,
            "actions": [_run(str(script))],
            "file_dep": [
                script,
                *input_files,
                *extra_in,
                # remove this so all raw data doesn't rerun on config change
                # *_files_in_stage(S0_DIR),
            ],
            "targets": [_intermediate_out(rel, S1_DIR) for rel in rel_outs],
            "task_dep": ["stage_0_parse_tomls"],
            "clean": True,
        }


###############################################################################
# Stage-2: base-year calculations
###############################################################################


def task_stage_2_baseyear() -> Iterator[dict]:
    """Stage-2: build calibrated base-year datasets."""
    for stem, rel_outs in STAGE_2.items():
        script = STAGE_2_SCRIPTS / f"{stem}.py"
        charging_inputs = (
            [
                PREP_LOCATION
                / "src/prepare_times_nz/stage_2/load_curves/transport_curves.py",
                DATA_RAW / "user_config/settings/time_of_day_types.csv",
            ]
            if stem == "settings/load_curves"
            else []
        )
        yield {
            "name": stem,
            "actions": [_run(str(script))],
            "file_dep": [script]
            + charging_inputs
            + _files_in_stage(S1_DIR)
            + ASSUMPTION_INPUTS
            + CONCORDANCE_INPUTS,
            "targets": [_intermediate_out(rel, S2_DIR) for rel in rel_outs],
            "task_dep": [f"stage_1_extract:{n}" for n in STAGE_1],
            "clean": True,
        }


###############################################################################
# Stage-3: scenario demand-growth calculations
###############################################################################


def task_stage_3_scenarios() -> Iterator[dict]:
    """Stage-3: derive scenario demand-growth assumptions."""
    for rel_script, rel_outs in STAGE_3.items():
        script = STAGE_3_SCRIPTS / f"{rel_script}.py"
        extra_in = [
            _intermediate_out(rel, S3_DIR)
            for dep in STAGE_3_DEPS.get(rel_script, [])
            for rel in STAGE_3[dep]
        ]
        input_files = list(STAGE_3_INPUTS.get(rel_script, []))
        yield {
            "name": rel_script.replace("/", "_"),
            "actions": [_run(str(script))],
            "file_dep": [script]
            + _files_in_stage(S1_DIR)
            + ASSUMPTION_INPUTS
            + CONCORDANCE_INPUTS
            + input_files
            + extra_in,
            "targets": [_intermediate_out(rel, S3_DIR) for rel in rel_outs],
            "task_dep": [f"stage_2_baseyear:{n}" for n in STAGE_2]
            + [
                f"stage_3_scenarios:{n.replace('/', '_')}"
                for n in STAGE_3_DEPS.get(rel_script, [])
            ],
            "clean": True,
        }


def task_stage_3_docs() -> dict:
    """Generate committed documentation tables from stage-3 solar outputs."""
    script = STAGE_3_SCRIPTS / "electricity/solar_export_doc_tables.py"
    return {
        "actions": [_run(str(script))],
        "file_dep": [script]
        + [
            _intermediate_out(
                "electricity/solar_af/timeslices/solar_availability_factors.csv", S3_DIR
            ),
            _intermediate_out(
                "electricity/solar_af/hourly/all_scenarios_hourly_long.csv", S3_DIR
            ),
        ],
        "targets": DOC_TABLE_OUTPUTS,
        "task_dep": ["stage_3_scenarios:electricity_solar_build_curves"],
    }


###############################################################################
# Stage-4: VEDA-format CSVs & Excel workbooks
###############################################################################


def task_stage_4_veda_csvs() -> Iterator[dict]:
    """Stage-4: assemble VEDA-ready CSV bundles."""
    for stem, rel_outs in STAGE_4.items():
        script = STAGE_4_SCRIPTS / f"{stem}.py"
        source_inputs = (
            [PREP_LOCATION / "src/prepare_times_nz/stage_4/transport_charging.py"]
            if stem
            in {
                "create_load_curves",
                "create_baseyear_demand_files",
                "create_newtechs_tra_files",
            }
            else []
        )
        if stem == "create_baseyear_demand_files":
            source_inputs.append(
                PREP_LOCATION / "src/prepare_times_nz/stage_4/baseyear/transport.py"
            )
        if stem in {"create_baseyear_pri_files", "create_scenario_oil_prices"}:
            source_inputs.append(
                PREP_LOCATION / "src/prepare_times_nz/stage_4/baseyear/oil_and_gas.py"
            )
        stage_1_deps = [
            _intermediate_out(p, S1_DIR) for p in STAGE_4_DEPS.get(stem, [])
        ]
        yield {
            "name": stem,
            "actions": [_run(str(script))],
            "file_dep": [script]
            + source_inputs
            + stage_1_deps
            + _files_in_stage(S3_DIR)
            + _files_in_stage(S2_DIR)
            + STAGE_0_INPUTS
            + ASSUMPTION_INPUTS
            + CONCORDANCE_INPUTS,
            "targets": [_intermediate_out(rel, S4_DIR) for rel in rel_outs],
            "task_dep": [f"stage_3_scenarios:{n.replace('/', '_')}" for n in STAGE_3]
            + ["stage_3_docs"],
            "clean": True,
        }


###############################################################################
# Stage-5: build the Excel workbooks used by VEDA
###############################################################################


def task_stage_5_build_excel():
    """Stage-5: Assemble final Excel workbooks for the VEDA GUI."""
    script = STAGE_4_SCRIPTS / "write_excel.py"
    return {
        "actions": [_run(str(script))],
        "uptodate": [False],
        "file_dep": [script]
        + STAGE_0_INPUTS
        + _files_in_stage(S4_DIR)
        + [CONFIG_META_CSV],
        "targets": [_out(rel) for rel in STAGE_5["write_excel"]],
        "task_dep": [f"stage_4_veda_csvs:{n}" for n in STAGE_4],
        "clean": True,
    }


def task_postprocessing_metadata() -> dict:
    """Publish PREP-owned reporting metadata for solver post-processing."""
    script = PREP_LOCATION / "scripts/reporting_metadata/build_demand_processes.py"
    reporting_inputs = [
        ASSUMPTIONS / "reporting/transport_demand_commodities.csv",
        ASSUMPTIONS / "reporting/transport_technology_labels.csv",
        ASSUMPTIONS / "reporting/industry_demand_overrides.csv",
        ASSUMPTIONS / "reporting/commercial_demand_overrides.csv",
    ]
    demand_inputs = [
        _intermediate_out("industry/baseyear_industry_demand.csv", S2_DIR),
        _intermediate_out("residential/baseyear_residential_demand.csv", S2_DIR),
        _intermediate_out("commercial/baseyear_commercial_demand.csv", S2_DIR),
        _intermediate_out("ag_forest_fish/baseyear_ag_forest_fish_demand.csv", S2_DIR),
        _intermediate_out("subres_ind/future_industry_process_definitions.csv", S4_DIR),
        _intermediate_out(
            "subres_com/future_commercial_process_definitions.csv", S4_DIR
        ),
        _intermediate_out(
            "subres_agr/future_agriculture_process_definitions.csv", S4_DIR
        ),
        _intermediate_out("base_year_tra/tra_process_parameters.csv", S4_DIR),
        _intermediate_out(
            "subres_tra/future_transport_details_advanced_costcurve.csv", S4_DIR
        ),
    ]
    metadata_dir = DATA_INTERMEDIATE / "postprocessing_metadata"
    core_script = PREP_LOCATION / "scripts/reporting_metadata/build_core_metadata.py"
    core_inputs = [
        ASSUMPTIONS / "reporting/fuel_labels.csv",
        ASSUMPTIONS / "reporting/sector_labels.csv",
        ASSUMPTIONS / "reporting/electricity_technology_labels.csv",
        ASSUMPTIONS / "reporting/distribution_processes.csv",
        ASSUMPTIONS / "reporting/production_processes.csv",
        ASSUMPTIONS / "reporting/battery_processes.csv",
        ASSUMPTIONS / "reporting/grid_processes.csv",
        ASSUMPTIONS / "reporting/closure_processes.csv",
        ASSUMPTIONS / "reporting/dummy_processes.csv",
        ASSUMPTIONS / "reporting/emissions_commodities.csv",
        ASSUMPTIONS / "reporting/currency_commodities.csv",
        _intermediate_out("electricity/base_year_electricity_supply.csv", S2_DIR),
        _intermediate_out("electricity/genstack.csv", S3_DIR),
        _intermediate_out("electricity/offshore_wind.csv", S3_DIR),
        _intermediate_out("settings/load_curves/yrfr.csv", S2_DIR),
        CONFIG_DIR / "SysSettings.toml",
        ASSUMPTIONS / "reporting/demand_flex_processes.csv",
        _intermediate_out("scen_com_fr/charging_commodities.csv", S4_DIR),
        _intermediate_out("scen_com_fr/charging_processes.csv", S4_DIR),
        CONFIG_META_CSV,
    ]
    return {
        "actions": [_run(str(script)), _run(str(core_script))],
        "file_dep": [
            script,
            core_script,
            *reporting_inputs,
            *demand_inputs,
            *core_inputs,
        ],
        "targets": [
            metadata_dir / "demand_processes.csv",
            metadata_dir / "demand_process_outputs.csv",
            metadata_dir / "demand_commodities.csv",
            metadata_dir / "energy_commodities.csv",
            metadata_dir / "distribution_processes.csv",
            metadata_dir / "electricity_generation_processes.csv",
            metadata_dir / "process_units.csv",
            metadata_dir / "commodity_units.csv",
            metadata_dir / "demand_flex_processes.csv",
            metadata_dir / "timeslices.csv",
            metadata_dir / "primary_production_processes.csv",
            metadata_dir / "battery_processes.csv",
            metadata_dir / "grid_processes.csv",
            metadata_dir / "technical_processes.csv",
            metadata_dir / "dummy_processes.csv",
            metadata_dir / "emissions_commodities.csv",
            metadata_dir / "currency_commodities.csv",
        ],
        "task_dep": [
            "stage_2_baseyear:baseyear_industry_demand",
            "stage_2_baseyear:baseyear_commercial_demand",
            "stage_2_baseyear:baseyear_residential_demand",
            "stage_2_baseyear:baseyear_ag_forest_fish_demand",
            "stage_4_veda_csvs:create_baseyear_demand_files",
            "stage_4_veda_csvs:create_load_curves",
            "stage_4_veda_csvs:create_newtechs_tra_files",
            "stage_4_veda_csvs:create_newtechs_com_files",
            "stage_4_veda_csvs:create_newtechs_agr_files",
            "stage_4_veda_csvs:create_newtechs_ind_files",
            "stage_2_baseyear:baseyear_electricity_generation",
            "stage_2_baseyear:settings/load_curves",
            "stage_3_scenarios:electricity_electricity_new_gen_tech",
        ],
        "clean": True,
    }


def task_postprocessing_calibration() -> dict:
    """Publish the MBIE balance demand table labelled for calibration checks."""
    script = (
        PREP_LOCATION / "scripts/reporting_metadata/build_mbie_balance_calibration.py"
    )
    concordance_dir = CONCORDANCES / "mbie_balance_calibration"
    return {
        "actions": [_run(str(script))],
        "file_dep": [
            script,
            _intermediate_out("mbie/energy_balance.csv", S1_DIR),
            *_files_in_path(concordance_dir),
        ],
        "targets": [
            DATA_INTERMEDIATE
            / "historical_calibration"
            / "mbie_gross_demand_balance_calibration.csv"
        ],
        "task_dep": ["stage_1_extract:extract_mbie_data"],
        "clean": True,
    }
