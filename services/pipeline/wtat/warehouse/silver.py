from dataclasses import dataclass
from datetime import datetime
import hashlib

from wtat.domain.classify import classify_post
from wtat.domain.split import split_post

from wtat.domain.split.types import Ad

@dataclass(frozen=True)
class SilverResult:
    selected_posts: int
    matrimonial_posts: int
    non_matrimonial_posts: int
    ads_inserted: int
    errors: list

def _make_ad_id(post_id: str, ad_index: int, ad_text: str) -> str:
    digest = hashlib.md5(
        f"{post_id}:{ad_index}:{ad_text}".encode()
    ).hexdigest()
    return f"{post_id}_{ad_index}_{digest}"

def ensure_silver_schema(conn) -> None:
    conn.execute("CREATE SCHEMA IF NOT EXISTS silver")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS silver.posts_processed (
            page_id VARCHAR NOT NULL,
            post_id VARCHAR PRIMARY KEY,
            content_hash VARCHAR NOT NULL,
            is_matrimonial BOOLEAN NOT NULL,
            post_format VARCHAR,
            ads_count INTEGER NOT NULL,
            processor_version VARCHAR NOT NULL,
            processed_at TIMESTAMP
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS silver.ads (
            page_id VARCHAR NOT NULL,
            post_id VARCHAR NOT NULL,
            ad_id VARCHAR PRIMARY KEY,
            ad_index INTEGER NOT NULL,
            ad VARCHAR NOT NULL,
            post_format VARCHAR,
            content_hash VARCHAR,
            created_at TIMESTAMP
        )
    """)

def process_posts(conn, processor_version="v1"):
    ensure_silver_schema(conn)

    posts_to_process = conn.execute("""
        SELECT
            p.page_id,
            p.post_id,
            p.payload ->> 'message' AS message,
            p.content_hash,
            (s.post_id IS NOT NULL) AS already_processed
        FROM bronze.posts p
        LEFT JOIN silver.posts_processed s USING (post_id)
        WHERE s.post_id IS NULL
        OR s.content_hash <> p.content_hash
        OR s.processor_version <> $processor_version
    """, {"processor_version": processor_version}).fetchall()

    posts = []

    processed_rows: list[dict] = []
    ads_rows: list[dict] = []
    posts_to_reset_ads: list[str] = []
    errors: list[dict] = []

    now = datetime.now()

    for p_page_id, post_id, message, content_hash, already_processed in posts_to_process:
        try:
            classification = classify_post(message or "", p_page_id)

            ads: list[Ad] = []
            if classification.is_matrimonial:
                ads = split_post(message or "", p_page_id, classification.post_format)

            if already_processed:
                posts_to_reset_ads.append(post_id)

            for ad in ads:
                ads_rows.append({
                    "page_id": p_page_id,
                    "post_id": post_id,
                    "ad_id": _make_ad_id(post_id, ad.index, ad.text),
                    "ad_index": ad.index,
                    "ad": ad.text,
                    "post_format": classification.post_format,
                    "content_hash": content_hash,
                    "created_at": now.isoformat()
                })
        
            processed_rows.append({
                "page_id": p_page_id,
                "post_id": post_id,
                "content_hash": content_hash,
                "is_matrimonial": classification.is_matrimonial,
                "post_format": classification.post_format,
                "ads_count": len(ads),
                "processor_version": processor_version,
                "processed_at": now.isoformat()
            })
        except Exception as exc:
            errors.append({
                "page_id": p_page_id,
                "post_id": post_id,
                "error": str(exc)
            })

    if posts_to_reset_ads:
        conn.execute("""
            DELETE FROM silver.ads
            WHERE post_id IN (SELECT UNNEST($post_ids::VARCHAR[]))
        """, {"post_ids": posts_to_reset_ads})

    ads_inserted = 0
    if ads_rows:
        conn.execute(
            """
            INSERT INTO silver.ads (
                page_id, post_id, ad_id, ad_index, ad, post_format, content_hash, created_at
            )
            SELECT
                (x).page_id::VARCHAR,
                (x).post_id::VARCHAR,
                (x).ad_id::VARCHAR,
                (x).ad_index::INTEGER,
                (x).ad::VARCHAR,
                (x).post_format::VARCHAR,
                (x).content_hash::VARCHAR,
                (x).created_at::TIMESTAMP
            FROM (SELECT unnest($ads) AS x)
            """,
            {"ads": ads_rows},
        )
        ads_inserted = len(ads_rows)
        

    conn.execute("""
        CREATE OR REPLACE TEMP TABLE _new_processed_posts (
            page_id VARCHAR NOT NULL,
            post_id VARCHAR PRIMARY KEY,
            content_hash VARCHAR NOT NULL,
            is_matrimonial BOOLEAN NOT NULL,
            post_format VARCHAR,
            ads_count INTEGER NOT NULL,
            processor_version VARCHAR NOT NULL,
            processed_at TIMESTAMP
        )
    """)
    if processed_rows:
        conn.execute("""
            INSERT INTO _new_processed_posts
            SELECT
                p.page_id::VARCHAR,
                p.post_id::VARCHAR,
                p.content_hash::VARCHAR,
                p.is_matrimonial::BOOLEAN,
                p.post_format::VARCHAR,
                p.ads_count::INTEGER,
                p.processor_version::VARCHAR,
                p.processed_at::TIMESTAMP
            FROM (SELECT unnest($posts) AS p)
        """, {"posts": processed_rows})

    conn.execute("""
        MERGE INTO silver.posts_processed s
        USING _new_processed_posts n
            ON s.post_id = n.post_id
        WHEN MATCHED AND
            (s.content_hash <> n.content_hash OR s.processor_version <> n.processor_version) THEN
            UPDATE SET
                page_id = n.page_id,
                content_hash = n.content_hash,
                is_matrimonial = n.is_matrimonial,
                post_format = n.post_format,
                ads_count = n.ads_count,
                processor_version = n.processor_version,
                processed_at = n.processed_at
        WHEN NOT MATCHED THEN
            INSERT (page_id, post_id, content_hash, is_matrimonial, post_format,
                ads_count, processor_version, processed_at)
            VALUES (
                n.page_id, n.post_id, n.content_hash, n.is_matrimonial, n.post_format,
                n.ads_count, n.processor_version, n.processed_at
            )
    """)


    n_selected_posts = len(posts_to_process)
    n_matrimonial_posts = sum(1 for r in processed_rows if r["is_matrimonial"])
    n_non_matrimonial_posts = sum(1 for r in processed_rows if not r["is_matrimonial"])

    return SilverResult(
        selected_posts=n_selected_posts,
        matrimonial_posts=n_matrimonial_posts,
        non_matrimonial_posts=n_non_matrimonial_posts,
        ads_inserted=ads_inserted,
        errors=errors
    )

    






