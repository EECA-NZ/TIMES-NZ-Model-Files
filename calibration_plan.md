# Calibration plan

Status: proposal. Nothing is implemented yet.

## Goal

Add a calibration check to the existing QA report (`QA-TIMES-NZ`) that compares
modelled results for historical years against observed data, at a high level.

## Principles

- Compare at high-level groups (sector groups, fuel groups), because TIMES, EEUD
  and MBIE define sectors differently. The groups are the common base.
- Reuse the group names the QA report summaries already use (for example
  `SectorGroup`), so the model side needs no new mapping.
- QA does no aggregating or unit conversion of raw sources. Observed data is
  prepared upstream and QA reads a tidy file.
- Reuse `report/compare.py` (`read_metric`, `period_comparison`). Calibration is
  a comparison where observed data takes the baseline role and the model the
  candidate role.

## Observed data sources

| Source | Status |
| --- | --- |
| MBIE energy balance tables | Available: `PREPARE-TIMES-NZ/data_intermediate/stage_1_input_data/mbie/energy_balance.csv` (`Entry, Fuel, Year, Unit, Value`; 1990-2025; Gross and Net PJ). Official source of truth for high-level energy. |
| Emissions | No observed inventory in PREPARE (only emission factors). Needs a new source, e.g. the NZ Greenhouse Gas Inventory (MfE). Deferred. |

## Design

1. **Mapping file** (e.g. `QA-TIMES-NZ/calibration_groups.csv`): MBIE
   `Entry`/`Fuel` to the report's `SectorGroup`/fuel group. Single place where
   definitions are written; reviewable by analysts.
   - Sector groups: Residential, Commercial, Agriculture/forestry/fishing,
     Industry (all MBIE industry entries), Transport (excluding international),
     Non-energy.
   - Fuel groups: Electricity, Gas, Oil products, Coal, Biomass/biofuels, Other.
2. **Observed file** (`Metric, Category, Period, Unit, Value`): produced by a
   pure pandas function from `energy_balance.csv` plus the mapping. Unit-tested
   with fake data; the real file is parsed outside pytest.
3. **`report/calibration.py`**: reads observed and model rows for the
   calibration years via `read_metric`, compares with `period_comparison`, and
   applies a `[calibration]` tolerance (separate from the scenario tolerance,
   optionally per metric) from `report_config.toml`.
4. **Calibration page** in the report, using the existing chart/table pattern:
   model vs observed, percentage error, flag status. Results added to the
   comparisons CSV.
5. **Metric registry**: a short list of (metric, summary dataset, observed key,
   unit), so adding a metric is one line.

## First metrics (PJ)

- Final energy consumption by sector group and by fuel group.
- Electricity generation by fuel.
- Later: primary supply; emissions once an inventory source exists.

## Boundary rules to settle

- Use Gross PJ for final consumption (the model's 2023 demand matches the Gross
  basis closely; Net is several percent lower).
- Exclude international transport and non-energy use unless the model includes
  them.
- Calibration years: only years the model reports as historical.

## Open questions

- Which historical years do model summaries contain (base year only, or several)?
  This decides whether the check is single-year or a trend.
- Tolerance values per metric.
- Source for observed emissions.
