CREATE OR REPLACE FUNCTION grade_bias_by_rock(radius_m DOUBLE COMMENT 'How close, in metres, a drill sample must be to a block. 25 is the site method.')
RETURNS TABLE (rock STRING, paired_samples BIGINT, modelled_grade DOUBLE, assayed_grade DOUBLE, variance_pct DOUBLE)
COMMENT 'Drill assays against the block model, by rock type. Negative means the model reads too high.'
RETURN
  WITH sample AS (
    SELECT a.copper_grade_pct AS assayed, (a.depth_start_meters + a.depth_end_meters) / 2 AS m, d.*
    FROM drill_assay_logs a JOIN drill_holes d ON d.drill_hole_id = a.drill_hole_id),
  placed AS (
    SELECT assayed, collar_easting + m * cos(radians(dip_degrees)) * sin(radians(azimuth_degrees)) AS x,
           collar_northing + m * cos(radians(dip_degrees)) * cos(radians(azimuth_degrees)) AS y,
           collar_elevation - m * sin(radians(abs(dip_degrees))) AS z FROM sample)
  SELECT b.lithology_type, count(*), round(avg(b.copper_grade_pct_est), 4), round(avg(p.assayed), 4),
         round(100 * try_divide(avg(p.assayed) - avg(b.copper_grade_pct_est), avg(b.copper_grade_pct_est)), 1)
  FROM placed p
  JOIN geological_block_models b ON abs(b.centroid_x - p.x) <= radius_m AND abs(b.centroid_y - p.y) <= radius_m AND abs(b.centroid_z - p.z) <= radius_m
  GROUP BY b.lithology_type;
