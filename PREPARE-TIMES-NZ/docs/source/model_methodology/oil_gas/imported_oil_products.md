# Imported oil products

We assume that we will continue to be able to import petrol, diesel, aviation fuel, fuel oil, and LPG as required, with no limits on import quantities. The model takes anded costs as inputs, which include freight and insurance but exclude taxes, carbon prices, and local distribution costs.

Steady and Shift both use the IEA's World Energy Outlook 2026[^weo] STEPS (Stated Policies) scenario for oil price projections. This published crude price reaches 70 USD/barrel in 2050 in 2025 dollars, equivalent to 66.5 USD/barrel in the model's 2023 dollars.

## Historical and projected prices

All prices below are in 2023 USD per barrel. Historical petrol and diesel prices come directly from MBIE landed costs, converted to USD per barrel. All other product prices shown use the crude price and the landed cost assumptions, which are detailed below.

Note that crude is not a direct model input, but is used in calculating the model's oil product prices, and is included as a reference. 

```{csv-table} Oil product price inputs
:name: tab_imported_fuel_prices
:header-rows: 1

Fuel,2023 historical,2024 historical,2025 historical,2035 STEPS,2050 STEPS
Crude oil[^iea_crude],82.0,77.0,64.6,71.3,66.5
Petrol,103.9,96.1,84.5,91.2,86.4
Diesel,112.9,100.8,92.1,98.7,94.0
Aviation fuel,102.0,97.0,84.6,91.3,86.5
Fuel oil,82.0,77.0,64.6,71.3,66.5
```


## Landed cost assumptions

The model uses landed costs for oil products, which are a function of crude oil prices but also include refining and shiopping costs. For each fuel type, we identify a margin above the crude price for total model costs. We currently assume these margins remain fixed across the model horizon.

For petrol and diesel, the margin is estimated as the difference between the crude oil price and MBIE's landed costs[^importer_costs] for these fuels. Other fuels have less detailed data available publicly, and use the assumptions as below. 

```{csv-table} Landed cost assumptions
:header-rows: 1
:name: tab_imported_fuel_assumptions

Assumption,Value,Basis
Exchange rate,1.68 NZD per USD,Held constant
Petrol forecast uplift,+19.9 USD/barrel,MBIE landed costs[^importer_costs]
Diesel forecast uplift,+27.5 USD/barrel,MBIE landed costs[^importer_costs]
Aviation fuel (jet) uplift,+20.0 USD/barrel,Fixed assumption[^jet_crack]
Fuel oil uplift,0.0 USD/barrel,Tracks crude [^fuel_oil]
```

The LPG import cost is independent of crude, and declines gradually to 40 NZD/GJ by 2050. 
## Sensitivity testing

The table shows the crude oil price points used to build each scenario's landed product prices, in 2023 USD per barrel. Model price inputs are flexible: if a specific price is not given for any given year, the model interpolates between the previous and next data points.

```{csv-table} Alternative crude price pathways (2023 USD/bbl) 
:header-rows: 1
:name: tab_imported_fuel_optional_paths

Scenario,Basis,2026,2027,2028,2035,2050
WEO STEPS,Stated Policies (used for Steady and Shift),,,,71.3,66.5
WEO CPS,Current Policies,,,,80.8,100.7
WEO NZE,Net Zero Emissions by 2050,,,,32.3,24.7
WEO ARC,Additional Response to the Crisis,,,,68.4,58.9
SHOCK,Custom EECA short-term shock,95.0,114.0,114.0,71.3,66.5
```

The World Energy Outlook[^weo] explains the four IEA scenarios. The custom SHOCK path returns to the STEPS price at the 2035 forecast point. A modeller can replace the STEPS oil price file in Steady or Shift with one of the alternative files to test a different oil price path.

Note that LPG import prices stay independent of crude in the current model structure. 

[^weo]: IEA | [World Energy Outlook 2026](https://www.iea.org/reports/world-energy-outlook-2026), Table 2.2, p. 118.
[^iea_crude]: IEA crude prices take the average of crude prices across member countries.
[^importer_costs]: Historical landed costs for petrol and diesel are from [MBIE | Energy prices](https://www.mbie.govt.nz/building-and-energy/energy-and-natural-resources/energy-statistics-and-modelling/energy-statistics/energy-prices).
[^jet_crack]: Historical jet refining margins are available from the [IATA Fuel Price Monitor](https://www.iata.org/en/publications/economics/fuel-monitor/).
[^fuel_oil]: This is a rough estimate without more information on the composition of imported fuel oil. Depending on sulfur content, fuel oil may be cheaper than crude.