"""Independent checks for Criteo user-level randomized benchmark calculations."""
import json
import unittest

import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency

from v22.ab import OUT, TOTAL, COLS, contrast, design, power, bands


class ABTest(unittest.TestCase):
    def test_contrast_and_sign(self):
        a=contrast(1100,900,75,92)
        b=contrast(900,1100,92,75)
        self.assertAlmostEqual(a['ate_pp'],-b['ate_pp'])
        self.assertAlmostEqual(a['p_value'],chi2_contingency([[75,1025],[92,808]],correction=False).pvalue)
        np.testing.assert_allclose(a['ci95_pp'],-np.array(b['ci95_pp'][::-1]))
        with self.assertRaises(ValueError):
            contrast(100,110,4,120)

    def test_power_and_ratio(self):
        d=design(15000,85000,.002)
        self.assertAlmostEqual(d['srm_p'],1,places=9)
        self.assertAlmostEqual(power(.002,d['mde_pp']/100,15000,85000),.80)
        self.assertAlmostEqual(power(.002,0,15000,85000),.05)
        self.assertGreater(d['mde_pp'],design(150000,850000,.002)['mde_pp'])

    def test_banding_order(self):
        t=np.tile([1,0,1,0],5)
        y=np.tile([1,1,0,0],5)
        tau=np.arange(len(y),dtype=float)
        df,contrast_result=bands(t,y,tau)
        self.assertTrue(df.predicted_pp.is_monotonic_decreasing)
        self.assertEqual(contrast_result['contrast_p'],1)
        self.assertEqual(df.n.sum(),len(y))

    def test_source_reconciliation(self):
        s=json.loads((OUT/'ab_summary.json').read_text())
        df=pd.read_csv(OUT/'ab_uplift.csv')
        self.assertEqual(s['n'],TOTAL)
        self.assertEqual(s['n'],s['control_n']+s['treatment_n'])
        self.assertEqual(s['model_holdout'],df.n.sum())
        self.assertEqual(set(s['smd']),set(COLS))
        self.assertEqual(len(df),5)
        self.assertTrue((df.n==df.control_n+df.treatment_n).all())
        np.testing.assert_allclose(df.ate_pp,100*(df.treatment_conversions/df.treatment_n-
                                                 df.control_conversions/df.control_n))
        self.assertAlmostEqual(s['top_minus_bottom_pp'],df.ate_pp.iloc[0]-df.ate_pp.iloc[-1])
