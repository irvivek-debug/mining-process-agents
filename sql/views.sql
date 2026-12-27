CREATE OR REPLACE VIEW work_order_facts AS
SELECT w.work_order_id, w.asset_id, a.asset_name, a.asset_type, a.criticality_rating, w.status, w.priority,
       CAST(w.created_at AS DATE) AS created_date, w.repair_cost
FROM erp_work_orders w
JOIN assets a ON a.asset_id = w.asset_id;
CREATE OR REPLACE VIEW haul_facts AS
SELECT h.route_id, r.source_location, r.destination_location, CAST(h.timestamp AS DATE) AS haul_date, h.trip_count,
       h.mean_payload_tons * h.trip_count AS tonnes_moved, h.mean_queue_wait_mins * h.trip_count AS queue_minutes,
       h.mean_cycle_time_mins * h.trip_count AS cycle_minutes
FROM haul_cycle_log h
JOIN haulage_routes r ON r.route_id = h.route_id;
CREATE OR REPLACE VIEW plant_facts AS
SELECT CAST(m.timestamp AS DATE) AS plant_date, m.concentrator_id, m.feed_grade_pct, m.recovery_rate_pct, m.tailings_grade_pct,
       c.gap_size_setting_mm, c.feed_rate_tph
FROM metallurgical_recovery m
JOIN crusher_states c ON CAST(c.timestamp AS DATE) = CAST(m.timestamp AS DATE);
CREATE OR REPLACE VIEW spend_facts AS
SELECT t.transaction_id, t.contract_id, t.vendor_name, t.part_number, t.transaction_date, t.paid_unit_price, c.agreed_unit_price,
       CASE WHEN t.contract_id IS NULL THEN 'No contract' WHEN t.transaction_date BETWEEN c.effective_from AND c.effective_to THEN 'In term' ELSE 'Out of term' END AS cover
FROM contract_transactions t
LEFT JOIN contracts c ON c.contract_id = t.contract_id;
