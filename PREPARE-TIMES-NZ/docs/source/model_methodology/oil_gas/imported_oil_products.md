# Imported oil products

We assume that we will continue to be able to import oil products as required. This includes petrol, diesel, aviation fuel, and fuel oil. We assume no limitations on the potential import quantities, and that prices are in line with global oil price outlooks. We assume other price components of oil products, including refining margins and transport costs, remain the same across the projection period. We hold the exchange rate constant at 1.68 NZD per USD.

Stage 1 reads only the **Retail price composition** tab of MBIE's Energy Prices workbook (`data_raw/external_data/mbie/energy-prices.xlsx`, September 2026 release). It takes **import cost plus freight and insurance** for regular petrol and automotive diesel, excluding taxes, ETS and the gross importer's margin. It rebases quarterly prices to average 2023 NZD using the workbook's NZ CPI scalar, then takes an unweighted mean of the four quarters. Incomplete years such as 2026 are excluded.

Stage 3 combines all published World Energy Outlook crude price points into `oil_and_gas/oil_price_projections.csv`, retaining the source, scenario and observation year. It rebases prices to 2023 USD using the annual US GDP implicit price deflator from `data_raw/external_data/fred/usd_deflators.csv`: each price is multiplied by the 2023 index divided by the index for its published `PriceBaseYear`. The original prices and dollar bases remain in the raw extracts.

Stage 4 writes historical import costs from 2023 onward to `VT_TIMESNZ_PRI.xlsx` in NZD/GJ. Petrol and diesel use MBIE's full-year landed costs directly. Aviation fuel and fuel oil continue to use WEO crude with their existing fixed uplifts. The `[historical]` table in `data_raw/coded_assumptions/oil_and_gas/oil_price_assumptions.toml` selects a WEO edition for each observation year: 2023 from WEO 2024, 2024 from WEO 2025, and 2025 from WEO 2026. To extend the WEO history, add a `weo_*_crude.csv` extract under `data_raw/external_data/iea/` and an observation-year entry matching its `Source` exactly. Add a USD deflator value if the published dollar year is not yet covered.

For petrol and diesel forecasts, Stage 4 finds the latest year shared by full-year MBIE costs for both fuels and configured historical WEO crude. It converts the MBIE costs from 2023 NZD/L to 2023 USD/bbl using the model exchange rate, then subtracts the matching crude price. That uplift stays fixed across forecast years and scenarios. It is the landed-price difference from the WEO crude benchmark, not a directly measured refining margin.

The same TOML selects STEPS, NZE and ARC from WEO 2026, exported by `user_config/scenarios/OilPrices.toml` to separate `SuppXLS/Scen_OilPrice_*` workbooks. Use one oil price workbook per case. TIMES interpolates between the last historical and first forecast points; Stage 4 does not fill the gap.

The custom EECA SHOCK path is a separate forecast sensitivity, not a WEO projection. Its scenario entry sets `file` to `custom_oil_price_shock.csv` relative to the oil and gas assumptions directory. Stage 3 keeps the CSV's forecast years, assigns the configured source, and rebases its 2025 USD/bbl prices just like the WEO extracts. Stage 4 exports `SuppXLS/Scen_OilPrice_SHOCK.xlsx`; no existing case selects it.

LPG import prices stay independent of crude. The future LPG cost points are shared across oil price scenarios in `SuppXLS/Scen_Base_Constraints.xlsx`.

For comparison, this legacy WEO 2024 STEPS example[^weo] shows the old fixed-uplift approach. These are not the current model inputs:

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


[^weo]: IEA | [World Energy Outlook 2024](https://www.iea.org/reports/world-energy-outlook-2024).
[^iea_crude]: IEA crude prices take the average of crude prices across member countries.
[^importer_costs]: Historical importer costs for petrol or diesel are from: [MBIE | Energy prices](https://www.mbie.govt.nz/building-and-energy/energy-and-natural-resources/energy-statistics-and-modelling/energy-statistics/energy-prices). Conversions are done based on an exchange rate of 1.67 NZD/USD.
[^jet_crack]: We assume a refining margin of 20 USD/barrel for aviation fuel across the projection horizon. Historical refining margins are available at: [IATA - Fuel Price Monitor](https://www.iata.org/en/publications/economics/fuel-monitor/)
[^fuel_oil]: We assume that fuel oil prices are equivalent to crude. Depending on the sulfur content, fuel oil refining margins may even be negative (implying prices cheaper than crude oil). This is necessarily a rough estimate without more information on the composition of fuel oil currently imported. 
[^lpg_import]: LPG import price projections are EECA assumptions and subject to error.