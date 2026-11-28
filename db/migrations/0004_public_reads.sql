BEGIN;
SET LOCAL search_path=public,pg_catalog;
CREATE FUNCTION public.station_map_point(requested_id text)
RETURNS TABLE(latitude numeric,longitude numeric,coord_source text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
  SELECT display_latitude,display_longitude,coord_source FROM public.stations
  WHERE id=requested_id AND is_pilot AND coord_status IN ('plausible','confirmed')
$$;
REVOKE ALL ON FUNCTION public.station_map_point(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.station_map_point(text) TO anon,authenticated;

CREATE FUNCTION public.read_time_status(as_of timestamptz, last_reading timestamptz, issued_input timestamptz,
  issued_status text, available boolean, target_day date, rollback boolean)
RETURNS TABLE(effective_status text, station_stale boolean,input_stale boolean,outlook_active boolean,
  outlook_expired boolean,has_newer_readings boolean,is_rolled_back boolean)
LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
  WITH dates AS (SELECT (as_of AT TIME ZONE 'Asia/Kolkata')::date AS today),
  flags AS (SELECT today,coalesce(today-(last_reading AT TIME ZONE 'Asia/Kolkata')::date>7,true) AS stale_station,
    coalesce(today-(issued_input AT TIME ZONE 'Asia/Kolkata')::date>7,true) AS stale_input FROM dates),
  state AS (SELECT *,coalesce(available AND NOT stale_input AND today<=target_day,false) AS active FROM flags)
  SELECT CASE WHEN stale_station OR stale_input THEN 'insufficient_data' ELSE coalesce(issued_status,'insufficient_data') END,
    stale_station,stale_input,active,coalesce(available,false) AND NOT active,coalesce(last_reading>issued_input,false),rollback FROM state
$$;
GRANT SELECT(coord_source,coord_note,quality_note) ON stations TO anon,authenticated;
CREATE VIEW v_current_status WITH(security_invoker=true) AS
SELECT a.id AS area_id,a.name AS area_name,s.id AS station_id,s.display_name,s.district,s.coord_status,
  s.coord_source,s.coord_note,pt.latitude AS display_latitude,pt.longitude AS display_longitude,s.quality_note,s.last_measured_at,
  p.id AS publication_id,p.published_at,p.note AS publication_note,w.id,w.outlook_id,w.issued_at,w.measured_at,
  w.measurement_day,w.latest_depth_m,w.baseline_day,w.baseline_depth_m,w.observed_duration_days,w.observed_window_valid_days,
  w.observed_change_m,w.observed_percentile,w.observed_reference_n,w.observed_reference_years,w.observed_state,
  w.forecast_change_m,w.forecast_percentile,w.forecast_reference_n,w.forecast_reference_years,w.forecast_state,
  w.status,w.trigger,w.severity_band,w.observed_evidence,w.forecast_evidence,w.evidence_band,w.severity_capped,
  w.missing_days_28,w.season_depth_percentile,w.l0_stress,w.catalog_version,w.evidence_reason,w.status_reason,w.action_text,w.is_new_watch,
  o.available AS outlook_available,o.unavailable_reason AS outlook_unavailable_reason,o.target_day,o.predicted_depth_m,
  o.predicted_change_m,o.interval_lo_m,o.interval_hi_m,o.model_version_id,rt.effective_status,rt.station_stale,
  rt.input_stale,rt.outlook_active,rt.has_newer_readings,rt.is_rolled_back
FROM areas a JOIN stations s ON s.id=a.station_id AND s.is_pilot
LEFT JOIN publications p ON p.is_current
LEFT JOIN issued_warnings w ON w.publication_id=p.id AND w.station_id=s.id
LEFT JOIN issued_outlooks o ON o.publication_id=p.id AND o.station_id=s.id
LEFT JOIN LATERAL public.station_map_point(s.id) pt ON true
CROSS JOIN LATERAL public.read_time_status(now(),s.last_measured_at,w.measured_at,w.status,o.available,o.target_day,
  coalesce(p.id<>(SELECT id FROM publications ORDER BY published_at DESC,id DESC LIMIT 1),false)) rt;

CREATE VIEW v_unverified_stations WITH(security_invoker=true) AS
  SELECT id AS station_id,display_name,district,coord_status,coord_note FROM stations WHERE is_pilot AND coord_status IN ('conflict','unverified');
CREATE VIEW v_issued_history WITH(security_invoker=true) AS
  SELECT w.*,p.published_at,o.available,o.target_day,o.unavailable_reason,o.predicted_depth_m,o.predicted_change_m,
    o.interval_lo_m,o.interval_hi_m,o.model_version_id FROM issued_warnings w JOIN publications p ON p.id=w.publication_id
    LEFT JOIN issued_outlooks o ON o.id=w.outlook_id;
CREATE VIEW v_report_card WITH(security_invoker=true) AS
  SELECT e.*,m.algorithm,m.purpose,m.training_label_source,m.scope,m.training_subset_fingerprint,m.cleaning_config_version,
    m.feature_config_version,m.model_config_version,m.params,m.seed,m.training_cutoff,m.code_version,m.periods,m.backtest_summary,
    m.created_at AS model_created_at FROM station_model_evaluations e JOIN publications p ON p.id=e.publication_id AND p.is_current
    LEFT JOIN model_versions m ON m.id=e.model_version_id;
REVOKE ALL ON v_current_status,v_unverified_stations,v_issued_history,v_report_card FROM PUBLIC,anon,authenticated;
GRANT SELECT ON v_current_status,v_unverified_stations,v_issued_history,v_report_card TO anon,authenticated;
COMMIT;
