from wtat.settings import settings
from wtat.warehouse.bronze import BronzeResult, load_bronze as _load_bronze

def load_bronze(conn, pages: list[str] | None = None) -> BronzeResult:
    return _load_bronze(conn, settings.raw_root, pages or settings.pages)

