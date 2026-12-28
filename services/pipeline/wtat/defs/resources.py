import dagster as dg
from dagster_duckdb import DuckDBResource

from wtat.settings import settings

@dg.definitions
def resources():
    return dg.Definitions(
        resources={
            "database": DuckDBResource(database=str(settings.db_path))
        }
    )
