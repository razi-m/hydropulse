-- Run in a disposable cluster after migrations and the proposed writer SQL.
CREATE SCHEMA unrelated_private;
CREATE TABLE unrelated_private.records(secret text);
INSERT INTO unrelated_private.records VALUES ('fixture');
SET ROLE hydropulse_producer;
BEGIN;
INSERT INTO public.stations(id,source_key,source_name,display_name,district,source_latitude,source_longitude,is_pilot)
  VALUES ('st_000000000003','writer-fixture','Writer example','Writer example','Test',0,0,true);
INSERT INTO public.station_aliases(source_key,station_id,reason)
  VALUES ('writer-fixture','st_000000000003','initial');
INSERT INTO public.areas(id,name,station_id) VALUES ('ar_000000000003','Writer area','st_000000000003');
INSERT INTO public.source_snapshots(resource_id,source_url,md5,size_bytes,fetched_at,local_path)
  VALUES ('writer-fixture','fixture',repeat('1',32),1,now(),'fixture') RETURNING id AS snapshot_id \gset
INSERT INTO public.ingestion_runs(trigger,status) VALUES ('manual','running') RETURNING id AS run_id \gset
INSERT INTO public.run_snapshots VALUES (:run_id,:snapshot_id,'fetched');
INSERT INTO public.readings(station_id,measured_at,depth_m,snapshot_id)
  VALUES ('st_000000000003','2026-01-01T08:00+05:30',10,:snapshot_id);
INSERT INTO public.readings(station_id,measured_at,depth_m,snapshot_id)
  VALUES ('st_000000000003','2026-01-01T08:00+05:30',11,:snapshot_id)
  ON CONFLICT(station_id,measured_at) DO UPDATE SET depth_m=excluded.depth_m;
INSERT INTO public.daily_levels(station_id,day,median_depth_m,n_readings,n_flagged)
  VALUES ('st_000000000003','2026-01-01',11,1,0);
DELETE FROM public.daily_levels WHERE station_id='st_000000000003' AND day='2026-01-01';
INSERT INTO public.daily_levels(station_id,day,median_depth_m,n_readings,n_flagged)
  VALUES ('st_000000000003','2026-01-01',11,1,0);
INSERT INTO public.public_refresh_status(resource_id,resource_label)
  VALUES ('writer-fixture','Fixture');
UPDATE public.publications SET is_current=false WHERE is_current;
INSERT INTO public.publications(run_id,published_at,processing_fingerprint,is_current)
  VALUES (:run_id,now(),'writer-fixture',true) RETURNING id AS publication_id \gset
INSERT INTO public.publication_snapshots VALUES (:publication_id,:snapshot_id);
INSERT INTO public.station_model_evaluations(publication_id,station_id,outcome,outcome_reason)
  VALUES (:publication_id,'st_000000000003','training_unavailable','Fixture');
INSERT INTO public.issued_outlooks(publication_id,station_id,issued_at,available,unavailable_reason)
  VALUES (:publication_id,'st_000000000003',now(),false,'Fixture') RETURNING id AS outlook_id \gset
INSERT INTO public.issued_warnings(publication_id,station_id,outlook_id,issued_at,observed_state,forecast_state,status)
  VALUES (:publication_id,'st_000000000003',:outlook_id,now(),'unavailable','unavailable','insufficient_data');
UPDATE public.ingestion_runs SET status='succeeded',finished_at=now() WHERE id=:run_id;
COMMIT;
BEGIN;
UPDATE public.publications SET is_current=false WHERE id=:publication_id;
UPDATE public.publications SET is_current=true,note='writer rollback fixture' WHERE processing_fingerprint='fixture1';
COMMIT;
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM public.publications WHERE is_current AND processing_fingerprint='fixture1') THEN
    RAISE EXCEPTION 'Rollback did not restore fixture1';
  END IF;
END $$;
RESET ROLE;
