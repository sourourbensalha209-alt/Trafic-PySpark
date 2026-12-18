"""Schémas, transformations et conventions partagés entre batch et streaming."""
import os
from pathlib import Path
from pyspark.sql import SparkSession, functions as F, types as T

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "Metro_Interstate_Traffic_Volume.csv.gz"
RESULTS = ROOT / "results"
RUNTIME = ROOT / "runtime"
MODEL = RUNTIME / "model"
CLASSES = ["Faible", "Modere", "Eleve"]
RAW = T.StructType([
    T.StructField("holiday", T.StringType()),
    T.StructField("temp", T.DoubleType()),
    T.StructField("rain_1h", T.DoubleType()),
    T.StructField("snow_1h", T.DoubleType()),
    T.StructField("clouds_all", T.IntegerType()),
    T.StructField("weather_main", T.StringType()),
    T.StructField("weather_description", T.StringType()),
    T.StructField("date_time", T.StringType()),
    T.StructField("traffic_volume", T.IntegerType()),
])
HOURLY = T.StructType([
    T.StructField("date_time", T.StringType()),
    T.StructField("traffic_volume", T.IntegerType()),
    T.StructField("temp_c", T.DoubleType()),
    T.StructField("rain_mm", T.DoubleType()),
    T.StructField("snow_mm", T.DoubleType()),
    T.StructField("cloud_pct", T.DoubleType()),
    T.StructField("is_holiday", T.IntegerType()),
    T.StructField("rainy", T.IntegerType()),
    T.StructField("snowy", T.IntegerType()),
    T.StructField("low_visibility", T.IntegerType()),
])
FEATURES = [
    "hour_sin", "hour_cos", "dow_sin", "dow_cos", "month_sin",
    "month_cos", "hour", "dow", "weekend", "is_holiday", "temp_c",
    "rain_mm", "snow_mm", "cloud_pct", "rainy", "snowy", "low_visibility",
]

def make_spark(name):
    # UTC technique : conserver l'heure locale telle qu'elle figure dans le CSV (pas de conversion).
    os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
    return (SparkSession.builder.master(os.environ.get("SPARK_MASTER", "local[2]"))
            .appName(name).config("spark.sql.session.timeZone", "UTC")
            .config("spark.sql.shuffle.partitions", "8")
            .config("spark.sql.adaptive.enabled", "true")
            .config("spark.sql.ansi.enabled", "false")
            .config("spark.driver.memory", "2g")
            .getOrCreate())

def read_raw(spark, path=DATA):
    return (spark.read.schema(RAW).option("header", True)
            .option("mode", "FAILFAST").csv(str(path)))

def valid_raw(raw):
    return (raw.withColumn("timestamp", F.to_timestamp("date_time", "yyyy-MM-dd HH:mm:ss"))
            .dropna(subset=["timestamp", "traffic_volume", "holiday", "weather_main"])
            .filter(F.col("traffic_volume") >= 0)
            .filter(F.col("weather_main") != ""))

def prepare_hourly(raw):
    """Une mesure par heure. Les doublons météorologiques sont agrégés sans sommer le trafic."""
    base = valid_raw(raw).dropDuplicates()
    valid_temp = F.when(F.col("temp").between(200, 330), F.col("temp") - 273.15)
    valid_rain = F.when(F.col("rain_1h").between(0, 100), F.col("rain_1h"))
    valid_snow = F.when(F.col("snow_1h").between(0, 100), F.col("snow_1h"))
    valid_cloud = F.when(F.col("clouds_all").between(0, 100), F.col("clouds_all").cast("double"))
    return (base.groupBy("timestamp").agg(
        F.max("traffic_volume").alias("traffic_volume"),
        F.avg(valid_temp).alias("temp_c"),
        F.max(valid_rain).alias("rain_mm"), F.max(valid_snow).alias("snow_mm"),
        F.avg(valid_cloud).alias("cloud_pct"),
        F.max(F.when(F.lower("holiday") != "none", 1).otherwise(0)).alias("is_holiday"),
        F.max(F.when(F.col("weather_main").isin("Rain", "Drizzle", "Thunderstorm"), 1).otherwise(0)).alias("rainy"),
        F.max(F.when(F.col("weather_main") == "Snow", 1).otherwise(0)).alias("snowy"),
        F.max(F.when(F.col("weather_main").isin("Fog", "Mist", "Haze", "Smoke"), 1).otherwise(0)).alias("low_visibility"),
    ).withColumn("date_time", F.date_format("timestamp", "yyyy-MM-dd HH:mm:ss"))
      .select("date_time", *[x.name for x in HOURLY.fields if x.name != "date_time"]))

def clean_hourly(df):
    """Validation commune, compatible avec un DataFrame streaming."""
    return (df.withColumn("timestamp", F.to_timestamp("date_time", "yyyy-MM-dd HH:mm:ss"))
            .dropna(subset=["timestamp", "traffic_volume", "is_holiday", "rainy", "snowy", "low_visibility"])
            .filter(F.col("traffic_volume") >= 0)
            .filter(F.col("is_holiday").isin(0, 1) & F.col("rainy").isin(0, 1)
                    & F.col("snowy").isin(0, 1) & F.col("low_visibility").isin(0, 1))
            .withColumn("temp_c", F.when(F.col("temp_c").between(-73.15, 56.85), F.col("temp_c")))
            .withColumn("rain_mm", F.when(F.col("rain_mm").between(0, 100), F.col("rain_mm")))
            .withColumn("snow_mm", F.when(F.col("snow_mm").between(0, 100), F.col("snow_mm")))
            .withColumn("cloud_pct", F.when(F.col("cloud_pct").between(0, 100), F.col("cloud_pct"))))

def feature_engineering(df, medians):
    df = clean_hourly(df).fillna(medians)
    df = (df.withColumn("hour", F.hour("timestamp"))
          .withColumn("dow", F.dayofweek("timestamp"))  # dimanche=1 ; samedi=7
          .withColumn("month", F.month("timestamp"))
          .withColumn("weekend", F.when(F.col("dow").isin(1, 7), 1).otherwise(0)))
    import math
    for name, period, offset in [("hour", 24, 0), ("dow", 7, 1), ("month", 12, 1)]:
        angle = (F.col(name) - offset) * (2 * math.pi / period)
        df = df.withColumn(name + "_sin", F.sin(angle)).withColumn(name + "_cos", F.cos(angle))
    return df

def congestion(column, q50, q85):
    x = F.col(column) if isinstance(column, str) else column
    return (F.when(x.isNull(), F.lit(None).cast("string"))
            .when(x < q50, "Faible").when(x < q85, "Modere").otherwise("Eleve"))

def score(model, data, q50, q85):
    return (model.transform(data)
            .withColumn("prediction", F.greatest(F.lit(0.0), F.col("prediction")))
            .withColumn("niveau_observe", congestion("traffic_volume", q50, q85))
            .withColumn("niveau_prevu", congestion("prediction", q50, q85)))

def stop(spark):
    spark.stop()
