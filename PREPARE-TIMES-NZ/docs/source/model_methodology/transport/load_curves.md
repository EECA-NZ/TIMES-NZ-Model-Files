# Electricity charging curves

From 2024, the model assumes more road vehicle charging happens at night rather
than spreading it evenly across the day. This changes when vehicles charge, not
how much electricity they need. In the 2023 base year, the
model keeps charging flat for calibration.

1. **Starting mix:** Use the home-charging pattern from the Residential Baseline
   Study (RBS), a flat pattern (the same charging rate each hour), or a blend of
   the two.
2. **Shift to night before optimisation:** Move a set share of daytime and peak
   charging energy to night. This gives each vehicle group its baseline pattern.
3. **Extra shift the model can choose:** Let the model move up to a set share of
   the remaining daytime and peak charging energy to night.

These settings vary by vehicle group but stay the same from 2024 onwards in
both islands and across all scenarios.

## Where the charging pattern comes from

For light passenger vehicles (LPVs), we use the RBS's modelled home-charging
pattern for 2023. The study tells us when charging happens, not how much
electricity vehicles use in our model. The pattern comes from the **NZ Transport**
category in the RBS 2.0 power-demand dataset, completed in 2022. The repository
holds the extracted data in
`data_raw/external_data/res_baseline_study/power_demand_by_time_of_use_data.parquet`.
The source workbook[^rbs_workbook] provides typical hourly patterns by season and
for weekdays and weekends, including projections to 2040. It covers **EV charging
at home**, not all charging or travel. The accompanying RBS notes identify AEMO's
2021 Integrated System Plan as the source for EV charging profiles.

[^rbs_workbook]: RBS 2.0 power-demand workbook: <https://www.energyrating.gov.au/sites/default/files/2022-12/power_demand_by_time_of_use_data.xlsx>.

## Draft assumptions by vehicle group

The following defaults are modelling judgements, not estimates of observed charging
behaviour. Values are held in
`data_raw/coded_assumptions/transport_demand/charging_curves.csv`.

| Vehicle group | Starting mix (% flat, rest RBS) | Shift to night before optimisation (% of daytime and peak charging) | Extra shift the model can choose (% of remaining daytime and peak charging) |
| --- | ---: | ---: | ---: |
| LPVs and motorcycles | 0% | 50% | 20% |
| Light commercial vehicles and light, medium and heavy trucks | 50% | 25% | 10% |
| Buses | 100% | 25% | 10% |

Freight blends the flat and home-charging patterns to spread charging more evenly.
Buses start with a flat pattern because home charging is a poor guide to bus
operations. Motorcycles use the same pattern as light passenger vehicles.

The model uses three charging periods: **day (07:00–18:00)**, **peak
(18:00–19:00)** and **night (19:00–07:00)**. Charging can move only to night within
the same season and the same weekday or weekend group. The model cannot move
charging back into daytime or peak hours or send electricity from vehicles to the
grid.

For example, freight starts with a 50/50 blend of the flat and RBS patterns. For
every 100 units of daytime and peak charging energy in that blend, we move 25
units to night before optimisation. The model can then move up to 7.5 more units
to night (10% of the 75 remaining).

## What this does not capture

These assumptions do not represent depot schedules, charger power limits, trip
availability, or future changes in charging behaviour. They should be revisited
when measured fleet charging profiles become available. We need to run the model
to estimate the effects on peak capacity, system cost and electrification.

## Implementation details

To turn the 2023 RBS pattern into annual energy shares, we average the hourly
power within each TIMES timeslice, multiply by that timeslice's share of the year,
and scale the results so they sum to 100%.

The approach follows water heating's principle of an exogenous limit on flexible
load. For transport, bounded electricity flow fractions implement the shift directly;
no additional storage technology is required. This keeps charging separate from
the timing of final travel demand and avoids giving vehicles unrestricted flexibility.

Each road group receives electricity through a lossless charging feeder operating
at DAYNITE resolution. It supplies an annual charged-electricity commodity to the
vehicle processes. Vehicle efficiencies continue to determine electricity use; the
feeder adds no further losses or charging infrastructure costs. Both existing and
future electric vehicle inputs, including electricity inputs of plug-in hybrids,
use these feeders. Other fuels and rail retain their existing treatment.

`FLO_FR` fixes total charging in each season/day-type parent slice and bounds each
day, peak and night share of annual charging. Non-night lower bounds are the baseline
share multiplied by one minus the extra shift cap; their upper bounds are the
baseline share. Night's lower bound is its baseline share and its upper bound adds
the maximum permitted reduction from day and peak. Energy is conserved by the
fixed parent totals. The base year has equal lower and upper bounds at the flat
profile; post-base-year bounds replace these from 2024.

Charging definitions and bounds are exported in the common `Scen_LoadCurve`
workbook, which must accompany the transport workbooks. Preparation validates
complete hourly source coverage, non-negative power, normalised year fractions,
and assumption ranges before writing the curves.
