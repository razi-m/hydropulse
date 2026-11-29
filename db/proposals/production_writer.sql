-- Review-only production writer proposal. Apply only after separate live authorization.
-- Apply as the owner of migrations 0001-0004. This file contains no credentials.
BEGIN;

CREATE ROLE hydropulse_writer NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
-- Password remains null until supplied by an administrator through a secure channel.
CREATE ROLE hydropulse_producer LOGIN INHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS
  IN ROLE hydropulse_writer;

GRANT USAGE ON SCHEMA public TO hydropulse_writer;

-- Source keys, snapshot links and private operational metadata in these tables
-- are required for ingestion, conflict resolution, and evaluation attachment.
GRANT SELECT, INSERT ON public.stations, public.station_aliases, public.areas,
  public.source_snapshots, public.ingestion_runs, public.run_snapshots,
  public.readings, public.daily_levels, public.public_refresh_status,
  public.publications, public.publication_snapshots, public.model_versions,
  public.model_version_snapshots, public.publication_models, public.station_model_evaluations,
  public.issued_outlooks, public.issued_warnings
TO hydropulse_writer;

-- Rows associated with publication history and model artifacts are append-only.
-- Publication pointer changes and a rollback note are the only updates to headers.
GRANT UPDATE (is_current, note) ON public.publications TO hydropulse_writer;
GRANT UPDATE (
  source_name, display_name, district, district_lgd_code, display_latitude,
  display_longitude, coord_status, coord_source, coord_note, is_pilot,
  quality_note, first_measured_at, last_measured_at
) ON public.stations TO hydropulse_writer;
GRANT UPDATE (name, boundary_geojson, boundary_source) ON public.areas TO hydropulse_writer;
GRANT UPDATE (
  source_url, size_bytes, source_last_modified, fetched_at, local_path,
  latest_measured_at, validation_status, validated_at, validation_note, retained
) ON public.source_snapshots TO hydropulse_writer;
GRANT UPDATE (finished_at, status, processing_fingerprint, counts, gate_results, note, error)
  ON public.ingestion_runs TO hydropulse_writer;
GRANT UPDATE (depth_m, quality_flag, snapshot_id) ON public.readings TO hydropulse_writer;
GRANT UPDATE (median_depth_m, n_readings, n_flagged), DELETE ON public.daily_levels TO hydropulse_writer;
GRANT UPDATE (
  resource_label, last_attempt_at, last_attempt_status, last_success_at, last_source_change_at,
  latest_downloaded_md5, latest_validated_md5, latest_published_md5, latest_measured_at
) ON public.public_refresh_status TO hydropulse_writer;

-- Use native identity defaults and INSERT ... RETURNING. Do not grant direct
-- sequence access or pg_catalog administration. Existing trigger functions run
-- as part of inserts/updates; the publisher does not call them directly.
DO $$
DECLARE
  relation text;
BEGIN
  FOREACH relation IN ARRAY ARRAY[
    'stations', 'station_aliases', 'areas', 'source_snapshots', 'ingestion_runs', 'run_snapshots',
    'readings', 'daily_levels', 'public_refresh_status', 'publications', 'publication_snapshots',
    'model_versions', 'model_version_snapshots', 'publication_models', 'station_model_evaluations',
    'issued_outlooks', 'issued_warnings'
  ] LOOP
    EXECUTE format('CREATE POLICY publisher_read ON public.%I FOR SELECT TO hydropulse_writer USING (true)', relation);
    EXECUTE format('CREATE POLICY publisher_insert ON public.%I FOR INSERT TO hydropulse_writer WITH CHECK (true)', relation);
  END LOOP;
  FOREACH relation IN ARRAY ARRAY[
    'stations', 'areas', 'source_snapshots', 'ingestion_runs', 'readings',
    'daily_levels', 'public_refresh_status', 'publications'
  ] LOOP
    EXECUTE format('CREATE POLICY publisher_update ON public.%I FOR UPDATE TO hydropulse_writer USING (true) WITH CHECK (true)', relation);
  END LOOP;
END $$;
CREATE POLICY publisher_recompute ON public.daily_levels FOR DELETE TO hydropulse_writer USING (true);

-- Abort installation if inherited schema access would make the login an object
-- creator. Review changes to any pre-existing shared ACL independently.
DO $$
BEGIN
  IF has_schema_privilege('hydropulse_producer', 'public', 'CREATE') THEN
    RAISE EXCEPTION 'Production writer unexpectedly inherits CREATE on public';
  END IF;
END $$;

COMMIT;
