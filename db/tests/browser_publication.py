"""Start a disposable, anonymous-only PostgREST service for the real browser check."""
import os
from pathlib import Path
import secrets
import socket
import subprocess
import time
import urllib.request


def verify_browser(binary, pg_port, query, folder, pg_bin):
    password = secrets.token_urlsafe(32)
    query(f"CREATE ROLE http_test LOGIN NOINHERIT PASSWORD '{password}'; GRANT anon TO http_test;")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {k:v for k,v in os.environ.items() if not k.startswith(("PG", "PGRST_"))}
    env["PATH"] = str(pg_bin) + os.pathsep + env.get("PATH","")
    env.update(PGRST_DB_URI=f"postgres://http_test:{password}@127.0.0.1:{pg_port}/postgres",
               PGRST_DB_ANON_ROLE="anon", PGRST_DB_SCHEMAS="public", PGRST_SERVER_HOST="127.0.0.1",
               PGRST_SERVER_PORT=str(port))
    # A single-station CT-04 acceptance fixture from public SQL rows. The production
    # exporter belongs to the producer and has independent verification.
    example = query("""
      SET ROLE anon;
      WITH station AS (SELECT * FROM v_current_status WHERE station_id='st_9635c3144c9d'),
      header AS (SELECT p.* FROM publications p WHERE is_current)
      SELECT jsonb_build_object('schema_version','offline-1','is_historical_example',true,'generated_at',now(),
        'publication',(SELECT jsonb_build_object('id',id::text,'processing_fingerprint',processing_fingerprint,
          'published_at',published_at,'note',note) FROM header),
        'current_status',(SELECT jsonb_agg((to_jsonb(s)-ARRAY['effective_status','station_stale','input_stale','outlook_active','has_newer_readings','is_rolled_back'])
          ||jsonb_build_object('publication_id',publication_id::text,'id',id::text,'outlook_id',outlook_id::text)) FROM station s),
        'daily_levels',(SELECT jsonb_agg(to_jsonb(d)-'updated_at') FROM daily_levels d JOIN station s USING(station_id)
          WHERE d.day BETWEEN s.measurement_day-399 AND s.measurement_day),
        'report_card',(SELECT jsonb_agg(to_jsonb(e)||jsonb_build_object('id',e.id::text,'publication_id',e.publication_id::text)) FROM v_report_card e),
        'snapshots',(SELECT jsonb_agg(to_jsonb(v)) FROM v_public_snapshots v),'refresh_status','[]'::jsonb);
    """)
    snapshot = folder/"offline-example.json"
    supplied = os.environ.get("HYDROPULSE_PRODUCER_SNAPSHOT")
    if supplied:
        snapshot = Path(supplied).resolve(strict=True)
    else:
        snapshot.write_text(example,encoding="utf-8")
    with (folder/"postgrest.log").open("w") as log:
        service = subprocess.Popen([str(binary)], env=env,stdout=log,stderr=log)
        try:
            for _ in range(120):
                if service.poll() is not None:
                    raise RuntimeError("Test PostgREST stopped during startup")
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/daily_levels?limit=0",timeout=1) as res:
                        if res.status == 200: break
                except OSError:
                    time.sleep(0.2)
            else: raise RuntimeError("Local PostgREST readiness timeout")
            subprocess.run(["node","atlas-smoke.mjs"],cwd=Path(__file__).resolve().parents[2]/"frontend",
                           env={**os.environ,"HYDROPULSE_TEST_REST_PORT":str(port),"HYDROPULSE_TEST_SNAPSHOT":str(snapshot)},check=True,timeout=180)
        finally:
            service.terminate()
            service.wait(timeout=15)
