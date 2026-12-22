# Fashion Dark-Store Inventory and Size Planning Model

A fashion dark store has little space, and a style is no use to a customer if their size is sold out.
How much of each size should it hold, when should it reorder, and which styles should stay at partner outlets instead?
This model plans 400 styles in six sizes and tests the plan on eight weeks it has not seen.

**All data here is synthetic.** I generated it from assumptions listed in [ASSUMPTIONS.md](ASSUMPTIONS.md), a few with sources and most my own.
The results are simulated and describe the model, not a real store.

![Before and after](results/charts/before_after.png)

## Findings

1. The recommended plan fills 92.0% of demand from the store against 83.1% under the current policy, and loses 64% fewer units.
   It holds 12% more stock by value.
2. Most of that comes from restocking daily instead of weekly. The current rule, cut to 10 days of cover and topped up every day,
   fills 93.9%, slightly more than my plan, with no forecasts or safety stock. I would start there.
3. The size-level plan does better than that simple rule only when the store has room: 99.0% against 97.8% at 8,000 units, but 77.4% against 82.1% at 5,000.
   At 8,000 it also holds 5% more stock.
4. With no more stock than today, the plan fills 83.5% from the store, about the same as now. Partner outlets take the total to 88.5%.
5. The standard 1-2-3-3-2-1 pack is off by 3.2 points per size on average. A mix per category cuts that to 0.3, but in the simulation changing
   the mix alone moved the fill rate by less than half a point either way. Restocking each size often enough matters far more.
6. Getting returns back on the shelf in 24 hours instead of 72 adds 0.9 points to the current policy's fill rate.

## Results

Average of 20 simulated worlds, eight weeks each, about 23,041 units of demand per world. ± is a 95% interval on the change.

| Policy | Filled from store | Change (pts) | Filled in total | Out of stock | Units lost | Sales lost (Rs lakh) | Stock at cost (Rs lakh) | Days of cover |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Current: weekly, 14 days of cover | 83.1% |  | 83.1% | 9.2% | 3,892 | 59.7 | 44.6 | 11.6 |
| Current rule, 10 days | 86.1% | +3.0 ± 0.1 | 86.1% | 7.9% | 3,202 | 49.3 | 44.3 | 11.5 |
| Current with new size mix | 82.8% | -0.4 ± 0.1 | 82.8% | 9.4% | 3,975 | 60.9 | 44.7 | 11.6 |
| Current rule, 10 days, new size mix | 86.5% | +3.4 ± 0.1 | 86.5% | 8.3% | 3,110 | 47.7 | 44.3 | 11.5 |
| Current + outlets | 83.1% | +0.0 ± 0.0 | 86.9% | 9.2% | 3,030 | 46.5 | 44.6 | 11.6 |
| Current rule, 10 days, daily | 93.9% | +10.8 ± 0.2 | 93.9% | 3.0% | 1,399 | 21.5 | 50.0 | 12.9 |
| Current rule, 10 days, daily + outlets | 93.9% | +10.8 ± 0.2 | 94.7% | 3.0% | 1,216 | 18.7 | 50.0 | 12.9 |
| Reorder points by size, all styles held | 90.7% | +7.6 ± 0.4 | 90.7% | 3.7% | 2,141 | 32.6 | 49.6 | 13.0 |
| **Recommended** | 92.0% | +8.9 ± 0.3 | 93.9% | 3.5% | 1,414 | 20.7 | 49.8 | 12.9 |
| Recommended, lower targets | 93.6% | +10.5 ± 0.3 | 94.6% | 3.1% | 1,244 | 19.0 | 49.6 | 12.9 |
| Recommended, same stock value as current | 83.5% | +0.4 ± 0.6 | 88.5% | 5.7% | 2,650 | 37.5 | 44.6 | 11.5 |
| Recommended, lower targets, same stock value | 86.0% | +2.9 ± 0.5 | 89.4% | 5.9% | 2,442 | 36.2 | 44.6 | 11.6 |

"Filled in total" includes orders sourced from a partner outlet, which are slower than 60 minutes. "Out of stock" is the share of size-days
at zero for styles kept in the store. "Lower targets" cuts the service level for B and C styles.

![Stock against fill rate](results/charts/stock_vs_fill.png)

### Store size

Filled from the store, by capacity. Each size gets its own year of history first.

| Capacity (units) | Current | Current rule, 10 days, daily + outlets | Recommended | Styles kept by recommended |
|---|---:|---:|---:|---:|
| 5,000 | 69.1% | 82.1% | 77.4% | 264 |
| 6,000 | 83.1% | 93.9% | 92.0% | 326 |
| 7,000 | 90.9% | 97.1% | 97.4% | 400 |
| 8,000 | 94.6% | 97.8% | 99.0% | 400 |

## Forecasting

Weekly forecasts by style and size over the eight test weeks. WAPE is total error divided by total units. I use it over MAPE because
MAPE breaks on sizes that sell zero in a week; MAPE is shown by style only.

| Method | WAPE by size, each size forecast alone | WAPE by size, style forecast x size mix | WAPE by style | MAPE by style |
|---|---:|---:|---:|---:|
| Naive (last week) | 75.0% | 67.3% | 43.0% | 63.6% |
| Moving average | 64.4% | 63.8% | 35.8% | 50.0% |
| Exponential smoothing | 64.2% | 63.7% | 35.5% | 50.1% |
| Holt-Winters | 64.4% | 63.6% | 35.6% | 49.8% |
| Best per segment |  | 63.7% | 35.9% | 51.0% |
| True average (best possible) |  | 60.1% | 30.5% | 46.1% |

![Forecast error by method](results/charts/forecast_error.png)

Any smoothing beats last week's sales, and the smoothing methods are within a point of each other. Picking the best method per ABC-XYZ segment did not beat
using one method everywhere. Even a forecaster who knew every style's true average would be 60% off by size, because one size of one style
sells only about 1.2 units a week on average.

## ABC-XYZ

One simulated world (seed 101). A styles make the first 80% of revenue, B the next 15%. X varies least week to week, Z most.

| Class | Styles | Share of revenue | Kept in store |
|---|---:|---:|---:|
| AX | 129 | 74.1% | 129 |
| AY | 19 | 6.0% | 19 |
| BX | 50 | 6.8% | 47 |
| BY | 69 | 8.1% | 61 |
| BZ | 1 | 0.1% | 0 |
| CX | 13 | 0.5% | 13 |
| CY | 72 | 3.1% | 46 |
| CZ | 47 | 1.3% | 24 |

A styles get a 95% service target and stay in the store. Nearly all Z styles are C styles, so they get the lowest target
and are the first to lose their place when space is short.

## Sizes

![Size gaps](results/charts/size_gaps.png)

In the last 26 weeks of history, 292 of 400 styles spent at least a fifth of their days with one size sold out while another had over 28 days of stock.
Estimated lost sales from all stockouts in that time are Rs 96 lakh, and stock beyond 28 days of cover averages Rs 7.5 lakh at cost.
The planner only sees sales, and its estimate catches 57% of the units really lost in the simulation, so real losses are higher.

| Recommended share of units | XS | S | M | L | XL | XXL |
|---|---:|---:|---:|---:|---:|---:|
| Standard pack today | 8% | 17% | 25% | 25% | 17% | 8% |
| Men bottoms | 2% | 11% | 25% | 31% | 21% | 10% |
| Men shirts | 3% | 12% | 26% | 31% | 19% | 9% |
| Men t-shirts | 3% | 13% | 27% | 30% | 18% | 9% |
| Women bottoms | 7% | 19% | 27% | 24% | 16% | 8% |
| Women dresses | 10% | 23% | 28% | 21% | 13% | 5% |
| Women kurtas | 5% | 15% | 26% | 26% | 19% | 9% |
| Women tops | 9% | 21% | 28% | 22% | 14% | 6% |

## Store or partner outlet

Each style is scored on margin lost per day if it is not in the store, divided by the space it needs. For outlet brands the score is cut by
the 52.5% of sales an outlet could still serve (75% has the size, 70% of customers wait). The store fills from the top until 90% of its space is planned.
At 6,000 units that keeps 326 of 400 styles. Partner-brand styles that miss the cut are sourced on demand;
warehouse-brand styles that miss it are not sold, and count as lost.

## Returns

| Policy, hours back to shelf | Units stuck in returns | Filled from store | Out of stock | Units lost |
|---|---:|---:|---:|---:|
| Current, 24 h | 104 | 84.0% | 8.7% | 3,684 |
| Current, 48 h | 203 | 83.5% | 9.0% | 3,795 |
| Current, 72 h | 297 | 83.1% | 9.2% | 3,892 |
| Recommended, 24 h | 114 | 92.7% | 3.0% | 1,291 |
| Recommended, 48 h | 223 | 92.2% | 3.3% | 1,365 |
| Recommended, 72 h | 327 | 92.0% | 3.5% | 1,414 |

## How it works

1. `world.py` generates a year of history plus eight test weeks: launches, promotions, weekends, Diwali, and a size curve for each style.
2. `engine.py` runs the store a day at a time: deliveries, sales, returns, orders, and the capacity limit.
3. `forecast.py` and `classify.py` forecast each size and put styles in ABC-XYZ groups.
4. `inventory.py` sets the reorder point: demand over lead time plus one day, plus safety stock `z * sqrt((L + 1) * sd² + d² * sd_L²)`.
5. `policies.py` holds the current and recommended rules. Both face the same customers and see only sales and stock.

[results/size_plan.xlsx](results/size_plan.xlsx) has the plan for every style and size, with live formulas. Change a service level or lead time on the Assumptions sheet and the orders update.
[queries.sql](queries.sql) has ten SQL queries, with outputs in `results/sql/`.

## With real company data

- Replace the generated history with order lines, daily stock by size, and return scans. The planning code only needs those.
- Log searches and taps on sold-out sizes. That measures lost demand directly instead of estimating it.
- Find out how stock is really reordered today. My "current policy" is a guess, and the size of the gain depends on it.
- Try daily top-ups on one category before building anything more complex.
- Get real lead times and size availability from partner outlets.

## Run it

Needs Python 3.13.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt -e .
pytest
python scripts/run_all.py       # all simulations, about a minute on a laptop
python scripts/build_db.py      # SQLite database, SQL outputs, ABC-XYZ table
python scripts/make_charts.py
python scripts/make_excel.py
python scripts/check_excel.py   # recalculates the workbook, needs LibreOffice
```

Tables and charts here come from the CSV files in `results/`. Averages for the policies are in `policy.csv` and each world separately in `policy_by_seed.csv`.
