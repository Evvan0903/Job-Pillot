"""Independent checks on rolling vintages, scoring and purchase denominators."""
import json
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
from v22 import forecast, retention


class ForecastTest(unittest.TestCase):
    def test_series_and_decomposition(self):
        y=forecast.series()
        self.assertEqual(len(y),154)
        trend=pd.read_csv(forecast.OUT/'forecast_components.csv')
        np.testing.assert_allclose(trend.trend+trend.seasonal+trend.residual,y)

    def test_time_isolation(self):
        y=forecast.series()
        with patch.object(forecast,'predict',return_value=np.zeros(4)) as model:
            results=forecast.backtest(y)
        self.assertEqual(len(model.call_args_list),24)
        for args, target in zip(model.call_args_list,results.month):
            history=args.args[0]
            self.assertEqual(history.index[-1]+pd.offsets.MonthBegin(),target)
        self.assertEqual(results.split.to_list(),['validation']*12+['test']*12)

    def test_scoring(self):
        y=forecast.series()
        d=pd.read_csv(forecast.OUT/'forecast.csv')
        np.testing.assert_allclose(d.Naive,y.shift(1).tail(24))
        np.testing.assert_allclose(d['Seasonal naive'],y.shift(12).tail(24))
        scores=pd.read_csv(forecast.OUT/'forecast_metrics.csv')
        for row in scores.itertuples():
            part=d[d.split==row.split]
            err=part[row.model].to_numpy()-part.actual.to_numpy()
            self.assertAlmostEqual(row.mae,sum(abs(err))/12)
            self.assertAlmostEqual(row.rmse,np.linalg.norm(err)/np.sqrt(12))
        best=scores[scores.split=='validation'].nsmallest(1,'mae').model.iloc[0]
        self.assertEqual(json.loads((forecast.OUT/'forecast.json').read_text())['validation_winner'],best)

    def test_cohort_fixtures(self):
        data=pd.DataFrame(dict(CustomerID=[1,1,1,2,1,3,None,4],InvoiceNo=['1','2','3','4','C5','6','7','8'],
                               InvoiceDate=pd.to_datetime(['2011-09-01','2011-09-03','2011-11-03','2011-11-02',
                                                         '2011-10-03','2011-12-01','2011-10-01','2011-11-01']),
                               Quantity=[1]*8,UnitPrice=[1]*7+[0]))
        d,s=retention.analyze(data)
        self.assertEqual(s['customers'],2)
        self.assertEqual(s['by_age'][1],dict(customers=1,active=0,rate=0.))
        self.assertEqual(s['by_age'][2]['active'],1)
        self.assertEqual(len(d),4)

    def test_retention_export(self):
        g=pd.read_csv(retention.OUT/'retention.csv')
        self.assertEqual(len(g),78)
        np.testing.assert_allclose(g.active/g.customers,g.rate)
        self.assertTrue((g[g.month_offset==0].rate==1).all())
        t=g[g.month_offset==1]
        self.assertEqual((t.customers.sum(),t.active.sum()),(3974,940))
        self.assertTrue((pd.PeriodIndex(g.cohort,freq='M')+g.month_offset.to_numpy()<=pd.Period('2011-11')).all())
