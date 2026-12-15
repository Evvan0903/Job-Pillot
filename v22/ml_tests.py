"""Execute with python -m unittest v22.ml_tests after running the external study."""
from itertools import combinations
import hashlib
import json
import unittest
import numpy as np
import pandas as pd
from v21.benchmark import KEY, STAGES
from v22.ml_data import ANCHOR, PROTOCOL, load, partitions, outcomes, OUT
from v22.ml_benchmark import sigmoid, calibrate


class RecruitmentValidation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d,cls.x=load()
        cls.g,cls.cv=partitions(cls.d)
        cls.result=json.loads((OUT/"ml_results.json").read_text())

    def disjoint(self,a,b):
        for k in KEY:
            self.assertFalse(set(self.d.loc[a,k]) & set(self.d.loc[b,k]))
        self.assertLess(self.d.loc[a,"anchor"].max()+pd.Timedelta(days=90),
                        self.d.loc[b,"anchor"].min())

    def test_exclusion_and_independence(self):
        self.assertEqual(int(self.d.unused.sum()),3732)
        self.assertTrue(self.d.loc[self.g["holdout"],"unused"].all())
        for k in ("fit","calibration","threshold"):
            self.assertTrue(self.d.loc[self.g[k],"development"].all())
        for a,b in combinations(["fit","calibration","threshold","holdout"],2):
            self.disjoint(self.g[a],self.g[b])
        self.assertEqual(len(self.cv),3)
        for a,b in self.cv:
            self.disjoint(a,b)
            self.assertTrue(a.union(b).isin(self.g["fit"]).all())

    def test_target_boundaries(self):
        df=pd.DataFrame({k:pd.NaT for k in ANCHOR+STAGES},index=range(4))
        df["candidate_id"]=range(4)
        df["job_id"]=1
        df[ANCHOR[0]]=pd.Timestamp("2020-01-01")
        df[STAGES[0]]=df[ANCHOR[0]]+pd.to_timedelta([-1,0,90,91],unit="D")
        labels=outcomes(df)
        self.assertEqual(labels.target.tolist(),[0,1,1,0])
        self.assertEqual(labels.eligible.tolist(),[False,True,True,True])

    def test_calibration_direction(self):
        raw=np.array([.1,.2,.7,.8])
        self.assertEqual(sigmoid(raw,[1,1,0,0]),(1.,0.))
        self.assertTrue(np.all(np.diff(calibrate(raw,sigmoid(raw,[0,0,1,1])))>0))

    def test_search_and_features(self):
        self.assertEqual(self.result["protocol_sha256"],hashlib.sha256(PROTOCOL.read_bytes()).hexdigest())
        self.assertEqual(self.x.shape[1],8)
        self.assertTrue(all(c.endswith(("_jaccard","_coverage")) for c in self.x))
        trials=pd.read_csv(OUT/"ml_search.csv")
        self.assertEqual(len(trials),24)
        lock=json.loads((OUT/"ml_lock.json").read_text())
        for name,df in trials.groupby("model"):
            self.assertAlmostEqual(lock[name]["settings"]["ap"],df.ap.max())

    def test_metrics_shap_and_bins(self):
        self.assertLess(self.result["max_shap_margin_error"],1e-4)
        table=pd.read_csv(OUT/"ml_calibration.csv")
        hold=self.result["partitions"]["holdout"]
        for d in self.result["metrics"]:
            self.assertEqual(sum(d[k] for k in ["tp","fp","tn","fn"]),hold["n"])
            self.assertEqual(d["tp"]+d["fn"],hold["positives"])
            self.assertAlmostEqual(d["f1"],2*d["tp"]/(2*d["tp"]+d["fp"]+d["fn"]))
            subset=table[table.model.eq(d["model"])]
            self.assertEqual(subset.n.sum(),hold["n"])
            self.assertAlmostEqual(np.average(subset.observed,weights=subset.n),hold["rate"])
