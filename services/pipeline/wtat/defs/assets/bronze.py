import dagster as dg
from dagster_duckdb import DuckDBResource

from wtat.steps import load_bronze

@dg.asset
def bronze(
    context: dg.AssetExecutionContext,
    database: DuckDBResource
) -> dg.MaterializeResult:
    with database.get_connection() as conn:
        b_result = load_bronze(conn)

    context.log.info(
        f"{b_result.new} news, {b_result.updated} updated, "
        f"{b_result.skipped} unchanged"
    )

    return dg.MaterializeResult(
        metadata={
            "pages": dg.MetadataValue.int(b_result.pages),
            "files_scanned": dg.MetadataValue.int(b_result.files),
            "new_posts": dg.MetadataValue.int(b_result.new),
            "updated_posts": dg.MetadataValue.int(b_result.updated),
            "skipped_posts": dg.MetadataValue.int(b_result.skipped)
        }
    )
