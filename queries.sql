-- Queries an ops analyst would run on data/darkstore.db.
-- Build the database and save the outputs with: python scripts/build_db.py
-- Tables: styles (one row per style), daily (one row per day, style and size), plan (one row per style and size).

-- name: 01_sell_through_by_size
-- Last 13 weeks: share of available units sold, by size.
WITH last AS (SELECT MAX(date) AS d FROM daily),
sold AS (
  SELECT size, SUM(sold) AS units FROM daily, last WHERE date > date(last.d, '-91 days') GROUP BY size
),
left_over AS (
  SELECT size, SUM(closing) AS units FROM daily, last WHERE date = last.d GROUP BY size
)
SELECT s.size, s.units AS sold, l.units AS on_hand,
       ROUND(100.0 * s.units / (s.units + l.units), 1) AS sell_through_pct
FROM sold s JOIN left_over l USING (size)
ORDER BY CASE s.size WHEN 'XS' THEN 1 WHEN 'S' THEN 2 WHEN 'M' THEN 3 WHEN 'L' THEN 4 WHEN 'XL' THEN 5 ELSE 6 END;

-- name: 02_worst_stockout_days
-- A-class sizes that spent the most days sold out in the last 13 weeks.
SELECT d.style, d.size, s.category, SUM(d.closing = 0) AS days_out, SUM(d.sold) AS sold
FROM daily d JOIN styles s USING (style)
WHERE d.date > (SELECT date(MAX(date), '-91 days') FROM daily) AND s.abc = 'A'
GROUP BY d.style, d.size
ORDER BY days_out DESC, sold DESC
LIMIT 15;

-- name: 03_return_rate_by_category
SELECT s.category, SUM(d.sold) AS sold, SUM(d.returned) AS returned,
       ROUND(100.0 * SUM(d.returned) / SUM(d.sold), 1) AS return_rate_pct
FROM daily d JOIN styles s USING (style)
GROUP BY s.category
ORDER BY return_rate_pct DESC;

-- name: 04_broken_size_runs
-- Styles with a size sold out today while another size has over 28 days of cover.
WITH today AS (SELECT MAX(date) AS d FROM daily),
status AS (
  SELECT d.style, d.size, d.closing, p.daily_demand,
         d.closing / MAX(p.daily_demand, 0.001) AS cover
  FROM daily d JOIN today ON d.date = today.d JOIN plan p ON p.style = d.style AND p.size = d.size
)
SELECT st.style, s.category, s.abc,
       GROUP_CONCAT(CASE WHEN closing = 0 THEN size END, ' ') AS sold_out,
       GROUP_CONCAT(CASE WHEN closing > 1 AND cover > 28 THEN size END, ' ') AS sitting,
       ROUND(SUM(CASE WHEN closing = 0 THEN daily_demand ELSE 0 END), 2) AS daily_demand_missed
FROM status st JOIN styles s USING (style)
GROUP BY st.style
HAVING sold_out IS NOT NULL AND sitting IS NOT NULL
ORDER BY daily_demand_missed DESC
LIMIT 15;

-- name: 05_weekly_sales_trend
-- Units by category for the last 6 weeks, with the change on the week before.
WITH weeks AS (
  SELECT s.category, CAST((julianday((SELECT MAX(date) FROM daily)) - julianday(d.date)) / 7 AS INT) AS weeks_ago,
         SUM(d.sold) AS units
  FROM daily d JOIN styles s USING (style)
  GROUP BY s.category, weeks_ago
),
changes AS (
  SELECT category, weeks_ago, units,
         ROUND(100.0 * units / LAG(units) OVER (PARTITION BY category ORDER BY weeks_ago DESC) - 100, 1) AS change_pct
  FROM weeks WHERE weeks_ago <= 6
)
SELECT * FROM changes WHERE weeks_ago <= 5 ORDER BY category, weeks_ago DESC;

-- name: 06_abc_summary
SELECT abc, COUNT(*) AS styles, ROUND(SUM(revenue)) AS revenue_rs,
       ROUND(100.0 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 1) AS revenue_pct,
       SUM(held) AS stocked_in_store
FROM styles GROUP BY abc ORDER BY abc;

-- name: 07_reorder_today
-- Units to order by supply route for sizes at or below their reorder point.
SELECT s.route, s.abc, COUNT(*) AS sizes_below_rop,
       CAST(SUM(p.order_up_to - p.on_hand - p.on_order) AS INT) AS units_to_order,
       ROUND(SUM((p.order_up_to - p.on_hand - p.on_order) * s.cost)) AS order_value_rs
FROM plan p JOIN styles s USING (style)
WHERE s.held = 1 AND p.on_hand + p.on_order <= p.rop
GROUP BY s.route, s.abc
ORDER BY s.route, s.abc;

-- name: 08_days_of_cover
-- Days of cover by category and size at current demand.
SELECT s.category,
       ROUND(SUM(CASE WHEN p.size = 'XS' THEN p.on_hand END) / SUM(CASE WHEN p.size = 'XS' THEN p.daily_demand END), 1) AS xs,
       ROUND(SUM(CASE WHEN p.size = 'S' THEN p.on_hand END) / SUM(CASE WHEN p.size = 'S' THEN p.daily_demand END), 1) AS s,
       ROUND(SUM(CASE WHEN p.size = 'M' THEN p.on_hand END) / SUM(CASE WHEN p.size = 'M' THEN p.daily_demand END), 1) AS m,
       ROUND(SUM(CASE WHEN p.size = 'L' THEN p.on_hand END) / SUM(CASE WHEN p.size = 'L' THEN p.daily_demand END), 1) AS l,
       ROUND(SUM(CASE WHEN p.size = 'XL' THEN p.on_hand END) / SUM(CASE WHEN p.size = 'XL' THEN p.daily_demand END), 1) AS xl,
       ROUND(SUM(CASE WHEN p.size = 'XXL' THEN p.on_hand END) / SUM(CASE WHEN p.size = 'XXL' THEN p.daily_demand END), 1) AS xxl
FROM plan p JOIN styles s USING (style)
GROUP BY s.category ORDER BY s.category;

-- name: 09_slow_stock
-- Stock in sizes that have not sold for 28 days, by category.
WITH recent AS (
  SELECT style, size, SUM(sold) AS sold FROM daily
  WHERE date > (SELECT date(MAX(date), '-28 days') FROM daily) GROUP BY style, size
)
SELECT s.category, COUNT(*) AS sizes, CAST(SUM(p.on_hand) AS INT) AS units, ROUND(SUM(p.on_hand * s.cost)) AS value_rs
FROM plan p JOIN recent r ON r.style = p.style AND r.size = p.size JOIN styles s ON s.style = p.style
WHERE r.sold = 0 AND p.on_hand > 0
GROUP BY s.category ORDER BY value_rs DESC;

-- name: 10_own_stock_vs_partner
-- Sales, margin after returns, and stock for warehouse brands against partner-outlet brands, last 13 weeks.
WITH period AS (
  SELECT d.style, SUM(d.sold) AS sold, SUM(d.returned) AS returned, SUM(d.closing) / 91.0 AS avg_stock
  FROM daily d WHERE d.date > (SELECT date(MAX(date), '-91 days') FROM daily) GROUP BY d.style
)
SELECT s.route, COUNT(*) AS styles, SUM(p.sold) AS sold,
       ROUND(SUM((p.sold - p.returned) * s.margin)) AS net_margin_rs,
       ROUND(SUM(p.avg_stock * s.cost)) AS avg_stock_value_rs,
       ROUND(SUM((p.sold - p.returned) * s.margin) / SUM(p.avg_stock * s.cost), 2) AS margin_per_rupee_of_stock
FROM period p JOIN styles s USING (style)
GROUP BY s.route;
