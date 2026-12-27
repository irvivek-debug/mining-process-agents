SELECT
  COUNT_IF(bypass_valve_open) AS bypass_intervals,
  COUNT(*)                   AS intervals,
  COUNT(DISTINCT DATE(timestamp)) AS days
FROM crusher_states
