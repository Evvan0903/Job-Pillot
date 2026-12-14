import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from v21.benchmark import data,split,ranking,KEY
from v21.statistics import boards,estimate

class Sprint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p,cls.x=data()
        cls.a,cls.b,cls.cv=split(cls.p)
        cls.results=json.loads(Path('out/benchmark21.json').read_text())

    def test_target_and_grain(self):
        self.assertEqual((len(self.p),self.p.advanced.sum()),(41308,7163))
        self.assertFalse(self.p.duplicated(KEY).any())
        self.assertEqual(self.x.shape,(41308,12))
        self.assertTrue(((self.x>=0)&(self.x<=1)).all().all())
        self.assertFalse(any('date' in x or '_id' in x or 'stage' in x for x in self.x))

    def test_holdout(self):
        a,b=self.p.loc[self.a],self.p.loc[self.b]
        self.assertLess(a.create_date.max(),b.create_date.min())
        for k in KEY:self.assertFalse(set(a[k]) & set(b[k]))

    def test_cv(self):
        d=self.p.loc[self.a]
        self.assertEqual(len(self.cv),5)
        for a,b in self.cv:
            for k in KEY:self.assertFalse(set(d.iloc[a][k])&set(d.iloc[b][k]))
        np.testing.assert_array_equal(np.sort(np.concatenate([b for a,b in self.cv])),np.arange(len(d)))

    def test_metrics(self):
        for model in ["coverage","logistic","xgboost"]:
            r=self.results[model]
            self.assertEqual(sum(r[k] for k in ['tp','tn','fp','fn']),len(self.b))
            self.assertAlmostEqual(r["precision"],r["tp"]/(r["tp"]+r["fp"]))
            self.assertAlmostEqual(r["recall"],r["tp"]/self.p.loc[self.b].advanced.sum())
            self.assertAlmostEqual(r["f1"],2*r["tp"]/(2*r["tp"]+r["fp"]+r["fn"]))
            self.assertTrue(0<=r["auc"]<=1)
            self.assertEqual(r["mixed_candidates"],314)

    def test_ranking_scope(self):
        r=ranking(np.array([0,1,1,1,0]),np.array([.1,.5,.2,.1,.5]),pd.Series(list('aabbc')))
        self.assertEqual(r,dict(mixed_candidates=1,ndcg10=1.))

    def test_cluster(self):
        g=boards()
        r=estimate(g)
        self.assertEqual((r["boards"],r["n"],r["both"]),(48,326,144))
        self.assertAlmostEqual(r["gap_pp"],700/326)
        rev=estimate(g.rename(columns={'sql':'python','python':'sql'}))
        np.testing.assert_allclose(rev["ci95_pp"],-np.array(r["ci95_pp"])[::-1])
        self.assertEqual(r["sign_flip_p"],rev["sign_flip_p"])
        self.assertEqual(r,json.loads(Path('out/stats21.json').read_text()))

    def test_review(self):
        mini=pd.read_csv('out/review45/ml_pairs.csv')
        self.assertEqual((len(mini),mini.pair_id.nunique()),(45,45))
        self.assertFalse({'model','rank','score','grade'} & set(mini.columns))
        self.assertEqual(len(pd.read_csv('out/ml_pairs.csv')),65)
        with patch.dict(os.environ,JOBPILOT_ML_OUT='out/review45'):
            at=AppTest.from_file('v2/label.py').run()
            self.assertFalse(at.exception)
