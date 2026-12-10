"""Build a local lookup index; this is not the original proof SQLite database."""
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time

from model import FIELDS, require
from release import table_rows, digest, CERTIFICATE_SHA256

SCHEMA = "d2-public-local-table-index-v1"

def build(table, output, table_sha256, expected_rows, expected_classes):
    require(not output.exists(), "Index output already exists")
    require(table.is_file() and digest(table) == table_sha256, "Changed index input")
    output.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    fd, temporary = tempfile.mkstemp(prefix="." + output.name + ".", suffix=".partial", dir=output.parent)
    os.close(fd)
    temporary = Path(temporary)
    db = sqlite3.connect(temporary)
    try:
        db.execute("PRAGMA journal_mode=DELETE")
        db.execute("PRAGMA cache_size=-65536")
        db.execute("PRAGMA temp_store=FILE")
        db.execute("CREATE TABLE protocols(output_id TEXT NOT NULL, intrinsic_k INTEGER NOT NULL, "
                   "d_Z INTEGER NOT NULL, input_n INTEGER NOT NULL, full_N INTEGER NOT NULL, w INTEGER NOT NULL, "
                   "r INTEGER NOT NULL, k INTEGER NOT NULL, PRIMARY KEY(output_id,input_n,full_N,w)) WITHOUT ROWID")
        db.execute("CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID")
        count = 0
        batch = []
        for row in table_rows(table):
            batch.append(tuple(row[field] for field in FIELDS))
            if len(batch) >= 50000:
                db.executemany("INSERT INTO protocols VALUES(?,?,?,?,?,?,?,?)", batch)
                db.commit(); count += len(batch); batch.clear()
        db.executemany("INSERT INTO protocols VALUES(?,?,?,?,?,?,?,?)", batch)
        count += len(batch)
        require(count == expected_rows, "Index row count differs from its authenticated source")
        classes = db.execute("SELECT count(*) FROM (SELECT output_id FROM protocols GROUP BY output_id)").fetchone()[0]
        require(classes == expected_classes, "Index output-class count differs")
        metadata = dict(schema=SCHEMA, status="complete", rows=count, output_classes=classes,
                        csv_sha256=table_sha256, classification_certificate_sha256=CERTIFICATE_SHA256,
                        scope="Derived local cost lookup only; not a new proof or the original development database.")
        db.executemany("INSERT INTO metadata VALUES(?,?)", [(key, json.dumps(value)) for key, value in metadata.items()])
        db.commit()
        require(db.execute("PRAGMA quick_check").fetchall() == [("ok",)], "SQLite consistency check failed")
    finally:
        db.close()
    # An interrupted or failed build leaves a named .partial file, never a ready index.
    # A concurrent completed builder cannot be overwritten.
    os.link(temporary, output)
    temporary.unlink()
    return dict(metadata, database_bytes=output.stat().st_size,
                elapsed_seconds=round(time.monotonic()-started, 3))

def query(path, output_id):
    require(path.is_file(), "Missing local index")
    uri = path.resolve().as_uri() + "?mode=ro"
    with sqlite3.connect(uri, uri=True) as db:
        metadata = {k: json.loads(v) for k, v in db.execute("SELECT key,value FROM metadata")}
        require(metadata.get("schema") == SCHEMA and metadata.get("status") == "complete"
                and metadata.get("classification_certificate_sha256") == CERTIFICATE_SHA256,
                "Not a completed release lookup index")
        return [dict(zip(FIELDS, row)) for row in db.execute(
            "SELECT output_id,intrinsic_k,d_Z,input_n,full_N,w,r,k FROM protocols WHERE output_id=? ORDER BY input_n,full_N,w", (output_id,))]
