import dagster as dg
from dagster_duckdb import DuckDBResource

from wtat.steps import process_posts

from .bronze import bronze

@dg.asset(
    deps=[bronze]
)
def posts_processed(
    context: dg.AssetExecutionContext,
    database: DuckDBResource,
) -> dg.MaterializeResult:
    with database.get_connection() as conn:
        result = process_posts(conn)

    context.log.info(
        f"{result.selected_posts} selected, "
        f"{result.matrimonial_posts} matrimonial, "
        f"{result.non_matrimonial_posts} non-matrimonial, "
        f"{result.ads_inserted} ads inserted, "
        f"{len(result.errors)} errors"
    )

    if result.errors:
        context.log.warning(
            f"{len(result.errors)} post(s) failed during silver processing: "
            + ", ".join(f"{e['post_id']} ({e['error']})" for e in result.errors[:10])
        )

    return dg.MaterializeResult(
        metadata={
            "selected_posts": result.selected_posts,
            "matrimonial_posts": result.matrimonial_posts,
            "non_matrimonial_posts": result.non_matrimonial_posts,
            "ads_inserted": result.ads_inserted,
            "errors_count": len(result.errors),
        }
    )
