"""Synthetic arithmetic checks, independent of production judgments."""
import unittest
import numpy as np
import pandas as pd
from v2.ml import power_n
from v2.ml_eval import measures, evaluate, paired_inference


class PilotTest(unittest.TestCase):
    def test_short_list(self):
        m = measures([1,2],[1,2,0])
        self.assertEqual(m["mrr_at_10"], .5)
        self.assertEqual(m["precision_at_10"], .1)
        self.assertAlmostEqual(m["pooled_ndcg_at_10"], (1+3/np.log2(3))/(3+1/np.log2(3)))

    def test_no_ideal(self):
        self.assertTrue(np.isnan(measures([], [0])["pooled_ndcg_at_10"]))

    def test_incomplete(self):
        pairs = pd.DataFrame(dict(profile=["q"],job_id=["j"],pair_id=["a"]))
        labels = pd.DataFrame(dict(pair_id=["b"],grade=[2]))
        ranks = pd.DataFrame(dict(profile=["q"],job_id=["j"],rank=[1],model=["Rules"]))
        with self.assertRaises(ValueError):
            evaluate(pairs, labels, ranks)
        labels["pair_id"] = "a"
        self.assertEqual(evaluate(pairs,labels,ranks).iloc[0].pooled_ndcg_at_10,1.)

    def test_duplicated_profiles(self):
        with self.assertRaises(ValueError):
            paired_inference(pd.Series([0,1],index=["a","a"]))

    def test_null(self):
        out = paired_inference(pd.Series(np.zeros(12)))
        self.assertEqual(out["permutation_p"],1.)
        self.assertEqual(out["ci95"],[0.,0.])

    def test_power(self):
        self.assertEqual(power_n(),3841)

    def test_synthetic_classifier_plumbing_only(self):
        from v2.ml_supervised import COLUMNS, fit_pilot
        rng = np.random.default_rng(2)
        # Synthetic random inputs and alternating labels only exercise API contracts.
        pairs = pd.DataFrame([dict(profile=f"p{i}",candidate=f"cv{i}", job_id=f"j{i}-{n}",
                            pair_id=f"{i}-{n}", description=f"desc{i}-{n}",company="Co",
                            title=f"role{i}-{n}") for i in range(25) for n in range(4)])
        labels = pairs[["pair_id"]].assign(grade=[0,2]*50, reason="Synthetic")
        features = pairs[["profile","job_id"]].assign(excluded="")
        features[COLUMNS] = rng.random((len(pairs),len(COLUMNS)))
        scores,errors = fit_pilot(pairs,labels,features)
        self.assertEqual(scores["rows"],[60,20,20])
        train,valid,test = map(set,scores["groups"])
        self.assertFalse((train & valid) | (train & test) | (valid & test))
        with self.assertRaises(ValueError):
            fit_pilot(pairs.head(16),labels,features)


class CurrentRunTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from pathlib import Path
        if not Path("out/ml.csv").exists():
            raise unittest.SkipTest("Generate current snapshot with python -m v2.ml first")
        cls.metrics = pd.read_csv("out/ml.csv")
        cls.features = pd.read_csv("out/ml_features.csv")
        cls.ranks = pd.read_csv("out/ml_rankings.csv")
        cls.pairs = pd.read_csv("out/ml_pairs.csv")

    def test_consistent_eligibility(self):
        from v2.ml import MODELS
        self.assertEqual(set(self.metrics.model), set(MODELS))
        self.assertFalse(self.features.duplicated(["profile","job_id"]).any())
        self.assertFalse(self.metrics.duplicated(["profile","model"]).any())
        for profile, slots in self.metrics.groupby("profile"):
            eligible = self.features[(self.features.profile==profile) & self.features.excluded.isna()]
            self.assertEqual(len(slots),len(MODELS))
            for row in slots.itertuples():
                r = self.ranks[(self.ranks.profile==profile)&(self.ranks.model==row.model)]
                self.assertEqual(row.returned,min(10,len(eligible)))
                self.assertEqual(row.returned,r.job_id.nunique())
                self.assertEqual(r["rank"].tolist(), list(range(1,row.returned+1)))
                self.assertTrue(r.job_id.isin(eligible.job_id).all())

    def test_blinded_pool(self):
        key = ["profile","job_id"]
        self.assertFalse(self.pairs.duplicated(key).any())
        self.assertTrue(self.pairs.pair_id.is_unique)
        self.assertTrue({"score","rank","grade","model","excluded"}.isdisjoint(self.pairs))
        self.assertEqual(len(self.ranks.merge(self.pairs,on=key)),len(self.ranks))

class DepthTest(unittest.TestCase):
    def test_first_stage_and_retention(self):
        d=pd.read_csv('out/depth.csv',dtype={'depth':str}).set_index(['profile','depth'])
        m=pd.read_csv('out/ml.csv').query("model=='Hybrid'")
        for r in m.itertuples():
            first=d.loc[(r.profile,'100')]
            fill=d.loc[(r.profile,'backfill')]
            self.assertEqual((first.filled,first.eligible),(r.returned,r.eligible))
            self.assertEqual(fill.original_retained,r.returned)
            self.assertEqual(fill.filled,min(10,fill.eligible))
