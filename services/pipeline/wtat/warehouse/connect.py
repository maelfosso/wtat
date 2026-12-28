import duckdb
from wtat.settings import settings

def connect(read_only: bool = False):
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(
        str(settings.db_path),
        read_only=read_only
    )
