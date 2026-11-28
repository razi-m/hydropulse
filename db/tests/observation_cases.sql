BEGIN;
INSERT INTO stations(id,source_key,source_name,display_name,district,source_latitude,source_longitude,is_pilot)
VALUES ('st_000000000001','fixture1','A','A','test',0,0,true),('st_000000000002','fixture2','B','B','test',0,0,false);
INSERT INTO station_aliases SELECT source_key,id,'initial',now() FROM stations;
COMMIT;
INSERT INTO source_snapshots(resource_id,source_url,md5,size_bytes,fetched_at,local_path)
VALUES ('fixture','fixture',repeat('0',32),1,now(),'fixture');
INSERT INTO readings(station_id,measured_at,depth_m,snapshot_id)
SELECT id,now(),1,1 FROM stations;
INSERT INTO ingestion_runs(trigger,status) VALUES ('manual','succeeded'),('manual','succeeded');
INSERT INTO publications(run_id,published_at,processing_fingerprint,is_current) VALUES (1,now(),'fixture1',true);
BEGIN;
UPDATE publications SET is_current=false;
INSERT INTO publications(run_id,published_at,processing_fingerprint,is_current) VALUES (2,now(),'fixture2',true);
COMMIT;
BEGIN;
UPDATE publications SET is_current=false WHERE run_id=2;
UPDATE publications SET is_current=true,note='fixture rollback' WHERE run_id=1;
COMMIT;
DO $$
BEGIN
  BEGIN
    UPDATE publications SET is_current=false WHERE is_current;
    SET CONSTRAINTS ALL IMMEDIATE;
    RAISE EXCEPTION USING ERRCODE='XX000', MESSAGE='missing current was accepted';
  EXCEPTION WHEN raise_exception THEN NULL; END;
  BEGIN
    INSERT INTO daily_levels(station_id,day,median_depth_m,n_readings,n_flagged) VALUES ('st_000000000001',current_date,2,0,0);
    RAISE EXCEPTION 'invalid counts accepted';
  EXCEPTION WHEN check_violation THEN NULL; END;
  BEGIN
    UPDATE readings SET snapshot_id = NULL;
    RAISE EXCEPTION 'missing provenance accepted';
  EXCEPTION WHEN not_null_violation THEN NULL; END;
  BEGIN
    UPDATE readings SET snapshot_id = -1;
    RAISE EXCEPTION 'unknown snapshot accepted';
  EXCEPTION WHEN foreign_key_violation THEN NULL; END;
  BEGIN
    UPDATE publications SET processing_fingerprint='modified' WHERE is_current;
    RAISE EXCEPTION USING ERRCODE='XX000', MESSAGE='publication mutation accepted';
  EXCEPTION WHEN raise_exception THEN NULL; END;
  BEGIN
    INSERT INTO ingestion_runs(trigger,status) VALUES ('manual','running'),('manual','running');
    RAISE EXCEPTION 'competing runs accepted';
  EXCEPTION WHEN unique_violation THEN NULL; END;
END $$;
SET ROLE anon;
DO $$
BEGIN
  IF EXISTS(SELECT FROM v_public_snapshots) THEN RAISE EXCEPTION 'unpublished source visible'; END IF;
END $$;
RESET ROLE;
