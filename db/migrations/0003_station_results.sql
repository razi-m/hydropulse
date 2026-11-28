BEGIN;
SET LOCAL search_path = public, pg_catalog;
CREATE TABLE model_versions (
  id text PRIMARY KEY CHECK(id ~ '^mv_[0-9a-f]{24}$'), algorithm text NOT NULL CHECK(algorithm='xgboost'),
  purpose text NOT NULL CHECK(purpose IN ('forecast','borewell_l2')), training_label_source text NOT NULL
    CHECK(training_label_source IN ('none','real','proxy','simulated')), scope text NOT NULL CHECK(scope IN ('single_station','pooled')),
  station_id text REFERENCES stations, training_subset_fingerprint text NOT NULL,
  cleaning_config_version text NOT NULL,feature_config_version text NOT NULL,model_config_version text NOT NULL,
  params jsonb, seed integer NOT NULL, training_cutoff date NOT NULL, code_version text NOT NULL, periods jsonb,
  backtest_summary jsonb, artifact_path text, created_at timestamptz NOT NULL DEFAULT now(),
  CHECK ((station_id IS NOT NULL) = (scope='single_station')), CHECK (purpose <> 'forecast' OR training_label_source='none')
);
CREATE TABLE model_version_snapshots (
  model_version_id text REFERENCES model_versions, snapshot_id bigint REFERENCES source_snapshots,
  PRIMARY KEY(model_version_id,snapshot_id)
);
CREATE TABLE publication_models (
  publication_id bigint REFERENCES publications, model_version_id text REFERENCES model_versions,
  PRIMARY KEY(publication_id,model_version_id)
);
CREATE TABLE station_model_evaluations (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, publication_id bigint NOT NULL REFERENCES publications,
  station_id text NOT NULL REFERENCES stations, model_version_id text,
  outcome text NOT NULL CHECK(outcome IN ('passed','failed','training_unavailable')), outcome_reason text NOT NULL,
  n_cutoffs_eval integer, n_nonoverlap_eval integer, mae_xgb_m numeric(8,3), mae_persistence_m numeric(8,3),
  mae_last_year_m numeric(8,3), mae_ratio numeric(6,3), mae_ratio_ci_lo numeric(6,3), mae_ratio_ci_hi numeric(6,3),
  skill numeric(6,3), n_calibration_errors integer, interval_lo_m numeric(8,3),interval_hi_m numeric(8,3),
  interval_coverage_eval numeric(4,3),error_quantiles jsonb,exceedance_reliability jsonb,warning_eval jsonb,
  evaluation_reused boolean NOT NULL DEFAULT false,label text NOT NULL DEFAULT 'retrospective (latest-revision data)',
  FOREIGN KEY(publication_id,model_version_id) REFERENCES publication_models,
  CHECK ((model_version_id IS NULL) = (outcome='training_unavailable')),
  CHECK (outcome='passed' OR (interval_lo_m IS NULL AND interval_hi_m IS NULL AND interval_coverage_eval IS NULL AND error_quantiles IS NULL AND exceedance_reliability IS NULL)),
  CHECK (error_quantiles IS NULL OR coalesce(n_calibration_errors,0)>=30),
  CHECK ((interval_lo_m IS NULL)=(interval_hi_m IS NULL) AND interval_lo_m <= interval_hi_m),
  UNIQUE NULLS NOT DISTINCT(publication_id,station_id,model_version_id)
);
CREATE TABLE issued_outlooks (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, publication_id bigint NOT NULL REFERENCES publications,
  station_id text NOT NULL REFERENCES stations, issued_at timestamptz NOT NULL, measured_at timestamptz,
  measurement_day date, latest_depth_m numeric(8,3), target_day date, available boolean NOT NULL,
  unavailable_reason text,predicted_change_m numeric(8,3),predicted_depth_m numeric(8,3),
  interval_lo_m numeric(8,3),interval_hi_m numeric(8,3),model_version_id text,
  UNIQUE(publication_id,station_id), UNIQUE(publication_id,station_id,id),
  FOREIGN KEY(publication_id,model_version_id) REFERENCES publication_models,
  CHECK ((interval_lo_m IS NULL)=(interval_hi_m IS NULL) AND interval_lo_m<=interval_hi_m),
  CHECK (target_day IS NULL OR (measurement_day IS NOT NULL AND target_day=measurement_day+14)),
  -- CT-01 measured-only publication: release of any operational model needs an explicit later migration.
  CONSTRAINT measured_only_outlooks CHECK (NOT available),
  CHECK ((available AND model_version_id IS NOT NULL AND predicted_change_m IS NOT NULL AND predicted_depth_m IS NOT NULL AND target_day IS NOT NULL)
      OR (NOT available AND nullif(trim(unavailable_reason),'') IS NOT NULL AND predicted_change_m IS NULL AND predicted_depth_m IS NULL AND interval_lo_m IS NULL))
);
CREATE FUNCTION public.check_outlook_evaluation() RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN
  IF NEW.available AND NOT EXISTS (SELECT FROM public.station_model_evaluations
    WHERE publication_id=NEW.publication_id AND station_id=NEW.station_id AND model_version_id=NEW.model_version_id AND outcome='passed') THEN
    RAISE EXCEPTION 'Available outlook requires a passed station evaluation';
  END IF;
  RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER outlook_gate AFTER INSERT ON issued_outlooks DEFERRABLE INITIALLY DEFERRED
  FOR EACH ROW EXECUTE FUNCTION public.check_outlook_evaluation();
CREATE TABLE issued_warnings (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,publication_id bigint NOT NULL REFERENCES publications,
  station_id text NOT NULL REFERENCES stations,outlook_id bigint,issued_at timestamptz NOT NULL,
  measured_at timestamptz,measurement_day date,latest_depth_m numeric(8,3),baseline_day date,baseline_depth_m numeric(8,3),
  observed_duration_days smallint,observed_window_valid_days smallint,observed_change_m numeric(8,3),observed_percentile numeric(5,1),
  observed_reference_n integer,observed_reference_years integer,forecast_change_m numeric(8,3),forecast_percentile numeric(5,1),
  forecast_reference_n integer,forecast_reference_years integer,
  observed_state text NOT NULL CHECK(observed_state IN ('unusual','normal','unavailable')),
  forecast_state text NOT NULL CHECK(forecast_state IN ('unusual','normal','unavailable')),
  status text NOT NULL, trigger text, severity_band smallint,observed_evidence smallint,forecast_evidence smallint,
  evidence_band text CHECK(evidence_band IN ('low','medium','high')),severity_capped boolean NOT NULL DEFAULT false,
  missing_days_28 smallint CHECK(missing_days_28 BETWEEN 0 AND 28),season_depth_percentile numeric(5,1),
  l0_stress text CHECK(l0_stress IN ('high','elevated','normal','not_assessable')),catalog_version text,
  evidence_reason text,status_reason text,action_text text,is_new_watch boolean NOT NULL DEFAULT false,
  UNIQUE(publication_id,station_id), FOREIGN KEY(publication_id,station_id,outlook_id) REFERENCES issued_outlooks(publication_id,station_id,id),
  CHECK (status = CASE WHEN measured_at IS NULL OR (issued_at AT TIME ZONE 'Asia/Kolkata')::date - (measured_at AT TIME ZONE 'Asia/Kolkata')::date > 7 THEN 'insufficient_data'
    WHEN 'unusual' IN (observed_state,forecast_state) THEN 'watch'
    WHEN 'normal' IN (observed_state,forecast_state) THEN 'no_unusual_decline' ELSE 'insufficient_data' END),
  CHECK (trigger IS NOT DISTINCT FROM CASE WHEN status <> 'watch' THEN NULL WHEN observed_state='unusual' AND forecast_state='unusual' THEN 'both'
    WHEN observed_state='unusual' THEN 'observed' WHEN forecast_state='unusual' THEN 'forecast' END),
  CHECK ((severity_band IS NOT NULL)=(status='watch') AND severity_band BETWEEN 1 AND 3),
  CHECK ((observed_evidence IS NULL)=(observed_state='unavailable') AND observed_evidence BETWEEN 0 AND 100),
  CHECK ((forecast_evidence IS NULL)=(forecast_state='unavailable') AND forecast_evidence BETWEEN 0 AND 100),
  CHECK (observed_state<>'unavailable' OR (observed_change_m IS NULL AND observed_percentile IS NULL AND observed_reference_n IS NULL AND observed_reference_years IS NULL)),
  CHECK (forecast_state<>'unavailable' OR (forecast_change_m IS NULL AND forecast_percentile IS NULL AND forecast_reference_n IS NULL AND forecast_reference_years IS NULL))
);
CREATE INDEX station_outlooks_recent ON issued_outlooks(station_id,issued_at DESC);
CREATE INDEX station_warnings_recent ON issued_warnings(station_id,issued_at DESC);
CREATE INDEX publication_warning_rank ON issued_warnings(publication_id,status,severity_band DESC);
CREATE FUNCTION public.reject_result_change() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN RAISE EXCEPTION 'Issued result is immutable'; END $$;
DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['model_versions','model_version_snapshots','publication_models','station_model_evaluations','issued_outlooks','issued_warnings'] LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY',t);
    EXECUTE format('REVOKE ALL ON public.%I FROM PUBLIC,anon,authenticated',t);
  END LOOP;
  FOREACH t IN ARRAY ARRAY['station_model_evaluations','issued_outlooks','issued_warnings'] LOOP
    EXECUTE format('CREATE TRIGGER preserve_result BEFORE DELETE OR UPDATE ON public.%I FOR EACH ROW EXECUTE FUNCTION public.reject_result_change()',t);
    EXECUTE format('CREATE POLICY public_results ON public.%I FOR SELECT TO anon,authenticated USING (station_id IN (SELECT id FROM public.stations WHERE is_pilot))',t);
    EXECUTE format('GRANT SELECT ON public.%I TO anon,authenticated',t);
  END LOOP;
END $$;
REVOKE ALL ON SEQUENCE station_model_evaluations_id_seq,issued_outlooks_id_seq,issued_warnings_id_seq FROM PUBLIC,anon,authenticated;
GRANT SELECT ON publication_models TO anon,authenticated;
CREATE POLICY published_models ON publication_models FOR SELECT TO anon,authenticated USING (true);
GRANT SELECT(id,algorithm,purpose,training_label_source,scope,station_id,training_subset_fingerprint,
  cleaning_config_version,feature_config_version,model_config_version,params,seed,training_cutoff,code_version,
  periods,backtest_summary,created_at) ON model_versions TO anon,authenticated;
CREATE POLICY published_model_versions ON model_versions FOR SELECT TO anon,authenticated USING
  (id IN (SELECT model_version_id FROM public.publication_models));
COMMIT;
