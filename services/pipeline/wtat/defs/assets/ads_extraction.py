import dagster as dg
from dagster_duckdb import DuckDBResource

from wtat.defs.resources import LLMResource
from wtat.llm.client import LLMClient
from wtat.settings import settings
from wtat.steps import extract_ads

from .silver import posts_processed

@dg.asset(
    deps=[posts_processed]
)
async def ads_extraction(
    context: dg.AssetExecutionContext,
    database: DuckDBResource,
    llm: LLMResource
) -> dg.MaterializeResult:
    llm_client = llm.get_client()

    with database.get_connection() as conn:
        result = await extract_ads(
            conn,
            llm_client,
            concurrency=settings.llm_max_concurrent_requests,
            log=context.log
        )

    context.log.info(
        f"{result.selected_ads} selected, "
        f"{result.success} success, "
        f"{result.failed} failed"
    )

    return dg.MaterializeResult(
        metadata={
            "selected_ads": result.selected_ads,
            "success": result.success,
            "failed": result.failed,
            "avg_extraction_time_sec": result.avg_extraction_time,
        }
    )
