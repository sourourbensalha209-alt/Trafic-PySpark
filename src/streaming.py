"""CSV déposés progressivement -> prédiction/alerte -> Parquet partitionné + checkpoint."""
import argparse, csv, json, shutil, time
from pathlib import Path
from pyspark.ml import PipelineModel
from common import *

INPUT=RUNTIME/"input_csv"
OUTPUT=RUNTIME/"output_parquet"
CHECKPOINT=RUNTIME/"chk_parquet"

def deposit(rows, header, index, target=INPUT):
    target.mkdir(parents=True,exist_ok=True)
    temp=target.parent / f".traffic_{index:04d}.tmp"
    final=target/f"traffic_{index:04d}.csv"
    if final.exists(): raise FileExistsError(final)
    with temp.open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f); w.writerow(header); w.writerows(rows)
    temp.replace(final)  # dépôt atomique : Spark ne lit jamais un fichier incomplet

def replay_rows():
    with (RESULTS/"replay.csv").open(newline="",encoding="utf-8") as f:
        reader=csv.reader(f); header=next(reader); return header,list(reader)

def create_query(spark):
    conf=json.loads((RUNTIME/"config.json").read_text(encoding="utf-8"))
    model=PipelineModel.load(str(MODEL))
    INPUT.mkdir(parents=True,exist_ok=True)
    raw=(spark.readStream.schema(HOURLY).option("header",True)
         .option("mode","FAILFAST").option("maxFilesPerTrigger",1).csv(str(INPUT)))
    prepared=feature_engineering(raw,conf["medians"])
    detected=(score(model,prepared,conf["q50"],conf["q85"])
        .withColumn("alert",F.col("niveau_prevu")=="Eleve")
        .withColumn("jour",F.to_date("timestamp"))
        .select("timestamp","traffic_volume","prediction","niveau_observe","niveau_prevu","alert","jour"))
    return (detected.writeStream.format("parquet").outputMode("append")
            .option("path",str(OUTPUT)).option("checkpointLocation",str(CHECKPOINT))
            .partitionBy("jour").trigger(processingTime="3 seconds").start())

def main():
    p=argparse.ArgumentParser(); p.add_argument("--demo",action="store_true",
        help="Rejeu fini de quatre micro-batches dans des dossiers neufs.")
    p.add_argument("--reset",action="store_true",help="Supprime UNIQUEMENT les dossiers runtime du flux.")
    args=p.parse_args()
    if args.reset:
        for path in [INPUT,OUTPUT,CHECKPOINT]:
            if path.exists(): shutil.rmtree(path)
    if args.demo and any(path.exists() and any(path.iterdir()) for path in [INPUT,OUTPUT,CHECKPOINT]):
        p.error("Dossiers non vides : utiliser --demo --reset pour un nouveau rejeu.")
    spark=make_spark("Traffic-Urban-Streaming")
    spark.sparkContext.setLogLevel("WARN")
    q=None
    try:
        q=create_query(spark)
        print("Flux actif:",q.isActive,"| Spark UI:",spark.sparkContext.uiWebUrl,flush=True)
        if args.demo:
            header,rows=replay_rows()
            progress=[]
            for i in range(0,len(rows),24):
                deposit(rows[i:i+24],header,i//24)
                q.processAllAvailable()
                batch=[x for x in q.recentProgress if x.get("numInputRows",0)>0]
                last=batch[-1]
                progress.append({k:last[k] for k in ["batchId","numInputRows","inputRowsPerSecond","processedRowsPerSecond"]})
                print("Batch",progress[-1],flush=True)
            q.stop(); q=None
            output=spark.read.parquet(str(OUTPUT))
            total=output.count()
            assert total==len(rows),f"Attendu {len(rows)}, reçu {total}"
            assert output.select("timestamp").distinct().count()==total
            # Redémarrage sans nouveau fichier : le checkpoint doit empêcher le retraitement.
            q=create_query(spark); q.processAllAvailable(); q.stop(); q=None
            output=spark.read.parquet(str(OUTPUT))
            assert output.count()==total,"Rejeu inattendu après redémarrage"
            levels=output.groupBy("niveau_prevu").agg(F.count("*").alias("n"),F.round(F.avg("prediction"),2).alias("volume_moyen")).orderBy("niveau_prevu")
            levels.show()
            output.orderBy("timestamp").show(10,truncate=False)
            result=dict(rows_emitted=len(rows),rows_written=total,distinct_timestamps=total,
                        alerts=output.filter("alert").count(),observed_elevated=output.filter("niveau_observe = 'Eleve'").count(),
                        restart_verified=True,batches=progress,levels=[r.asDict() for r in levels.collect()])
            (RESULTS/"streaming_metrics.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
            (output.orderBy("timestamp")
                .withColumn("timestamp", F.date_format("timestamp", "yyyy-MM-dd HH:mm:ss"))
                .withColumn("jour", F.col("jour").cast("string"))
                .toPandas().to_csv(RESULTS/"streaming_predictions.csv",index=False))
        else:
            print("Déposer des fichiers avec generate_csv.py ; Ctrl+C pour quitter.",flush=True)
            while q.isActive:
                q.awaitTermination(5)
                print(q.status, q.lastProgress and {"batch":q.lastProgress["batchId"],"lignes":q.lastProgress["numInputRows"]},flush=True)
    except KeyboardInterrupt:
        print("Arrêt demandé.")
    finally:
        if q is not None: q.stop()
        stop(spark)

if __name__=="__main__":
    main()
