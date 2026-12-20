"""`lae publish-uc`: copies a release's curated tables into Unity Catalog as
Delta tables. Runs on Databricks, where a Spark session exists."""
from __future__ import annotations

import pandas as pd

from lae_pipeline.build import BuildResult

RELEASE_COLUMN = "release_id"


def _active_spark():
    # pyspark exists only on Databricks compute, hence the local import.
    from pyspark.sql import SparkSession

    spark = SparkSession.getActiveSession()
    if spark is None:
        raise RuntimeError("no active Spark session; run publish-uc on Databricks")
    return spark


def write_tables(build: BuildResult, catalog: str, schema: str, spark=None) -> list[str]:
    """Each table is partitioned by release_id, and a re-run replaces only that
    release's partition, so publishing is idempotent and history accumulates."""
    spark = spark or _active_spark()
    paths = dict(build.tables)
    history = next(iter(paths.values())).parent / "publication_releases.parquet"
    if history.exists():
        paths["publication_releases"] = history
    names = []
    for table, path in paths.items():
        df = pd.read_parquet(path)
        name = f"{catalog}.{schema}.{table}"
        names.append(name)
        if df.empty:
            # Spark can't infer a schema from an empty frame; clearing the
            # release's partition keeps re-runs from leaving stale rows behind.
            if spark.catalog.tableExists(name):
                spark.sql(f"DELETE FROM {name} WHERE {RELEASE_COLUMN} = '{build.release_id}'")
            continue
        if RELEASE_COLUMN not in df.columns:
            df[RELEASE_COLUMN] = build.release_id
        (spark.createDataFrame(df).write.format("delta").mode("overwrite")
         .option("replaceWhere", f"{RELEASE_COLUMN} = '{build.release_id}'")
         .option("mergeSchema", "true")
         .partitionBy(RELEASE_COLUMN)
         .saveAsTable(name))
    return names
