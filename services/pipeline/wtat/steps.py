from wtat.settings import settings
from wtat.warehouse.bronze import BronzeResult, load_bronze as _load_bronze
from wtat.warehouse.silver import SilverResult, process_posts as _process_posts
from wtat.llm.client import LLMClient
from wtat.llm.extract import ExtractionResult, extract_ads as _extract_ads

def load_bronze(conn, pages: list[str] | None = None) -> BronzeResult:
    return _load_bronze(conn, settings.raw_root, pages or settings.pages)

def process_posts(conn,  processor_version="v1") -> SilverResult:
    return _process_posts(conn, processor_version)

async def extract_ads(
    conn,
    llm: LLMClient,
    *,
    concurrency: int | None = None,
    extractor_version: str = "v1",
    log = None
) -> ExtractionResult:
    return await _extract_ads(
        conn,
        llm,
        concurrency=concurrency or settings.llm_max_concurrent_requests,
        batch_size=settings.llm_batch_size,
        extractor_version=extractor_version,
        log=log
    )
