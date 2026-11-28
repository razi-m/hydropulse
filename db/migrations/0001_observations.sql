BEGIN;
SET LOCAL search_path = public, pg_catalog;
CREATE TABLE stations (
  id text PRIMARY KEY CHECK (id ~ '^st_[0-9a-f]{12}$'),
  source_key text NOT NULL UNIQUE, source_name text NOT NULL, display_name text NOT NULL,
  district text NOT NULL, district_lgd_code text,
  source_latitude numeric(9,6) NOT NULL, source_longitude numeric(9,6) NOT NULL,
  display_latitude numeric(9,6) NOT NULL, display_longitude numeric(9,6) NOT NULL,
  coord_status text NOT NULL DEFAULT 'unverified' CHECK (coord_status IN ('unverified','plausible','conflict','confirmed')),
  coord_source text, coord_note text, is_pilot boolean NOT NULL DEFAULT false, quality_note text,
  first_measured_at timestamptz, last_measured_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  CHECK ((display_latitude,display_longitude) = (source_latitude,source_longitude) OR nullif(trim(coord_source),'') IS NOT NULL),
  CHECK ((first_measured_at IS NULL) = (last_measured_at IS NULL) AND first_measured_at <= last_measured_at)
);
CREATE INDEX station_pilot_coordinates ON stations(is_pilot,coord_status);
CREATE FUNCTION public.prepare_station() RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN
  IF TG_OP = 'UPDATE' AND (NEW.id, NEW.source_key, NEW.source_latitude, NEW.source_longitude)
    IS DISTINCT FROM (OLD.id, OLD.source_key, OLD.source_latitude, OLD.source_longitude) THEN
    RAISE EXCEPTION 'Source station identity is immutable';
  END IF;
  NEW.display_latitude := coalesce(NEW.display_latitude, NEW.source_latitude);
  NEW.display_longitude := coalesce(NEW.display_longitude, NEW.source_longitude);
  RETURN NEW;
END $$;
CREATE TRIGGER station_identity BEFORE INSERT OR UPDATE ON stations FOR EACH ROW EXECUTE FUNCTION public.prepare_station();
CREATE TABLE station_aliases (
  source_key text PRIMARY KEY, station_id text NOT NULL REFERENCES stations, reason text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);
-- The writer supplies the initial alias in the same transaction, after the station row.
CREATE FUNCTION public.require_initial_alias() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE station text;
BEGIN
  IF TG_TABLE_NAME='stations' THEN station := NEW.id; ELSE station := OLD.station_id; END IF;
  IF EXISTS (SELECT FROM public.stations s WHERE s.id=station AND NOT EXISTS
    (SELECT FROM public.station_aliases a WHERE a.source_key=s.source_key AND a.station_id=s.id AND a.reason='initial')) THEN
    RAISE EXCEPTION 'Missing initial station alias';
  END IF;
  RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER initial_station_alias AFTER INSERT ON stations DEFERRABLE INITIALLY DEFERRED
  FOR EACH ROW EXECUTE FUNCTION public.require_initial_alias();
CREATE CONSTRAINT TRIGGER protect_initial_alias AFTER UPDATE OR DELETE ON station_aliases DEFERRABLE INITIALLY DEFERRED
  FOR EACH ROW EXECUTE FUNCTION public.require_initial_alias();
CREATE TABLE areas (
  id text PRIMARY KEY, name text NOT NULL, station_id text NOT NULL UNIQUE REFERENCES stations,
  boundary_geojson jsonb, boundary_source text,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  CHECK (id = 'ar_' || substr(station_id,4)),
  CHECK (boundary_geojson IS NULL OR nullif(trim(boundary_source),'') IS NOT NULL)
);
CREATE TABLE source_snapshots (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, resource_id text NOT NULL, source_url text NOT NULL,
  md5 text NOT NULL CHECK (md5 ~ '^[0-9a-f]{32}$'), size_bytes bigint NOT NULL CHECK (size_bytes > 0),
  source_last_modified timestamptz, fetched_at timestamptz NOT NULL, local_path text NOT NULL,
  latest_measured_at timestamptz, validation_status text NOT NULL DEFAULT 'pending'
    CHECK (validation_status IN ('pending','valid','invalid')),
  validated_at timestamptz, validation_note text, retained boolean NOT NULL DEFAULT true, UNIQUE(resource_id,md5)
);
CREATE TABLE ingestion_runs (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  started_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz,
  trigger text NOT NULL CHECK (trigger IN ('scheduled','manual','initial')),
  status text NOT NULL CHECK (status IN ('running','succeeded','skipped_unchanged','failed','quality_gate_failed','abandoned')),
  processing_fingerprint text, counts jsonb, gate_results jsonb, note text, error text,
  CHECK (status <> 'running' OR finished_at IS NULL)
);
CREATE UNIQUE INDEX single_running_ingestion ON ingestion_runs(status) WHERE status = 'running';
CREATE TABLE run_snapshots (
  run_id bigint REFERENCES ingestion_runs, snapshot_id bigint REFERENCES source_snapshots,
  role text NOT NULL CHECK (role IN ('fetched','reused')), PRIMARY KEY(run_id,snapshot_id)
);
CREATE TABLE readings (
  station_id text REFERENCES stations, measured_at timestamptz, depth_m numeric(8,3) NOT NULL,
  quality_flag text NOT NULL DEFAULT 'ok' CHECK (quality_flag IN
    ('ok','suspect_at_or_above_ground','suspect_depth_range','suspect_jump','conflicting_duplicate')),
  snapshot_id bigint NOT NULL REFERENCES source_snapshots,
  created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(station_id,measured_at)
);
CREATE INDEX reading_station_recent ON readings(station_id,measured_at DESC);
CREATE TABLE daily_levels (
  station_id text REFERENCES stations, day date, median_depth_m numeric(8,3) NOT NULL,
  n_readings smallint NOT NULL CHECK (n_readings >= 1), n_flagged smallint NOT NULL CHECK (n_flagged >= 0),
  updated_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(station_id,day)
);
CREATE TABLE public_refresh_status (
  resource_id text PRIMARY KEY, resource_label text NOT NULL, last_attempt_at timestamptz,
  last_attempt_status text, last_success_at timestamptz, last_source_change_at timestamptz,
  latest_downloaded_md5 text, latest_validated_md5 text, latest_published_md5 text, latest_measured_at timestamptz
);
CREATE FUNCTION public.touch_updated_at() RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN NEW.updated_at := statement_timestamp(); RETURN NEW; END $$;
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['stations','areas','readings','daily_levels'] LOOP
    EXECUTE format('CREATE TRIGGER touch BEFORE UPDATE ON public.%I FOR EACH ROW EXECUTE FUNCTION public.touch_updated_at()',t);
  END LOOP;
  FOREACH t IN ARRAY ARRAY['stations','station_aliases','areas','source_snapshots','ingestion_runs','run_snapshots','readings','daily_levels','public_refresh_status'] LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY',t);
    EXECUTE format('REVOKE ALL ON public.%I FROM PUBLIC, anon, authenticated',t);
  END LOOP;
END $$;
REVOKE ALL ON SEQUENCE source_snapshots_id_seq, ingestion_runs_id_seq FROM PUBLIC, anon, authenticated;
GRANT SELECT(id,display_name,district,district_lgd_code,coord_status,is_pilot,first_measured_at,last_measured_at) ON stations TO anon,authenticated;
CREATE POLICY public_station ON stations FOR SELECT TO anon,authenticated USING (is_pilot);
GRANT SELECT ON areas,daily_levels,public_refresh_status TO anon,authenticated;
GRANT SELECT(station_id,measured_at,depth_m,quality_flag,created_at,updated_at) ON readings TO anon,authenticated;
CREATE POLICY pilot_areas ON areas FOR SELECT TO anon,authenticated USING (station_id IN (SELECT id FROM stations WHERE is_pilot));
CREATE POLICY pilot_readings ON readings FOR SELECT TO anon,authenticated USING (station_id IN (SELECT id FROM stations WHERE is_pilot));
CREATE POLICY pilot_days ON daily_levels FOR SELECT TO anon,authenticated USING (station_id IN (SELECT id FROM stations WHERE is_pilot));
CREATE POLICY refresh_visible ON public_refresh_status FOR SELECT TO anon,authenticated USING (true);
COMMIT;
