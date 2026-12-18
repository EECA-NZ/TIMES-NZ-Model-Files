Goal for this branch is to run "diesel sensitivities". This document defines the thinking we can use for this. 


The current scenarios include no diesel or oil price differntiations. diesel sensitivities can take two forms: 

1) High future prices (OPEC scenarios)
2) Low future prices (IEA scenarios)

These two sources form a better basis for oil future spreads because each institution has quite a different narrative. in the IEA case, they assume future demand is very low due to global transition. OPEC scenarios often assume demand continues to grow. 

Note that we would need to consider how these narratives fit with the Steady/Shift narratives if we were to include them there. Because they weren't part of the original narrative set, best to just separate out diesel scenarios at this time. 

TODO ADD SOURCES AND VERIFY ABOVE - AND IDENTIFY SPECIFIC SCENARIOS TO USE 

That dimension captures future global uncertainty but does not capture geographic instability shocks, which is relevant for folks. So we likely need another dimension, called "diesel shock". The intent of this is to assume a prolonged short/mid-term - but not permanent - price spike. 

This is best represented as a crude price spike, because oil spikes usually carry much more of the uncertainty than crack spreads. Ukraine also carried very high diesel crack margins - TBD if we want to incorporate these.

All of these means that this task should include effectively the design of three narrative diesel scenarios: crude high, crude low, and crude shock. Or, rather, diesel demand across two dimensions: 

- GLobal demand high/low
- Unstable/peaceful trade

The crude shock narrative is likely more interesting if it is applied as a short/mid-term instability shock to a longer term low demand scenario. We could also run a shock narrative with global high demand, but this is both less interesting (high and high!) and less plausible (shocks cause demand destruction). So we can forego that version, leading us to only three scenarios. 

Mechanically, because our current crude/diesel/petrol/jetfuel methods are hardcoded (smh) then we probably also want to do a bit of tidying to ensure that we can input separate crude price tracks and have the relevant product costs update, likely with assumptions on crack spread and perhaps shipping etc other components, input as assumptions. 



All of this means that a plan might look like this: 

1) refactor current diesel prices to allow for cleaner inputs/assumptions on futures paths. document methods more clearly (I remember it felt a bit rushed). Separate out the crude prices into a separate TIMES module file for easy swapping. (Probably also correct the hardcoded ordering system for case definitions here, we can make that more flexible)
2) Identify and explain three distinct oil price scenarios - high, low, and crude shock.
3) compare the existing crude pathway with the scenarios and review; does the existing one need updating? either way we'll effectively end up with 4 scenarios: Steady, High Crude, Low Crude, Crude Shock. We can repeat the approach with Shift although you start making a lot of scenarios happen for limited extra insight 
4) Given the batch scenarios we are creating, probably some tweaks to the SOLVE workflow for batch solve/build, just for my own convenience. 
4) Some kind of report on this - not super pretty to start with. Would need to include: 

 - Explanation of the crude/diesel input narratives
 - "some" results. Probably focus on electrification impacts, total cost impacts, and lead into emissions impacts. Note anything interesting. Focus on Steady; integrate Shift results when they are notably different from Steady. 
 - this will be a draft - the underlying model is not quite as well tuned as I would like. So keep it high level. Probably 3-4 pages. Because it might change.



## ADDITIONAL PLANNING 


need to: 

add the new weo scenarios to crude inputs 
Design a method for 

Original MBIE landed costs (sans oil costs) were used to estimate landed cost margins (incl refining) so we can get those landed costs and do those calculations for parity then just assume they hold in place (check they're not weird first)






