"""PySpark + Delta Lake pipeline for a RAG index: bronze, silver, gold, incremental MERGE.

RUN LOCALLY with Spark in local mode. NOT RUN on Databricks or EMR. The embedder is a
hashing stand-in, so the vectors carry no meaning: replace it with a model call.
"""
import hashlib
import os
import sys
import tempfile

import pandas as pd
from delta import DeltaTable, configure_spark_with_delta_pip
from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql.types import ArrayType, FloatType, StringType

DIM = 8
os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
os.environ.setdefault("PYSPARK_PYTHON", sys.executable)   # workers use this Python


def make_spark():
    builder = (SparkSession.builder.master("local[2]").appName("rag-pipeline")
               .config("spark.sql.shuffle.partitions", "4")
               .config("spark.ui.enabled", "false")
               .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
               .config("spark.sql.catalog.spark_catalog",
                       "org.apache.spark.sql.delta.catalog.DeltaCatalog"))
    if os.environ.get("IVY_DIR"):                 # where Spark caches downloaded jars
        builder = builder.config("spark.jars.ivy", os.environ["IVY_DIR"])
    spark = configure_spark_with_delta_pip(builder).getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark


def silver(bronze):
    """Clean text, mask PII, keep the newest copy of each document, flag bad rows."""
    text = F.trim(F.regexp_replace("text", r"\s+", " "))
    text = F.regexp_replace(text, r"[\w.+-]+@[\w-]+\.[\w.]+", "<EMAIL>")
    text = F.regexp_replace(text, r"\b[A-Z]{5}[0-9]{4}[A-Z]\b", "<PAN>")
    newest = Window.partitionBy("doc_id").orderBy(F.col("loaded_at").desc())
    rows = (bronze.withColumn("text", text)
            .withColumn("n", F.row_number().over(newest)).filter("n = 1").drop("n"))
    good = F.coalesce((F.length("text") >= 20) & (F.size("groups") > 0), F.lit(False))
    return rows.filter(good), rows.filter(~good)     # second frame goes to quarantine


@F.udf(ArrayType(StringType()))
def split_words(text, size=12, overlap=3):
    words = text.split()
    step = size - overlap
    return [" ".join(words[i:i + size]) for i in range(0, max(len(words) - overlap, 1), step)]


@F.pandas_udf(ArrayType(FloatType()))
def embed(texts: pd.Series) -> pd.Series:
    # A pandas UDF gets a BATCH, so a real version can send one model request per batch.
    def one(text):
        digest = hashlib.sha256(text.encode()).digest()
        return [b / 255 for b in digest[:DIM]]
    return texts.map(one)


def gold(silver_rows):
    chunks = silver_rows.select("doc_id", "groups", F.posexplode(split_words("text"))
                                .alias("position", "chunk"))
    return (chunks
            .withColumn("chunk_id", F.concat_ws("#", "doc_id", "position"))
            .withColumn("chunk_hash", F.sha2(F.concat_ws("|", "chunk", F.array_sort(
                "groups").cast("string")), 256)))


def upsert(spark, path, new_chunks):
    """Embed only new or changed chunks, then MERGE. Returns the number embedded."""
    if not DeltaTable.isDeltaTable(spark, path):
        (new_chunks.withColumn("vector", embed("chunk")).write.format("delta")
         .option("delta.enableChangeDataFeed", "true").save(path))
        return spark.read.format("delta").load(path).count()
    old = spark.read.format("delta").load(path).select("chunk_id", "chunk_hash")
    changed = new_chunks.join(old, ["chunk_id", "chunk_hash"], "left_anti")
    changed = changed.withColumn("vector", embed("chunk")).localCheckpoint()
    embedded = changed.count()
    gone = old.join(new_chunks, "chunk_id", "left_anti").select("chunk_id").localCheckpoint()
    table = DeltaTable.forPath(spark, path)
    (table.alias("t").merge(changed.alias("s"), "t.chunk_id = s.chunk_id")
     .whenMatchedUpdateAll().whenNotMatchedInsertAll().execute())
    (table.alias("t").merge(gone.alias("s"), "t.chunk_id = s.chunk_id")
     .whenMatchedDelete().execute())
    return embedded


SCHEMA = "doc_id string, text string, groups array<string>, loaded_at int"
DAY1 = [
    ("leave", "Employees get 24 days of paid annual leave each calendar year. Unused leave "
     "of up to 10 days carries forward. Mail hr@acme.example for questions.", ["all"], 1),
    ("travel", "Hotel cost is capped at INR 7000 per night in metro cities. Submit claims "
     "within 30 days of the trip with original bills.", ["all"], 1),
    ("payroll", "Band L5 ranges from INR 38 lakh to INR 52 lakh per year.", ["hr"], 1),
    ("broken", "n/a", ["all"], 1),
]
DAY2 = [   # travel changed, payroll was removed at the source
    DAY1[0],
    ("travel", DAY1[1][1].replace("7000", "8000"), ["all"], 2),
]


def run(spark, path, rows):
    good, bad = silver(spark.createDataFrame(rows, SCHEMA))
    chunks = gold(good).cache()
    total, embedded = chunks.count(), upsert(spark, path, chunks)
    chunks.unpersist()
    return {"good_docs": good.count(), "quarantined": bad.count(),
            "chunks": total, "embedded": embedded}


def demo():
    spark = make_spark()
    with tempfile.TemporaryDirectory() as path:
        print("day 1:", run(spark, path, DAY1))
        print("rerun:", run(spark, path, DAY1))
        print("day 2:", run(spark, path, DAY2))
        table = spark.read.format("delta").load(path)
        print("documents in index:", sorted(r[0] for r in table.select("doc_id")
                                             .distinct().collect()))
        print("PII masked:", table.filter(F.col("chunk").contains("<EMAIL>")).count() > 0)
        history = DeltaTable.forPath(spark, path).history()
        print("versions:", [r["operation"] for r in history.orderBy("version").collect()])
    spark.stop()


if __name__ == "__main__":
    demo()
