# Imported oil products

We assume that we will continue to be able to import oil products as required. This includes petrol, diesel, aviation fuel, and fuel oil. We assume no limitations on the potential import quantities, and that prices are in line with global oil price outlooks. We assume other price components of oil products, including refining margins and transport costs, remain the same across the projection period. We hold the exchange rate constant at 1.68 NZD per USD.

Stage 3 combines all published World Energy Outlook crude price points into `oil_and_gas/oil_price_projections.csv`, retaining the source, scenario and observation year. It rebases prices to 2023 USD using the annual US GDP implicit price deflator from `data_raw/external_data/fred/usd_deflators.csv`: each price is multiplied by the 2023 index divided by the index for its published `PriceBaseYear`. The original prices and dollar bases remain in the raw extracts.

Stage 4 adds the configured landed-cost margins and converts to NZD/GJ using each fuel's properties. The primary supply workbook (`VT_TIMESNZ_PRI.xlsx`) contains only the 2023 import costs for oil products and LPG. Future oil prices are selected in `data_raw/coded_assumptions/oil_and_gas/oil_price_assumptions.toml` and exported to separate `SuppXLS/Scen_OilPrice_*` workbooks. Currently, STEPS and NZE use WEO 2024[^weo]. Each workbook uses every published projection year for its selected path and excludes the shared historical price. Use one oil price workbook per case.

LPG import prices stay independent of crude. The future LPG cost points are shared across oil price scenarios in `SuppXLS/Scen_Base_Constraints.xlsx`.

The resulting historical and STEPS prices are:

```{csv-table}
:name: tab_imported_fuel_assumptions
:header-rows: 1

Fuel,2023,2030,2040,2050
Crude oil USD/barrel[^iea_crude],82,79,77,75
Petrol landed cost USD/barrel[^importer_costs],104.6,101.6,99.6,97.6
Diesel landed cost USD/barrel,113.6,110.6,108.6,106.6
Aviation fuel USD/barrel[^jet_crack],102,99,97,95
Fuel oil USD/barrel[^fuel_oil],82,79,77,75
LPG NZD/GJ[^lpg_import],42,41,,40
```


All prices are landed costs, so exclude taxes, carbon prices, and local distribution costs.


[^weo]: IEA | [World Energy Outlook 2024](https://www.iea.org/reports/world-energy-outlook-2024). For TIMES-NZ, we select the price projections from the STEPS scenario.
[^iea_crude]: IEA crude prices take the average of crude prices across member countries.
[^importer_costs]: Historical importer costs for petrol or diesel are from: [MBIE | Energy prices](https://www.mbie.govt.nz/building-and-energy/energy-and-natural-resources/energy-statistics-and-modelling/energy-statistics/energy-prices). Conversions are done based on an exchange rate of 1.67 NZD/USD.
[^jet_crack]: We assume a refining margin of 20 USD/barrel for aviation fuel across the projection horizon. Historical refining margins are available at: [IATA - Fuel Price Monitor](https://www.iata.org/en/publications/economics/fuel-monitor/)
[^fuel_oil]: We assume that fuel oil prices are equivalent to crude. Depending on the sulfur content, fuel oil refining margins may even be negative (implying prices cheaper than crude oil). This is necessarily a rough estimate without more information on the composition of fuel oil currently imported. 
[^lpg_import]: LPG import price projections are EECA assumptions and subject to error.