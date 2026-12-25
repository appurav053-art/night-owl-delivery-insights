# Zippto Night Owl — the 12-question answer table

## Scope and reproducibility

All money is INR. Night means **00:00 inclusive to 04:00 exclusive, IST**. Since launch means placement at or after **28 September 2026, 00:00 IST**. The order observation window ends **22 November 2026**. Q1 covers all 16 weeks; Q10 and Q11 describe the full raw input; other questions use delivered orders since launch.

Run `zippto_answers.sql` in DuckDB from the folder containing the extracted CSV and JSON files. The SQL builds the shared cleaned tables and then runs the exact answer queries shown below. No external data or credentials are required. For an independent cross-check, install `pandas` and `duckdb`, keep `verify_zippto.py` beside the SQL file, and run `python verify_zippto.py /path/to/extracted/dataset`.

## Cleaning and accounting decisions

- Normalize `legacy_pos` UTC timestamps to Asia/Kolkata; app timestamps are already IST. Normalize Bengaluru/Bangalore/BLR, Mumbai/Bombay, Gurugram/Gurgaon, Hyderabad/Hyd, including case and whitespace.
- Deduplicate by `order_id` after normalization. Although only 1,133 rows are exact raw duplicates, 3,702 rows duplicate an order. All duplicate order IDs have identical business fields after normalization; there are no conflicting normalized duplicates.
- Remove tests and retain delivered orders for analysis. Keep legitimate refund rows separately: their IDs use the original ID plus `-R`. Strip the suffix and aggregate negative GMV against the original delivered order. All 10,005 unique refunds match legitimate delivered orders.
- Attribute refunds to the original order’s city, placement date and night/day band, including observed refunds posted after the end of the order window. Refunds do not count as extra orders or incur extra rider/packaging costs.
- AOV uses original GMV; net GMV is original GMV minus the linked positive refund amount.
- Contribution uses **22% × (GMV − refunded GMV − discount) + delivery fee − hourly rider cost − ₹7 packaging**, then subtracts night-store costs. This applies the supplied goods-margin formula to refund-adjusted GMV; it is not an assumption that all GMV is revenue or that refunds are deducted a second time at full value. No rounding is applied to per-order revenue before aggregation.
- Explicit refund assumption: the sheet states 22% × (GMV − discount) + fee but does not specify refund recovery. We use net GMV, retain delivery fees and charge fulfillment once. A ₹100 refund reduces contribution by ₹22. Ignoring refunds would show −₹21.52/night order, still negative, rather than −₹24.36.
- Charge every night-enabled store **₹2,300 for every date** from 28 September through 22 November: 16 stores × 56 nights = 896 store-nights, costing ₹2,060,800. The complete calendar includes zero-order store-nights by construction; this dataset happens to contain **zero** such store-nights. Store costs are deducted in full at band/city level, not omitted when per-order allocation is impossible. Day orders receive no incremental night-store cost; the supplied sheet specifies no daytime fixed-store cost.
- Experiment frequency uses **all assigned users**, including users with no orders. Every launch-period delivered order maps to an assigned user. The lift is a descriptive frequency comparison, not by itself a significance or profitability claim.

## Answer table with producing queries

Queries reference the shared cleaned tables defined in `zippto_answers.sql`.

| # | Question | Answer | Producing DuckDB query |
|---|---|---|---|
| 1 | How many cleaned delivered orders, all 16 weeks? | 316,981 delivered orders. | `SELECT count(*) AS delivered_orders FROM delivered;` |
| 2 | Rank cities by net GMV since launch. | 1. Bengaluru: ₹32,123,771.74; 2. Mumbai: ₹29,164,027.49; 3. Gurugram: ₹17,017,372.66; 4. Hyderabad: ₹16,815,852.52. | `SELECT rank() OVER (ORDER BY sum(net_gmv) DESC) AS city_rank, city, round(sum(net_gmv),2) AS net_gmv_inr FROM launch_orders GROUP BY city ORDER BY city_rank;` |
| 3 | Share of orders since launch that are night orders. | 16.8904% (29,343 night orders / 173,726 delivered orders). | `SELECT count(*) FILTER (WHERE hour_band='night') AS night_orders, count(*) AS all_orders, round(100.0*count(*) FILTER (WHERE hour_band='night')/count(*),4) AS night_share_pct FROM launch_orders;` |
| 4 | Average GMV per night and day order since launch. | Night: ₹475.0760; day: ₹575.3008. | `SELECT hour_band, count(*) AS orders, round(avg(gmv),4) AS aov_inr FROM launch_orders GROUP BY hour_band ORDER BY hour_band;` |
| 5 | On-time percentage for night and day since launch. | Night: 80.3122% (23,566 / 29,343); day: 66.5840% (96,136 / 144,383). | `SELECT hour_band, count(*) FILTER (WHERE delivered_minutes<=promised_minutes) AS on_time_orders, count(*) AS orders, round(100.0*count(*) FILTER (WHERE delivered_minutes<=promised_minutes)/count(*),4) AS on_time_pct FROM launch_orders GROUP BY hour_band ORDER BY hour_band;` |
| 6 | Contribution margin per night and day order since launch. | Night: −₹24.3633 per order; day: ₹94.8829 per order. Total night store cost: ₹2,060,800. | `SELECT hour_band, orders, round(net_revenue,2) AS net_revenue_inr, round(rider_cost,2) AS rider_cost_inr, round(packaging_cost,2) AS packaging_cost_inr, round(store_cost,2) AS store_cost_inr, round(cm_per_order,4) AS cm_per_order_inr FROM contribution_by_band ORDER BY hour_band;` |
| 7 | City with the most negative night contribution margin per order. | Hyderabad: −₹54.6731 per night order (5,061 night orders). | `SELECT city, night_orders, round(night_cm_per_order,4) AS cm_per_night_order_inr FROM contribution_by_city ORDER BY night_cm_per_order LIMIT 1;` |
| 8 | Night repeat rate since launch. | 85.7159% (7,687 repeat night customers / 8,968 customers with ≥1 night order). | `WITH customer_nights AS (SELECT customer_id, count(*) AS n FROM launch_orders WHERE hour_band='night' GROUP BY customer_id) SELECT count(*) AS night_customers, count(*) FILTER (WHERE n>=2) AS repeat_night_customers, round(100.0*count(*) FILTER (WHERE n>=2)/count(*),4) AS night_repeat_pct FROM customer_nights;` |
| 9 | Refunded GMV as a percentage of GMV for night and day. | Night: 2.7188% (₹378,998.28 / ₹13,940,154.26); day: 1.8104% (₹1,503,782.75 / ₹83,063,651.18). | `SELECT hour_band, round(sum(refunded_gmv),2) AS refunded_gmv_inr, round(sum(gmv),2) AS gmv_inr, round(100.0*sum(refunded_gmv)/sum(gmv),4) AS refund_rate_pct FROM launch_orders GROUP BY hour_band ORDER BY hour_band;` |
| 10 | Duplicate order rows removed. | 3,702 duplicate rows removed across the full raw file (3,477 delivered, 102 cancelled, 123 refunded). | `SELECT (SELECT count(*) FROM raw_orders)-(SELECT count(*) FROM deduplicated) AS duplicate_rows_removed;` |
| 11 | Raw rows with UTC timestamps. | 102,224 raw rows, all legacy_pos timestamps ending in Z; counted before cleaning. | `SELECT count(*) AS utc_raw_rows FROM raw_orders WHERE ends_with(created_at,'Z');` |
| 12 | Night orders per assigned user and free-delivery lift. | Free delivery: 0.746706 night orders per assigned user (15,754 / 21,098); control: 0.650129 (13,589 / 20,902). Free-delivery lift: 14.8550%. | `SELECT experiment_group, assigned_users, night_orders, round(orders_per_assigned_user,6) AS night_orders_per_assigned_user, round(100.0*((SELECT orders_per_assigned_user FROM experiment_frequency WHERE experiment_group='free_delivery')/(SELECT orders_per_assigned_user FROM experiment_frequency WHERE experiment_group='control')-1),4) AS free_delivery_lift_pct FROM experiment_frequency ORDER BY experiment_group;` |

## Data-quality audit

Counts below follow normalization → order-ID deduplication → test exclusion → delivered-only selection. Issue counts can overlap; they should not all be added together.

| Step / issue | Rows affected or remaining | Treatment |
|---|---:|---|
| Raw input | 340,249 | Includes delivered, cancelled, refunded and test rows |
| UTC timestamps | 102,224 raw rows | Convert to IST before time filtering and deduplication |
| Noncanonical city strings | 102,359 raw rows | Normalize aliases, case and whitespace; all resulting cities agree with store city |
| Duplicate rows | 3,702 removed | 336,547 unique row IDs remain |
| Test rows after deduplication | 900 removed | 335,647 non-test rows remain; 870 delivered tests and 30 cancelled tests |
| Non-test cancelled orders | 8,661 excluded | Not delivered |
| Non-test refund rows | 10,005 retained separately | Linked to original orders; not counted as delivered orders |
| Cleaned delivered orders | 316,981 | All 16 weeks |
| Cleaned delivered orders since launch | 173,726 | 29,343 night; 144,383 day |

## Contribution build-up

| INR since launch | Night | Day |
|---|---:|---:|
| Net GMV | 13,561,155.98 | 81,559,868.43 |
| Net revenue after discounts and refunds, including delivery fees | 3,253,201.95 | 19,736,432.55 |
| Rider cost | 1,701,894.00 | 5,026,270.00 |
| Packaging cost | 205,401.00 | 1,010,681.00 |
| Night-store cost | 2,060,800.00 | 0.00 |
| Contribution margin per order | **−24.3633** | **94.8829** |

Night contribution per order by city: Bengaluru −₹4.6924; Mumbai −₹12.3390; Gurugram −₹53.4877; Hyderabad −₹54.6731. Thus **none of the four cities is margin-positive at night under the supplied costs**.

## Validation and limitations

All 12 answers were independently recomputed with pandas and checked against DuckDB. Checks also covered normalized duplicate consistency, IST conversion across launch midnight, the exclusive 04:00 boundary, refund linkage, unique experiment assignments, enabled-store eligibility, and the full 56-night cost calendar. All passed. There are no missing promised or delivered minutes among launch-period delivered orders.

This deliverable covers the requested 12 questions. The broader brief’s dashboard, statistical experiment report, CFO memo and AI-judgment section are not included. No dashboard or public GitHub/report link has been created, and the uploaded data has not been published or sent to an external service.
