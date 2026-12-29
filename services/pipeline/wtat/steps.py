from wtat.settings import settings
from wtat.warehouse.bronze import BronzeResult, load_bronze as _load_bronze
from wtat.warehouse.silver import SilverResult, process_posts as _process_posts

def load_bronze(conn, pages: list[str] | None = None) -> BronzeResult:
    return _load_bronze(conn, settings.raw_root, pages or settings.pages)

def process_posts(conn,  processor_version="v1") -> SilverResult:
    return _process_posts(conn, processor_version)
