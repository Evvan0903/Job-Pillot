import json,os,unittest
import pandas as pd
import numpy as np
from streamlit.testing.v1 import AppTest
from v22.views import OUT,SECTIONS,read
from v22.callback import load,audit

class Integration(unittest.TestCase):
    def test_funnel(self):
        f=read('funnel')
        h=pd.read_csv(OUT.parent/'jth/history.csv')
        path=np.ones(len(h),bool)
        for i,col in enumerate([0,4,5,6,7,11,12]):
            path &= h.iloc[:,col].notna().to_numpy()
            self.assertEqual(f.reached[i],path.sum())
            self.assertEqual(f.recorded[i],h.iloc[:,col].notna().sum())
        np.testing.assert_array_equal(f.apparent_loss.iloc[1:],-np.diff(f.reached))
        self.assertEqual(int(read('cohort').early_interviews.sum()),2625)
    def test_segmentation(self):
        s=read('segments')
        self.assertEqual(s.candidates.sum(),3381)
        self.assertGreater(s.candidates.min()/3381,.05)
        self.assertTrue((read('pca').n>=5).all())
        e=read('elbow')
        self.assertTrue(e.inertia.is_monotonic_decreasing)
        self.assertEqual(e.loc[e.silhouette.idxmax(),'k'],len(s))
    def test_callback(self):
        x=load()
        r=audit(x)
        self.assertEqual((len(x),x.job_ad_id.nunique()),(4870,1323))
        self.assertAlmostEqual(r.effect_pp[0],100*(x[x.race=='white'].received_callback.mean()-x[x.race=='black'].received_callback.mean()))
        self.assertAlmostEqual(r.effect_pp[3],r.effect_pp[1]-r.effect_pp[2])
        with self.assertRaises(ValueError):audit(x.iloc[1:])
    def test_warehouse(self):
        for run in ['first','replay']:
            rows=json.loads((OUT/f'dbt_{run}.json').read_text())['results']
            self.assertEqual(sum(r['status']=='pass' for r in rows),19)
            self.assertEqual(sum(r['status']=='success' for r in rows),9)
            if run=='replay':
                self.assertEqual(next(r['message'] for r in rows if r['unique_id'].endswith('.fct_process')),'INSERT 0 0')
    def test_handoffs(self):
        m=read('market_cloud')
        self.assertEqual((m.postings.sum(),m.pay_count.sum()),(10282,942))
        self.assertEqual(read('Tableau22_local').Panel.nunique(),9)
        self.assertFalse({'candidate','trace','job_id','candidate_id'} & set(read('Tableau22_local')))
    def test_sections(self):
        app=AppTest.from_file('v2/dashboard.py',default_timeout=40).run()
        self.assertFalse(app.exception)
        for section in SECTIONS:
            app.selectbox[0].select(section).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.title[0].value,section)
            self.assertEqual(len(app.get('plotly_chart')),2)
        html=(OUT/'Research.html').read_text()
        self.assertTrue(all(f'id="chart{i}_{j}"' in html for i in range(7) for j in range(2)))
