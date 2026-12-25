-- DuckDB SQL. Run from the extracted dataset folder.
SET TimeZone='Asia/Kolkata';
CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv('orders.csv', all_varchar=true);
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('stores.csv');
CREATE OR REPLACE TABLE assignments AS SELECT * FROM read_csv('experiment_assignment.csv');
CREATE OR REPLACE TABLE rider_costs AS SELECT * FROM read_csv('cost_rider_by_hour.csv');
CREATE OR REPLACE TABLE costs AS SELECT * FROM read_json_auto('cost_sheet.json');

-- Convert timezone and city aliases BEFORE deduplication.
CREATE OR REPLACE TABLE normalized AS
SELECT * EXCLUDE(city,created_at,gmv,discount,delivery_fee,promised_minutes,delivered_minutes,is_test),
 CASE lower(trim(city))
  WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
  WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
  WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
  WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad'
  ELSE trim(city) END AS city,
 CASE WHEN source_system='legacy_pos'
  THEN CAST(created_at AS TIMESTAMPTZ) AT TIME ZONE 'Asia/Kolkata'
  ELSE CAST(created_at AS TIMESTAMP) END AS placed_ist,
 gmv::DECIMAL(14,2) AS gmv, discount::DECIMAL(14,2) AS discount,
 delivery_fee::DECIMAL(14,2) AS delivery_fee,
 promised_minutes::INTEGER AS promised_minutes,
 delivered_minutes::DOUBLE AS delivered_minutes, is_test::BOOLEAN AS is_test
FROM raw_orders;
CREATE OR REPLACE TABLE deduplicated AS
SELECT * FROM normalized
QUALIFY row_number() OVER(PARTITION BY order_id ORDER BY source_system,placed_ist)=1;
CREATE OR REPLACE TABLE delivered AS
SELECT * FROM deduplicated WHERE NOT is_test AND status='DELIVERED';

-- Refund IDs use '<original order ID>-R'. Attribute refunds to the original
-- delivered order's city, placement date and hour band, not the refund timestamp.
CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id,'-R$','') AS original_order_id,
 -sum(gmv) AS refunded_gmv
FROM deduplicated WHERE NOT is_test AND status='REFUNDED' GROUP BY 1;
CREATE OR REPLACE TABLE launch_orders AS
SELECT d.*, coalesce(r.refunded_gmv,0) AS refunded_gmv,
 d.gmv-coalesce(r.refunded_gmv,0) AS net_gmv,
 extract(hour FROM placed_ist)::INTEGER AS hour_ist,
 CASE WHEN extract(hour FROM placed_ist)<4 THEN 'night' ELSE 'day' END AS hour_band
FROM delivered d LEFT JOIN refunds r ON r.original_order_id=d.order_id
WHERE placed_ist>=TIMESTAMP '2026-09-28 00:00:00';

-- Refund-adjusted goods revenue follows the cost-sheet margin formula:
-- 22% * (GMV - refunded GMV - discount) + delivery fee.
-- The sheet states 22%*(GMV-discount)+fee but does not specify refund economics.
-- Explicit assumption: apply the same 22% to original-order net GMV; do not
-- subtract the full refund again or reverse delivery fees/fulfillment costs.
CREATE OR REPLACE TABLE economics AS
SELECT o.*, c.gross_margin_on_goods*(o.net_gmv-o.discount)+o.delivery_fee AS net_revenue,
 r.rider_cost_per_order AS rider_cost, c.packaging_cost_per_order AS packaging_cost,
 c.gross_margin_on_goods*(o.net_gmv-o.discount)+o.delivery_fee
 -r.rider_cost_per_order-c.packaging_cost_per_order AS contribution_before_store
FROM launch_orders o JOIN rider_costs r ON r.hour=o.hour_ist CROSS JOIN costs c;

-- Complete store-night calendar, including nights with zero orders.
-- The 16-week ORDER window ends 22 November; later refund rows do not extend it.
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id,s.city,dates.night_date::DATE AS night_date,
 c.night_store_cost_per_store_per_night_inr AS store_cost,
 count(e.order_id) AS night_orders
FROM stores s CROSS JOIN costs c
CROSS JOIN generate_series(TIMESTAMP '2026-09-28',
 (SELECT max(placed_ist)::DATE::TIMESTAMP FROM delivered),INTERVAL 1 DAY) dates(night_date)
LEFT JOIN economics e ON e.store_id=s.store_id AND e.hour_band='night'
 AND e.placed_ist::DATE=dates.night_date::DATE
WHERE s.night_enabled GROUP BY ALL;
CREATE OR REPLACE TABLE contribution_by_band AS
SELECT hour_band,count(*) AS orders,sum(net_gmv) AS net_gmv,
 sum(net_revenue) AS net_revenue,sum(rider_cost) AS rider_cost,
 sum(packaging_cost) AS packaging_cost,
 CASE WHEN hour_band='night' THEN (SELECT sum(store_cost) FROM store_nights) ELSE 0 END AS store_cost,
 (sum(contribution_before_store)-CASE WHEN hour_band='night'
 THEN (SELECT sum(store_cost) FROM store_nights) ELSE 0 END)/count(*) AS cm_per_order
FROM economics GROUP BY hour_band;
CREATE OR REPLACE TABLE contribution_by_city AS
SELECT e.city,count(*) AS night_orders,
 (sum(e.contribution_before_store)-s.store_cost)/count(*) AS night_cm_per_order
FROM economics e JOIN (SELECT city,sum(store_cost) AS store_cost FROM store_nights GROUP BY city) s USING(city)
WHERE e.hour_band='night' GROUP BY e.city,s.store_cost;
CREATE OR REPLACE TABLE experiment_frequency AS
SELECT a.experiment_group,count(*) AS assigned_users,
 sum(coalesce(n.night_orders,0)) AS night_orders,
 avg(coalesce(n.night_orders,0)) AS orders_per_assigned_user
FROM assignments a
LEFT JOIN (SELECT customer_id,count(*) AS night_orders FROM launch_orders WHERE hour_band='night' GROUP BY customer_id) n USING(customer_id)
WHERE a.assigned_at>=DATE '2026-09-28'
GROUP BY a.experiment_group;

-- ANSWER QUERIES

-- Q1. How many cleaned delivered orders, all 16 weeks?
SELECT count(*) AS delivered_orders FROM delivered;

-- Q2. Rank cities by net GMV since launch.
SELECT rank() OVER (ORDER BY sum(net_gmv) DESC) AS city_rank, city, round(sum(net_gmv),2) AS net_gmv_inr FROM launch_orders GROUP BY city ORDER BY city_rank;

-- Q3. Share of orders since launch that are night orders.
SELECT count(*) FILTER (WHERE hour_band='night') AS night_orders, count(*) AS all_orders, round(100.0*count(*) FILTER (WHERE hour_band='night')/count(*),4) AS night_share_pct FROM launch_orders;

-- Q4. Average GMV per night and day order since launch.
SELECT hour_band, count(*) AS orders, round(avg(gmv),4) AS aov_inr FROM launch_orders GROUP BY hour_band ORDER BY hour_band;

-- Q5. On-time percentage for night and day since launch.
SELECT hour_band, count(*) FILTER (WHERE delivered_minutes<=promised_minutes) AS on_time_orders, count(*) AS orders, round(100.0*count(*) FILTER (WHERE delivered_minutes<=promised_minutes)/count(*),4) AS on_time_pct FROM launch_orders GROUP BY hour_band ORDER BY hour_band;

-- Q6. Contribution margin per night and day order since launch.
SELECT hour_band, orders, round(net_revenue,2) AS net_revenue_inr, round(rider_cost,2) AS rider_cost_inr, round(packaging_cost,2) AS packaging_cost_inr, round(store_cost,2) AS store_cost_inr, round(cm_per_order,4) AS cm_per_order_inr FROM contribution_by_band ORDER BY hour_band;

-- Q7. City with the most negative night contribution margin per order.
SELECT city, night_orders, round(night_cm_per_order,4) AS cm_per_night_order_inr FROM contribution_by_city ORDER BY night_cm_per_order LIMIT 1;

-- Q8. Night repeat rate since launch.
WITH customer_nights AS (SELECT customer_id, count(*) AS n FROM launch_orders WHERE hour_band='night' GROUP BY customer_id) SELECT count(*) AS night_customers, count(*) FILTER (WHERE n>=2) AS repeat_night_customers, round(100.0*count(*) FILTER (WHERE n>=2)/count(*),4) AS night_repeat_pct FROM customer_nights;

-- Q9. Refunded GMV as a percentage of GMV for night and day.
SELECT hour_band, round(sum(refunded_gmv),2) AS refunded_gmv_inr, round(sum(gmv),2) AS gmv_inr, round(100.0*sum(refunded_gmv)/sum(gmv),4) AS refund_rate_pct FROM launch_orders GROUP BY hour_band ORDER BY hour_band;

-- Q10. Duplicate order rows removed.
SELECT (SELECT count(*) FROM raw_orders)-(SELECT count(*) FROM deduplicated) AS duplicate_rows_removed;

-- Q11. Raw rows with UTC timestamps.
SELECT count(*) AS utc_raw_rows FROM raw_orders WHERE ends_with(created_at,'Z');

-- Q12. Night orders per assigned user and free-delivery lift.
SELECT experiment_group, assigned_users, night_orders, round(orders_per_assigned_user,6) AS night_orders_per_assigned_user, round(100.0*((SELECT orders_per_assigned_user FROM experiment_frequency WHERE experiment_group='free_delivery')/(SELECT orders_per_assigned_user FROM experiment_frequency WHERE experiment_group='control')-1),4) AS free_delivery_lift_pct FROM experiment_frequency ORDER BY experiment_group;
