import dagster as dg
from dagster_duckdb import DuckDBResource

from .assets.ads_extraction import ads_extraction

@dg.asset_check(
    asset=ads_extraction,
    blocking=True
)
def extraction_success_rate(
    context: dg.AssetExecutionContext,
    database: DuckDBResource
) -> dg.AssetCheckResult:
    with database.get_connection() as conn:
        total, success = conn.execute("""
            SELECT
                COUNT(*),
                COUNT(*) FILTER (WHERE e.status = 'SUCCESS')
            FROM silver.ads a
            LEFT JOIN silver.ads_extraction e USING (ad_id)
        """).fetchone()

    rate = (success / total) if total else 0.0

    return dg.AssetCheckResult(
        passed=rate >= 0.95,
        metadata={
            "total_ads": dg.MetadataValue.int(total),
            "success_ads": dg.MetadataValue.int(success),
            "success_rate": dg.MetadataValue.float(rate),
            "threshold": dg.MetadataValue.float(0.95),
        }
    )
