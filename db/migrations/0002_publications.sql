BEGIN;
SET LOCAL search_path = public, pg_catalog;
CREATE TABLE publications (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  run_id bigint NOT NULL UNIQUE REFERENCES ingestion_runs,
  published_at timestamptz NOT NULL, kind text NOT NULL DEFAULT 'normal' CHECK (kind='normal'),
  processing_fingerprint text NOT NULL UNIQUE, is_current boolean NOT NULL DEFAULT false, note text
);
CREATE UNIQUE INDEX one_current_publication ON publications(is_current) WHERE is_current;
CREATE TABLE publication_snapshots (
  publication_id bigint REFERENCES publications, snapshot_id bigint REFERENCES source_snapshots,
  PRIMARY KEY(publication_id,snapshot_id)
);
CREATE FUNCTION public.protect_publication() RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN
  IF TG_OP = 'DELETE' OR (to_jsonb(NEW) - ARRAY['note','is_current']) IS DISTINCT FROM
      (to_jsonb(OLD) - ARRAY['note','is_current']) THEN RAISE EXCEPTION 'Publication history is immutable'; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER preserve_publication BEFORE UPDATE OR DELETE ON publications FOR EACH ROW EXECUTE FUNCTION public.protect_publication();
CREATE FUNCTION public.require_current_publication() RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM public.publications WHERE is_current) THEN RAISE EXCEPTION 'Missing current publication'; END IF;
  RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER current_at_commit AFTER INSERT OR UPDATE ON publications
  DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION public.require_current_publication();
ALTER TABLE publications ENABLE ROW LEVEL SECURITY;
ALTER TABLE publication_snapshots ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON publications,publication_snapshots FROM PUBLIC,anon,authenticated;
REVOKE ALL ON SEQUENCE publications_id_seq FROM PUBLIC,anon,authenticated;
GRANT SELECT ON publications TO anon,authenticated;
CREATE POLICY published_headers ON publications FOR SELECT TO anon,authenticated USING (true);
-- Provide the linkage predicate without granting access to the internal junction table.
CREATE FUNCTION public.snapshot_is_published(bigint) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
  SET search_path = pg_catalog AS $$ SELECT EXISTS (SELECT 1 FROM public.publication_snapshots WHERE snapshot_id=$1) $$;
REVOKE ALL ON FUNCTION public.snapshot_is_published(bigint) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.snapshot_is_published(bigint) TO anon,authenticated;
GRANT SELECT(id,resource_id,md5,source_last_modified,fetched_at,latest_measured_at,validation_status)
  ON source_snapshots TO anon,authenticated;
CREATE POLICY published_sources ON source_snapshots FOR SELECT TO anon,authenticated USING (public.snapshot_is_published(id));
CREATE VIEW v_public_snapshots WITH (security_invoker=true) AS
  SELECT resource_id,md5,source_last_modified,fetched_at,latest_measured_at,validation_status FROM source_snapshots;
REVOKE ALL ON v_public_snapshots FROM PUBLIC,anon,authenticated;
GRANT SELECT ON v_public_snapshots TO anon,authenticated;
COMMIT;
