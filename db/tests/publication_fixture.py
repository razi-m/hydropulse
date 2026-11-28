"""Exercise the producer's interchange files in the disposable test database only."""
import csv
import hashlib
import io
import json
import re


def verify_export(folder, query):
    tables = folder.resolve() / "tables"
    checksums = (tables.parent / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    hashes = {name.lstrip("*").replace("\\", "/"): digest for digest, name in
              (line.split(maxsplit=1) for line in checksums if line.strip())}

    def checked(name):
        file = tables / name
        if hashlib.sha256(file.read_bytes()).hexdigest() != hashes.get("tables/" + name):
            raise ValueError("Input checksum mismatch: " + name)
        return file

    sql = ["BEGIN;", "INSERT INTO ingestion_runs(trigger,status) VALUES ('initial','succeeded');"]
    def rows(table):
        return json.loads(checked(table+".json").read_text(encoding="utf-8"))

    # COPY through stdin with a fixed table allowlist; database-generated identifiers
    # are resolved from this import's natural keys instead of trusting local IDs.
    def copy(table, records):
        if not records:
            return
        cols = list(records[0])
        if not all(re.fullmatch(r"[a-z_][a-z_0-9]*", c) for c in cols):
            raise ValueError("Unexpected field name")
        out = io.StringIO()
        writer = csv.writer(out, lineterminator="\n")
        for record in records:
            writer.writerow([json.dumps(v) if isinstance(v,(dict,list)) else v for v in
                             (record[c] for c in cols)])
        sql.extend([f"\\copy {table} ({','.join(cols)}) FROM STDIN CSV", out.getvalue().rstrip("\n"), "\\."])

    for table in ("stations","station_aliases","areas","source_snapshots","model_versions"):
        copy(table, rows(table))
    pub = rows("publications")[0]
    sql.append("SELECT max(id) AS run FROM ingestion_runs \\gset")
    del pub["run_id"]
    sql.append("CREATE TEMP TABLE header AS SELECT published_at,kind,processing_fingerprint,is_current,note FROM publications WITH NO DATA;")
    copy("header",[pub])
    sql.append("UPDATE publications SET is_current=false WHERE is_current;")
    sql.append("INSERT INTO publications(run_id,published_at,kind,processing_fingerprint,is_current,note) SELECT :run,published_at,kind,processing_fingerprint,is_current,note FROM header RETURNING id AS pub \\gset")
    for table, columns, select in [
        ("run_snapshots","resource_id text,md5 text,role text",":run,s.id,t.role"),
        ("publication_snapshots","resource_id text,md5 text",":pub,s.id"),
        ("model_version_snapshots","model_version_id text,resource_id text,md5 text","t.model_version_id,s.id")
    ]:
        sql.append(f"CREATE TEMP TABLE incoming_{table} ({columns});")
        copy("incoming_"+table,rows(table))
        sql.append(f"INSERT INTO {table} SELECT {select} FROM incoming_{table} t JOIN source_snapshots s USING(resource_id,md5);")
    sql.append("CREATE TEMP TABLE incoming_models(model_version_id text);")
    copy("incoming_models",rows("publication_models"))
    sql.append("INSERT INTO publication_models SELECT :pub,model_version_id FROM incoming_models;")
    for table in ("station_model_evaluations","issued_outlooks","issued_warnings"):
        records = rows(table)
        cols = ",".join(records[0])
        sql.append(f"CREATE TEMP TABLE incoming_{table} AS SELECT {cols} FROM {table} WITH NO DATA;")
        copy("incoming_"+table,records)
        if table == "issued_warnings":
            sql.append(f"INSERT INTO {table}(publication_id,outlook_id,{cols}) SELECT :pub,o.id,t.* FROM incoming_{table} t JOIN issued_outlooks o ON o.station_id=t.station_id AND o.publication_id=:pub;")
        else:
            sql.append(f"INSERT INTO {table}(publication_id,{cols}) SELECT :pub,t.* FROM incoming_{table} t;")
    for table in ("readings","daily_levels"):
        file = checked(table+".csv")
        with file.open(encoding="utf-8",newline="") as f:
            header=next(csv.reader(f))
        if not all(re.fullmatch(r"[a-z_][a-z_0-9]*", c) for c in header):
            raise ValueError("Unexpected CSV field name")
        columns=",".join(header)
        target=table
        if table=="readings":
            sql.append("CREATE TEMP TABLE incoming_readings(station_id text,measured_at timestamptz,depth_m numeric,quality_flag text,resource_id text,md5 text);")
            target="incoming_readings"
        # Filename is resolved by the local test runner and is never taken from SQL input.
        path=file.as_posix().replace("'","''")
        sql.append(f"\\copy {target} ({columns}) FROM '{path}' CSV HEADER")
        if table=="readings":
            sql.append("INSERT INTO readings(station_id,measured_at,depth_m,quality_flag,snapshot_id) SELECT r.station_id,r.measured_at,r.depth_m,r.quality_flag,s.id FROM incoming_readings r JOIN source_snapshots s USING(resource_id,md5);")
            sql.append("DO $$ BEGIN IF (SELECT count(*) FROM incoming_readings) <> (SELECT count(*) FROM readings WHERE station_id NOT IN ('st_000000000001','st_000000000002')) THEN RAISE EXCEPTION 'Snapshot join dropped readings'; END IF; END $$;")
    sql.append("COMMIT;")
    query("\n".join(sql))
    print("Verified producer payload (readings, daily rows, warnings, available outlooks):", query("""
      SELECT (SELECT count(*) FROM readings WHERE station_id NOT IN ('st_000000000001','st_000000000002')),
        (SELECT count(*) FROM daily_levels),(SELECT count(*) FROM issued_warnings),(SELECT count(*) FROM issued_outlooks WHERE available);
    """))
    for role in ("anon","authenticated"):
        prefix = f"SET ROLE {role}; "
        if query(prefix + "SELECT count(*) FROM v_current_status WHERE display_latitude IS NOT NULL OR display_longitude IS NOT NULL;") != "0":
            raise AssertionError("Unverified coordinates were exposed")
        query(prefix + "SELECT source_latitude FROM stations;", "permission denied")
        query(prefix + "SELECT artifact_path FROM model_versions;", "permission denied")
        query(prefix + "UPDATE issued_warnings SET action_text='changed';", "permission denied")
        if query(prefix + "SELECT outcome FROM v_report_card;") != "failed":
            raise AssertionError("Failed evaluation missing from the public report")
    result=query("SET ROLE anon; SELECT median_depth_m FROM daily_levels WHERE station_id='st_9635c3144c9d' AND day='2026-11-27';")
    if result != "74.545":
        raise AssertionError("Historical report and published pilot reading differ")
