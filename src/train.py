"""Analyse batch, Spark ML, évaluation chronologique et export des résultats."""
import json
from time import perf_counter
from pyspark.sql import functions as F
from pyspark.ml import Pipeline
from pyspark.ml.feature import VectorAssembler
from pyspark.ml.regression import LinearRegression, RandomForestRegressor
from pyspark.ml.evaluation import RegressionEvaluator
from common import *
import pandas as pd

TRAIN_END, VALID_END = "2017-01-01", "2018-01-01"

def as_dict(row):
    return row.asDict(recursive=True)

def metrics(df):
    return {m: float(RegressionEvaluator(labelCol="traffic_volume", predictionCol="prediction",
            metricName=m).evaluate(df)) for m in ["mae", "rmse", "r2"]}

def classification(df):
    matrix = [[0] * 3 for _ in CLASSES]
    for r in df.groupBy("niveau_observe", "niveau_prevu").count().collect():
        matrix[CLASSES.index(r[0])][CLASSES.index(r[1])] = int(r[2])
    rows = []
    for i, label in enumerate(CLASSES):
        tp = matrix[i][i]
        support = sum(matrix[i])
        pp = sum(row[i] for row in matrix)
        p, r = tp / pp if pp else 0, tp / support if support else 0
        rows.append(dict(niveau=label, precision=p, rappel=r,
                         f1=2*p*r/(p+r) if p+r else 0, support=support))
    total = sum(map(sum, matrix))
    return dict(matrix=matrix, classes=rows, accuracy=sum(matrix[i][i] for i in range(3))/total,
                macro_f1=sum(r["f1"] for r in rows)/3)

def export(df, name):
    df.toPandas().to_csv(RESULTS / name, index=False)

def main():
    spark = make_spark("Traffic-Urban-Batch")
    spark.sparkContext.setLogLevel("WARN")
    RESULTS.mkdir(exist_ok=True); RUNTIME.mkdir(exist_ok=True)
    start = perf_counter()
    try:
        raw = read_raw(spark).cache()
        raw.printSchema()
        raw.show(5, truncate=False)
        quality = dict(raw_rows=raw.count(), exact_duplicates=raw.count()-raw.dropDuplicates().count(),
            distinct_timestamps=raw.select("date_time").distinct().count(),
            conflicting_volume_hours=raw.groupBy("date_time").agg(F.countDistinct("traffic_volume").alias("n")).filter("n > 1").count(),
            invalid_temp=raw.filter(~F.col("temp").between(200,330)).count(),
            invalid_rain=raw.filter(~F.col("rain_1h").between(0,100)).count(),
            null_counts=as_dict(raw.select(*[F.sum(F.col(c).isNull().cast("int")).alias(c) for c in raw.columns]).first()))
        assert quality["conflicting_volume_hours"] == 0, "Conflit de volume pour une même heure"
        hourly = prepare_hourly(raw).cache()
        quality.update(hourly_rows=hourly.count(), missing_after_aggregation=as_dict(hourly.select(
            *[F.sum(F.col(c).isNull().cast("int")).alias(c) for c in hourly.columns]).first()))
        summary = as_dict(hourly.agg(F.min("date_time").alias("debut"), F.max("date_time").alias("fin"),
            F.avg("traffic_volume").alias("moyenne"), F.stddev("traffic_volume").alias("ecart_type"),
            F.min("traffic_volume").alias("minimum"), F.max("traffic_volume").alias("maximum")).first())
        from datetime import datetime
        full_hours = int((datetime.fromisoformat(summary["fin"])-datetime.fromisoformat(summary["debut"])).total_seconds()/3600)+1
        quality["missing_hours"] = full_hours-quality["hourly_rows"]
        raw.unpersist()
        hourly.createOrReplaceTempView("trafic")
        hour_query = spark.sql("""SELECT hour(to_timestamp(date_time)) AS heure,
            CASE WHEN dayofweek(to_timestamp(date_time)) IN (1,7) THEN 'Week-end' ELSE 'Semaine' END AS type_jour,
            round(avg(traffic_volume),2) AS volume_moyen, count(*) AS observations
            FROM trafic GROUP BY 1,2 ORDER BY 1,2""")
        hour_query.explain()
        export(hour_query, "profil_horaire.csv")
        export(spark.sql("""SELECT substring(date_time,1,7) AS mois, round(avg(traffic_volume),2) AS volume_moyen,
                           count(*) AS observations FROM trafic GROUP BY 1 ORDER BY 1"""), "profil_mensuel.csv")
        export(hourly.select("traffic_volume"), "distribution.csv")
        export(spark.sql("""SELECT rainy, round(avg(traffic_volume),2) AS volume_moyen,
                           count(*) AS observations FROM trafic GROUP BY rainy ORDER BY rainy"""), "meteo.csv")
        train0 = hourly.filter(F.col("date_time") < TRAIN_END)
        valid0 = hourly.filter((F.col("date_time") >= TRAIN_END)&(F.col("date_time") < VALID_END))
        test0 = hourly.filter(F.col("date_time") >= VALID_END)
        # Paramètres estimés uniquement sur le passé d'entraînement.
        num = ["temp_c","rain_mm","snow_mm","cloud_pct"]
        medians = dict(zip(num, [float(x[0]) for x in train0.approxQuantile(num,[0.5],0.001)]))
        q50,q85 = train0.approxQuantile("traffic_volume",[0.5,0.85],0.001)
        train,valid,test=[feature_engineering(x,medians).cache() for x in [train0,valid0,test0]]
        splits = {}
        for name,d in [("train",train),("validation",valid),("test",test)]:
            splits[name] = as_dict(d.agg(F.count("*").alias("n"), F.min("date_time").alias("debut"),
                                           F.max("date_time").alias("fin")).first())
        assert sum(x["n"] for x in splits.values()) == quality["hourly_rows"]
        assert splits["train"]["fin"] < splits["validation"]["debut"] < splits["test"]["debut"]
        conf = dict(medians=medians,q50=float(q50),q85=float(q85),features=FEATURES)
        # Référence naïve : moyenne historique pour le couple jour de semaine × heure.
        ref = train.groupBy("dow","hour").agg(F.avg("traffic_volume").alias("prediction"))
        mean = train.agg(F.avg("traffic_volume")).first()[0]
        def baseline(d):
            return d.join(F.broadcast(ref),["dow","hour"],"left").fillna({"prediction":float(mean)})
        assembler = VectorAssembler(inputCols=FEATURES,outputCol="features")
        candidates = {
            "Regression lineaire": LinearRegression(labelCol="traffic_volume",featuresCol="features",
                                                    regParam=0.1,maxIter=50),
            "Random Forest (profondeur 8)": RandomForestRegressor(labelCol="traffic_volume",featuresCol="features",
                                                                 seed=42,numTrees=40,maxDepth=8,maxBins=32),
            "Random Forest (profondeur 12)": RandomForestRegressor(labelCol="traffic_volume",featuresCol="features",
                                                                  seed=42,numTrees=40,maxDepth=12,maxBins=32),
        }
        timing={}; val_scores={"Reference jour-heure":metrics(baseline(valid))}
        models={}
        for name,estimator in candidates.items():
            t=perf_counter()
            model=Pipeline(stages=[assembler,estimator]).fit(train)
            models[name]=model
            pred=score(model,valid,q50,q85).cache()
            val_scores[name]=metrics(pred)
            pred.unpersist()
            timing[name]=round(perf_counter()-t,2)
            print("Validation:",name,val_scores[name],flush=True)
        # Sélection des modèles ML par MAE validation, test jamais utilisé pour l'ajustement.
        selected=min(models,key=lambda name:val_scores[name]["mae"])
        model=models[selected]
        model.write().overwrite().save(str(MODEL))
        conf["selected_model"]=selected
        (RUNTIME/"config.json").write_text(json.dumps(conf,indent=2),encoding="utf-8")
        pred=score(model,test,q50,q85).cache()
        test_scores={"Reference jour-heure":metrics(baseline(test)),selected:metrics(pred)}
        classifier=classification(pred)
        export(pred.select("date_time","traffic_volume","prediction","niveau_observe","niveau_prevu").orderBy("date_time"), "predictions_test.csv")
        # Rejeu d'observations horaires hors apprentissage, avec volume observé pour la vérification.
        replay=test0.orderBy(F.desc("date_time")).limit(96).orderBy("date_time")
        export(replay.select(*[x.name for x in HOURLY.fields]), "replay.csv")
        if hasattr(model.stages[-1],"featureImportances"):
            pd.DataFrame({"variable":FEATURES,"importance":model.stages[-1].featureImportances.toArray()}).sort_values("importance",ascending=False).to_csv(RESULTS/"importances.csv",index=False)
        results=dict(spark=spark.version,quality=quality,summary=summary,splits=splits,config=conf,
                     validation=val_scores,test=test_scores,classification=classifier,timing_seconds=timing,
                     duration_seconds=round(perf_counter()-start,2))
        (RESULTS/"metrics.json").write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding="utf-8")
        print(json.dumps(results,indent=2,ensure_ascii=False))
        for x in [pred,train,valid,test,hourly]: x.unpersist()
    finally:
        stop(spark)

if __name__=="__main__":
    main()
