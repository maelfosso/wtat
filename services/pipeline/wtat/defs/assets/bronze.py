import dagster as dg

from wtat.steps import load_bronze

@dg.asset()
def bronze(
    context: dg.AssetExecutionContext,
) -> dg.MaterializeResult:

    load_bronze()

    return dg.MaterializeResult()

