import dagster as dg
from dagster_duckdb import DuckDBResource

from wtat.settings import settings
from wtat.llm.client import LLMClient

@dg.resource
def llm_resource(context):
    return LLMClient()

class LLMResource(dg.ConfigurableResource):
    def get_client(self) -> LLMClient:
        return LLMClient()

@dg.definitions
def resources():
    return dg.Definitions(
        resources={
            "database": DuckDBResource(database=str(settings.db_path)),
            "llm": LLMResource()
        }
    )
