"""Lecture batch du stockage Parquet produit par le flux."""
from common import *
from streaming import OUTPUT
if __name__=="__main__":
    spark=make_spark("Traffic-Lecture-Analytique")
    try:
        df=spark.read.parquet(str(OUTPUT))
        df.printSchema()
        print("Nombre de lignes :",df.count())
        df.createOrReplaceTempView("stream_trafic")
        spark.sql("""SELECT niveau_prevu, count(*) AS observations,
            round(avg(prediction),2) AS moyenne_prevue,round(avg(traffic_volume),2) AS moyenne_observee
            FROM stream_trafic GROUP BY niveau_prevu ORDER BY niveau_prevu""").show()
        spark.sql("""SELECT jour, count(*) AS observations,
           sum(CASE WHEN alert THEN 1 ELSE 0 END) AS alertes,
           round(avg(prediction),2) AS volume_moyen
           FROM stream_trafic GROUP BY jour ORDER BY jour""").show()
        df.filter("alert").orderBy("timestamp").show(20,truncate=False)
    finally: stop(spark)
