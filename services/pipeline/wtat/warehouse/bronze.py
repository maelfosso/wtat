from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

@dataclass(frozen=True)
class BronzeResult:
    pages: int
    files: int
    new: int
    updated: int
    skipped: int


def load_bronze(conn, raw_root: Path, pages: Iterable[str]) -> BronzeResult:
    raw_root = Path(raw_root)
    pages = list(pages)

    files = [
        str(p)
        for page in pages
        for p in (raw_root / page).glob("*/*.json")
        if p.name != "state.json" and ".ipynb_checkpoints" not in p.parts
    ]

    conn.execute("CREATE SCHEMA IF NOT EXISTS bronze")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS bronze.posts (
            page_id VARCHAR NOT NULL,
            post_id VARCHAR PRIMARY KEY,
            run_id VARCHAR,
            loaded_at TIMESTAMPTZ,
            source_file VARCHAR,
            message VARCHAR,
            content_hash VARCHAR,
            payload JSON
        )
    """)

    if not files:
        return BronzeResult(len(pages), 0, 0, 0, 0)

    conn.execute("""
        CREATE OR REPLACE TEMP TABLE _raw AS
        SELECT
            t.post_id::VARCHAR AS post_id,
            regexp_extract(t.filename, '/([^/]+)/([^/]+)/[^/]+$', 1) AS page_id,
            regexp_extract(t.filename, '/([^/]+)/([^/]+)/[^/]+$', 2) AS run_id,
            t.filename AS source_file,
            COALESCE(t.message, '') AS message,
            MD5(COALESCE(t.message, '')) AS content_hash,
            to_json(t) AS payload
        FROM read_json_auto(?, filename=true, union_by_name=true, sample_size=-1) t
        WHERE t.filename NOT LIKE '%/state.json'
        AND t.filename NOT LIKE '%/.ipynb_checkpoints/%'
    """, [files])

    conn.execute("""
        CREATE OR REPLACE TEMP TABLE _incoming AS
        SELECT * EXCLUDE(rn, run_version)
        FROM (
            SELECT
                *,
                TRY_CAST(regexp_replace(run_id, '^v', '') AS INTEGER) AS run_version,
                ROW_NUMBER() OVER(
                    PARTITION BY post_id
                    ORDER BY TRY_CAST(regexp_replace(run_id, '^v', '') AS INTEGER) DESC NULLS LAST, source_file DESC
                ) AS rn
            FROM _raw
        )
        WHERE rn = 1
    """)

    new = conn.execute("""
        SELECT COUNT(*)
        FROM _incoming i
        LEFT JOIN bronze.posts b USING(post_id)
        WHERE b.post_id IS NULL
    """).fetchone()[0]

    updated = conn.execute("""
        SELECT COUNT(*)
        FROM _incoming i
        INNER JOIN bronze.posts b USING(post_id)
        WHERE i.content_hash <> b.content_hash
    """).fetchone()[0]

    skipped = conn.execute("SELECT COUNT(*) FROM _incoming").fetchone()[0] - new - updated

    conn.execute("""
        MERGE INTO bronze.posts b
        USING _incoming i ON b.post_id = i.post_id
        WHEN MATCHED AND b.content_hash <> i.content_hash THEN UPDATE SET
            page_id = i.page_id,
            run_id = i.run_id,
            loaded_at = CURRENT_TIMESTAMP,
            source_file = i.source_file,
            message = i.message,
            content_hash = i.content_hash,
            payload = i.payload
        WHEN NOT MATCHED THEN INSERT (
            page_id, post_id, run_id, loaded_at, source_file,
            message, content_hash, payload
        )
        VALUES (
            i.page_id, i.post_id, i.run_id, CURRENT_TIMESTAMP, i.source_file,
            i.message, i.content_hash, i.payload
        )
    """)

    return BronzeResult(
        len(pages), 
        len(files),
        new,
        updated,
        skipped
    )
