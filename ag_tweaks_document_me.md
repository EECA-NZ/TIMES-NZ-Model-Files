# Ag base-year patch: method description (to be documented properly)

Source: `PREPARE-TIMES-NZ/data_raw/coded_assumptions/ag_forest_fish_demand/livestock_horticulture_irrigation_patch.xlsx`
(sheet `TIMES_INPUT`, values driven by `MBIE EEUD Recon` rows 45-98 and `Non-Dairy EEUD split`).
Currently injected as hardcoded 2023 values by
`stage_2/ag_forest_fish/align_eeud_sectors.py::add_livestock_horticulture_irrigation()`,
which drops the EEUD "Non-Dairy Agriculture" 2023 rows and appends the patch rows.

## Problem

The patch holds fixed numbers derived from the OLD EEUD (`EEUD 17-23` sheet embedded in the workbook).
When the EEUD is updated (e.g. #767) the patch is not updated, so Livestock/Horticulture/Other
Agriculture no longer reconcile to EEUD Non-Dairy totals (e.g. petrol overstated by ~0.41 PJ).

## Method (verified: reproduces all 12 non-electricity-lumped TIMES_INPUT rows exactly from the old EEUD + MBIE 2023)

Inputs per fuel are EEUD Non-Dairy Agriculture 2023 rows (by fuel and end use) and MBIE 2023 Agriculture totals.

1. **Petrol / LPG**: taken directly from EEUD Non-Dairy.
   - Livestock Farming petrol (mobile) = EEUD Non-Dairy petrol, Motive Power Mobile.
   - Other Agriculture petrol (stationary engine) = EEUD Non-Dairy petrol, Motive Power Stationary.
   - Other Agriculture LPG (burner) = EEUD Non-Dairy LPG.
2. **Diesel**: Non-Dairy diesel total = MBIE Agriculture diesel − EEUD diesel for the other Agriculture subsectors (Dairy, Indoor Cropping).
   Split by EEUD Non-Dairy diesel end-use shares:
   - Mobile motive power → Livestock / Horticulture using the bottom-up farm estimate ratio (diesel litres: Horticulture 2,328,590 vs Livestock 4,659,818).
   - Stationary motive power → Horticulture stationary engine.
   - Low + high temp process heat → Other Agriculture furnace/kiln.
3. **Electricity**: Non-Dairy total = MBIE Agriculture electricity − EEUD electricity for other Agriculture subsectors.
   Split by EEUD Non-Dairy electricity end-use shares:
   - Stationary motive power + pumping → irrigation, split Livestock / Horticulture by Irrigation NZ area shares
     (Dairy 0.4897, Livestock 0.2375, Horticulture 0.2729; Livestock share of the non-dairy irrigation = 0.2375 / (0.2375 + 0.2729)).
   - Lighting → Livestock / Horticulture using the bottom-up farm estimate ratio (electricity kWh: Horticulture 585,306 vs Livestock 650,251).
   - Low + intermediate heat → Other Agriculture resistance heater.
4. Fishing and Forestry electricity rows in `TIMES_INPUT` are a separate small reconciliation
   (MBIE total split by EEUD end-use shares, rows 53-68 of the Recon sheet). Not yet reproduced in code.

## Hardcoded inputs that must remain as data

- Irrigation area table by region and land use (Irrigation NZ), sheet `Non-Dairy EEUD split`.
- Bottom-up farm-level estimates: diesel (Horticulture vs Livestock) and electricity (Horticulture vs Livestock) ratios.

## Pipeline overlap

`mbie_ag_forest_fish_energy()` / `apply_mbie_reconciliation()` only reconcile Fishing diesel and Indoor Cropping
coal, gas and geothermal. The MBIE reconciliation of Non-Dairy diesel and electricity currently lives only in the workbook.

## TODO

- Move the logic into `align_eeud_sectors.py`, with the area table and bottom-up ratios as small CSVs.
- Add a unit test on fake data: sub-sector totals per fuel equal the reconciled Non-Dairy total.
- Confirm workbook MBIE totals match the pipeline's `stage_1_input_data/mbie/energy_balance.csv`.
- Document in `docs/source/model_methodology/agr_forest_fish/historic_demand.md`.
