"""Tests d'intégration légers des transformations PySpark."""
import sys, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from common import *
class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spark=make_spark("Traffic-Tests")
        cls.spark.sparkContext.setLogLevel("ERROR")
    @classmethod
    def tearDownClass(cls):stop(cls.spark)
    def test_congestion_boundaries(self):
        samples=self.spark.createDataFrame([(99,),(100,),(199,),(200,),(None,)],"volume int")
        actual=[r[0] for r in samples.select(congestion("volume",100,200)).collect()]
        self.assertEqual(actual,["Faible","Modere","Modere","Eleve",None])
    def test_aggregation_and_outlier(self):
        records=[("None",280.,0.,0.,10,"Clear","sky","2018-01-01 06:00:00",500),
                 ("None",0.,9831.3,0.,80,"Rain","rain","2018-01-01 06:00:00",500),
                 ("None",280.,0.,0.,10,"Clear","sky","2018-01-01 06:00:00",500)]
        h=prepare_hourly(self.spark.createDataFrame(records,RAW)).collect()
        self.assertEqual(len(h),1);self.assertEqual(h[0].traffic_volume,500)
        self.assertAlmostEqual(h[0].temp_c,6.85,places=2)
        self.assertEqual(h[0].rain_mm,0.);self.assertEqual(h[0].rainy,1)
    def test_shared_features(self):
        records=[("2018-01-06 06:00:00",500,None,0.,0.,10.,0,0,0,0),
                 ("invalid",500,0.,0.,0.,10.,0,0,0,0)]
        d=feature_engineering(self.spark.createDataFrame(records,HOURLY),
                              {"temp_c":12.,"rain_mm":0.,"snow_mm":0.,"cloud_pct":50.})
        r=d.collect();self.assertEqual(len(r),1)
        self.assertEqual(r[0].temp_c,12.);self.assertEqual(r[0].weekend,1)
        self.assertAlmostEqual(r[0].hour_sin,1.0)
        self.assertNotIn("traffic_volume",FEATURES)
if __name__=="__main__":unittest.main(verbosity=2)
