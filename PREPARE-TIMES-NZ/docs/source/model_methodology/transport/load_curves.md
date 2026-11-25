# Electricity charging curves

Road vehicle charging uses night-biased electricity profiles with limited additional
shifting to night. This replaces the flat charging assumption, which can overstate
the contribution of electrification to electricity system peaks. Annual transport
service demand and vehicle energy efficiency are retained.

## Source and transformation

LPV profiles come from the **NZ Transport** category in the RBS 2.0 power-demand
dataset, completed in 2022. The repository holds the extracted data in
`data_raw/external_data/res_baseline_study/power_demand_by_time_of_use_data.parquet`.
The [source workbook](https://www.energyrating.gov.au/sites/default/files/2022-12/power_demand_by_time_of_use_data.xlsx)
provides typical hourly profiles by season and weekday/weekend, including projections
to 2040. Its Transport category represents **EV charging at home**, rather than all
LPV charging or travel. The accompanying RBS notes identify AEMO's 2021 Integrated
System Plan as the source for EV charging profiles.

We select the model base-year profile (2023, a modelled projection in this vintage),
average hourly power within each TIMES timeslice, multiply by the corresponding
year fraction, and normalise to annual shares. We use the shape only, not RBS's
absolute energy demand. The prepared curve is held constant from 2024 onwards,
in both islands and all scenarios. The base year retains flat charging for calibration.

## Draft judgement assumptions

The following defaults are modelling judgements, not estimates of observed charging
behaviour. Values are held in
`data_raw/coded_assumptions/transport_demand/charging_curves.csv`.

| Vehicle group | Flat share blended with RBS | Baseline shift of day/peak energy to night | Maximum additional shift of remaining day/peak energy |
| --- | ---: | ---: | ---: |
| LPVs and motorcycles | 0% | 50% | 20% |
| Light commercial vehicles and light, medium and heavy trucks | 50% | 25% | 10% |
| Buses | 100% | 25% | 10% |

The flat component allocates energy in proportion to timeslice hours. Freight blends
that flat curve with RBS to represent less concentrated charging, while buses use
the flat starting curve because home charging is a weak proxy for bus operations.
Motorcycles use the LPV profile as a simple proxy.

First, the baseline shift moves the stated share of both daytime and peak energy
to night within the same season and day type. The model may then shift up to the
additional percentage of each remaining non-night slice to that group's night slice.
It cannot increase daytime or peak charging above the baseline, move charging
between seasons or weekday/weekend groups, or discharge vehicles to the grid.

For illustration, a flat starting profile has 50% night charging with the current
12-hour night definition. The LPV shift assumptions would increase that to 75% in
the baseline and allow up to 80% after optimisation. Actual LPV shares reflect the
RBS shape and therefore differ from this illustration.

Night means the model's existing **19:00–07:00** slice; day is 07:00–18:00 and peak
is 18:00–19:00. Peak avoidance reduces charging in the model peak slice, without
assuming that every vehicle can avoid it completely.

## Model representation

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

These assumptions do not represent depot schedules, charger power limits, trip
availability, or future changes in charging behaviour. They should be revisited
when measured fleet charging profiles become available. Model solves are needed
to quantify the effect on peak capacity, system cost and electrification.
