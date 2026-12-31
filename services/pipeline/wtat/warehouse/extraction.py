from dataclasses import dataclass
from typing import Iterable

@dataclass(frozen=True)
class ExtractionResult:
    selected_ads: int
    success: int
    failed: int
    avg_extraction_time: float


def ensure_extraction_schema(conn) -> None:
    conn.execute("""CREATE SCHEMA IF NOT EXISTS silver""")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS silver.ads_extraction (
            ad_id VARCHAR PRIMARY KEY,
            status VARCHAR NOT NULL DEFAULT 'NOT STARTED'
                CHECK (status IN ('NOT STARTED', 'PENDING', 'SUCCESS', 'FAILURE')),
            profile JSON,
            error VARCHAR,
            attempts INTEGER NOT NULL DEFAULT 0,
            extraction_time DOUBLE,
            extracted_at TIMESTAMP,
            extractor_version VARCHAR
        )
    """)

def sync_extraction_state(conn) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS silver.ads_extraction_history AS
        SELECT e.*
        FROM silver.ads_extraction e
        WHERE NOT EXISTS (
            SELECT 1 FROM silver.ads a WHERE a.ad_id = e.ad_id
        )
    """)

    conn.execute("""
        DELETE
        FROM silver.ads_extraction e
        WHERE NOT EXISTS (
            SELECT 1
            FROM silver.ads a
            WHERE a.ad_id = e.ad_id
        )
    """)

    conn.execute("""
        INSERT INTO silver.ads_extraction(ad_id)
        SELECT a.ad_id
        FROM silver.ads a
        LEFT JOIN silver.ads_extraction e USING (ad_id)
        WHERE e.ad_id IS NULL
    """)

def select_pending_ads(
    conn,
    *,
    extractor_version: str = "v1"
) -> list[tuple[str, str]]:
    sql = """
        SELECT a.ad_id, a.ad
        FROM silver.ads a
        JOIN silver.ads_extraction e USING (ad_id)
        WHERE (
            e.status <> 'SUCCESS'
            OR e.extractor_version IS DISTINCT FROM $extractor_version
        )
    """
    params = {"extractor_version": extractor_version}

    return conn.execute(sql, params).fetchall()

def mark_pending(conn, ad_ids: Iterable[str]) -> None:
    ad_ids = list(ad_ids)
    if not ad_ids:
        return

    conn.execute("""
        UPDATE silver.ads_extraction
        SET status = 'PENDING'
        WHERE ad_id IN (SELECT UNNEST($ids::VARCHAR[]))
    """, {"ids": ad_ids})

def write_results(
    conn, results, extractor_version: str
) -> tuple[int, int]:
    success = 0
    failed = 0

    rows = []
    for ad_id, profile_json, error, elapsed in results:
        is_ok = profile_json is not None
        if is_ok:
            success += 1
        else:
            failed += 1

        rows.append({
            "ad_id": ad_id,
            "status": "SUCCESS" if is_ok else "FAILURE",
            "profile_json": profile_json if is_ok else None,
            "error": None if is_ok else error,
            "elapsed": elapsed,
            "extractor_version": extractor_version
        })

    if rows:
        conn.execute("""
            UPDATE silver.ads_extraction AS t
            SET
                status = u.status,
                profile = u.profile_json,
                error = u.error,
                attempts = t.attempts + 1,
                extraction_time = u.elapsed,
                extracted_at = CURRENT_TIMESTAMP,
                extractor_version = u.extractor_version
            FROM (
                SELECT
                    a.ad_id::VARCHAR AS ad_id,
                    a.status::VARCHAR AS status,
                    a.profile_json::JSON AS profile_json,
                    a.error::VARCHAR AS error,
                    a.elapsed::DOUBLE AS elapsed,
                    a.extractor_version::VARCHAR AS extractor_version
                FROM (SELECT unnest($rows) AS a)
            ) AS u
            WHERE t.ad_id = u.ad_id
        """, {"rows": rows})

    return success, failed


    