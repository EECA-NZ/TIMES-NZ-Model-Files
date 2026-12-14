# Imported oil products

We assume that we will continue to be able to import oil products as required. This includes petrol, diesel, aviation fuel, and fuel oil. We assume no limitations on the potential import quantities, and that prices are in line with global oil price outlooks. We assume other price components of oil products, including refining margins and transport costs, remain the same across the projection period. We hold the exchange rate constant at 1.68 NZD per USD.

The baseline reads `data_raw/external_data/iea/weo_2024_crude.csv`, using the 2023 historical price and the 2030 and 2050 Stated Policies Scenario (STEPS) projections from the International Energy Agency’s World Energy Outlook[^weo]. The source is already in 2023 USD, so no currency rebasing is needed. The fixed landed-cost margins and conversion factors are in `data_raw/coded_assumptions/oil_and_gas/oil_price_assumptions.toml`. The pipeline adds each product margin to crude, then converts to NZD/GJ using the fuel properties. LPG import prices stay independent of crude.




The resulting product prices are:

```{csv-table}
:name: tab_imported_fuel_assumptions
:header-rows: 1

Fuel,2023,2030,2050
Crude oil USD/barrel[^iea_crude],82,79,75
Petrol landed cost USD/barrel[^importer_costs],104.6,101.6,97.6
Diesel landed cost USD/barrel,113.6,110.6,106.6
Aviation fuel USD/barrel[^jet_crack],102,99,95
Fuel oil USD/barrel[^fuel_oil],82,79,75
LPG NZD/GJ[^lpg_import],42,41,40
```


All prices are landed costs, so exclude taxes, carbon prices, and local distribution costs.


[^weo]: IEA | [World Energy Outlook 2024](https://www.iea.org/reports/world-energy-outlook-2024). For TIMES-NZ, we select the price projections from the STEPS scenario.
[^iea_crude]: IEA crude prices take the average of crude prices across member countries.
[^importer_costs]: Historical importer costs for petrol or diesel are from: [MBIE | Energy prices](https://www.mbie.govt.nz/building-and-energy/energy-and-natural-resources/energy-statistics-and-modelling/energy-statistics/energy-prices). Conversions are done based on an exchange rate of 1.67 NZD/USD.
[^jet_crack]: We assume a refining margin of 20 USD/barrel for aviation fuel across the projection horizon. Historical refining margins are available at: [IATA - Fuel Price Monitor](https://www.iata.org/en/publications/economics/fuel-monitor/)
[^fuel_oil]: We assume that fuel oil prices are equivalent to crude. Depending on the sulfur content, fuel oil refining margins may even be negative (implying prices cheaper than crude oil). This is necessarily a rough estimate without more information on the composition of fuel oil currently imported. 
[^lpg_import]: LPG import price projections are EECA assumptions and subject to error.