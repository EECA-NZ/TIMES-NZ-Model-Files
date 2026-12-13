# Code lookups 

This page acts as a reference for the process, commodity, unit, and timeslice
codes used in reporting.

**Process code lookups:**

 - {download}`Demand devices<data/demand_processes.csv>`
 - {download}`Electricity generation<data/electricity_generation_processes.csv>`
 - {download}`Batteries<data/battery_processes.csv>`
 - {download}`Electricity grid<data/grid_processes.csv>`
 - {download}`Demand flex<data/demand_flex_processes.csv>`
 - {download}`Distribution<data/distribution_processes.csv>`
 - {download}`Primary production<data/primary_production_processes.csv>`

For road charging feeders, the distribution lookup also declares the grid
input (`TimesliceInputCommodity`), the vehicle input it replaces in the
timeslice report (`TimesliceOutputCommodity`), and the display label
(`TimesliceLabel`). These fields do not affect annual demand reporting and are
blank for other distribution processes.

**Commodity code lookups:**
 - {download}`Energy commodities<data/energy_commodities.csv>`
 - {download}`Demand commodities<data/demand_commodities.csv>`
 - {download}`Emissions commodities<data/emissions_commodities.csv>`
 - {download}`Currency commodities<data/currency_commodities.csv>`

**Other reporting lookups:**

 - {download}`Process units<data/process_units.csv>`
 - {download}`Commodity units<data/commodity_units.csv>`
 - {download}`Timeslices<data/timeslices.csv>`

Additional metadata files in this directory support the other published result
families.

