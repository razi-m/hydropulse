-- Run on a disposable migrated Postgres database. No data changes.
DO $test$
DECLARE
  reader text;
  relation text;
BEGIN
  FOREACH reader IN ARRAY ARRAY['anon', 'authenticated'] LOOP
    FOREACH relation IN ARRAY ARRAY['stations', 'areas', 'readings', 'daily_levels',
      'source_snapshots', 'ingestion_runs', 'station_aliases', 'run_snapshots', 'public_refresh_status'] LOOP
      IF has_any_column_privilege(reader, 'public.' || relation, 'INSERT, UPDATE')
        OR has_table_privilege(reader, 'public.' || relation, 'DELETE, TRUNCATE') THEN
        RAISE EXCEPTION '% can change %', reader, relation;
      END IF;
    END LOOP;
    IF has_column_privilege(reader, 'public.stations', 'source_key', 'SELECT')
      OR has_column_privilege(reader, 'public.readings', 'snapshot_id', 'SELECT')
      OR has_column_privilege(reader, 'public.source_snapshots', 'local_path', 'SELECT')
      OR has_column_privilege(reader, 'public.source_snapshots', 'validation_note', 'SELECT')
      OR has_any_column_privilege(reader, 'public.ingestion_runs', 'SELECT')
      OR has_any_column_privilege(reader, 'public.station_aliases', 'SELECT')
      OR has_any_column_privilege(reader, 'public.run_snapshots', 'SELECT') THEN
      RAISE EXCEPTION '% can read private ingestion data', reader;
    END IF;
    IF NOT has_column_privilege(reader, 'public.readings', 'quality_flag', 'SELECT')
      OR NOT has_column_privilege(reader, 'public.daily_levels', 'median_depth_m', 'SELECT')
      OR NOT has_column_privilege(reader, 'public.public_refresh_status', 'last_success_at', 'SELECT') THEN
      RAISE EXCEPTION '% lacks required public access', reader;
    END IF;
  END LOOP;
  IF NOT (SELECT relrowsecurity FROM pg_class WHERE oid = 'public.readings'::regclass) THEN
    RAISE EXCEPTION 'readings requires row-level security';
  END IF;
END
$test$;
