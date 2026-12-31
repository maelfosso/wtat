import asyncio
import time
import logging

from wtat.llm.client import LLMClient
from wtat.warehouse.extraction import (
    ExtractionResult,
    ensure_extraction_schema,
    mark_pending,
    select_pending_ads,
    sync_extraction_state,
    write_results
)

logger = logging.getLogger(__name__)

async def extract_ads(
    conn,
    llm: LLMClient,
    *,
    concurrency: int = 1,
    extractor_version: str = "v1",
    batch_size: int = 100,
    log = None
) -> ExtractionResult:
    log = log or logger

    ensure_extraction_schema(conn)
    sync_extraction_state(conn)

    pending = select_pending_ads(
        conn, extractor_version=extractor_version
    )

    if not pending:
        log.info("extract_ads: no pending ads")
        return ExtractionResult(0, 0, 0, 0.0)

    total = len(pending)
    log.info(
        f"extract_ads: {total} pending ads \n"
        f"concurrency={concurrency} \n batch_size={batch_size} \n "
        f"extractor_version={extractor_version}"
    )

    sem = asyncio.Semaphore(concurrency)
    completed = 0

    async def one(ad_id: str, ad_text: str):
        nonlocal completed

        async with sem:
            start = time.perf_counter()
            
            try:
                profile = await llm.extract_profile(ad_text)
                result = (
                    ad_id,
                    profile.model_dump_json(),
                    None,
                    time.perf_counter() - start,
                )
                status = "SUCCESS"
            except Exception as exc:
                result = (
                    ad_id,
                    None,
                    str(exc),
                    time.perf_counter() - start
                )
                status = "FAILURE"

        completed += 1
        elapsed = result[3]

        if status == "SUCCESS":
            log.info(
                f"[{completed}/{total}] SUCCESS ad_id={ad_id} ({elapsed:.1f}s)"
            )
        else:
            log.warning(
                f"[{completed}/{total}] FAILURE ad_id={ad_id} "
                f"({elapsed:.1f}s): {str(result[2])[:200]}"
            )

        return result

    success = 0
    failed = 0
    total_elapsed = 0.0
    n_batches = (total + batch_size - 1) // batch_size

    for batch_idx, start_idx in enumerate(range(0, total, batch_size), start=1):
        batch = pending[start_idx:start_idx + batch_size]

        log.info(
            f"batch {batch_idx}/{n_batches}: {len(batch)} ad(s) "
            f"-> status PENDING"
        )

        mark_pending(
            conn,
            [row[0] for row in batch]
        )

        results = await asyncio.gather(
            *(one(ad_id, ad_text) for ad_id, ad_text in batch)
        )

        batch_success, batch_failed = write_results(
            conn, results, extractor_version
        )
        success += batch_success
        failed += batch_failed
        total_elapsed += sum(r[3] for r in results)

        log.info(
            f"batch {batch_idx}/{n_batches} terminé: "
            f"{batch_success} success, {batch_failed} failed"
        )

    total = success + failed
    avg = total_elapsed / total if total else 0.0

    log.info(
        f"extract_ads terminé: {success} success, {failed} failed, "
        f"temps moyen={avg:.1f}s"
    )

    return ExtractionResult(
        selected_ads=len(pending),
        success=success,
        failed=failed,
        avg_extraction_time=avg
    )
