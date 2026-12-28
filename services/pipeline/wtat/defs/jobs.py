import dagster as dg

wtat_pipeline = dg.define_asset_job(
    name="wtat_pipeline",
    selection=dg.AssetSelection.all()
)
