"""Exercise aggregate contracts and actual UI filters on generated data."""
import unittest
import pandas as pd
from pathlib import Path
from tempfile import TemporaryDirectory
from streamlit.testing.v1 import AppTest
from v2.eda import OUT, bridge, models, overview, panels, read_data


class DashboardTests(unittest.TestCase):
    def test_posting_grain(self):
        fixture = pd.DataFrame({"job_id":["x","y"], "skills":["SQL|SQL|R",None]})
        pairs = bridge(fixture)
        self.assertEqual(len(pairs),2)
        self.assertEqual(pairs.job_id.nunique(),1)

    def test_pay_exclusions(self):
        with TemporaryDirectory() as tmp:
            rows = pd.DataFrame(dict(job_id=list("abcdefg"),title="Analyst",pay_low=90000,pay_high=110000,
                                     pay_currency="USD",pay_period="annual",pay_type="base",
                                     ingested_at="2026-06-05T01:11:11Z"))
            for i,(key,x) in enumerate([("pay_currency","CAD"),("pay_period","hourly"),("pay_type","bonus"),
                                        ("pay_low",120000),("pay_low",0),("pay_high",None)]):
                rows.loc[i,key]=x
            rows.to_csv(Path(tmp)/"current.csv",index=False)
            df,_=read_data(Path(tmp))
            self.assertEqual(df.annual_base_mid_usd.dropna().tolist(),[100000.])

    def test_export(self):
        df, ml = read_data()
        jobs = pd.read_csv(OUT/"tableau_jobs.csv")
        skills = pd.read_csv(OUT/"tableau_skills.csv")
        self.assertEqual(len(df),jobs.job_id.nunique())
        self.assertEqual(len(skills),len(bridge(df)))
        self.assertTrue(skills.job_id.isin(jobs.job_id).all())
        charts=panels(df)
        for i in [0,2,3]:
            self.assertEqual(sum(charts[i][2].data[0].x),len(df))
        html=(OUT/"dashboard.html").read_text()
        self.assertIn("plot5",html)
        self.assertNotIn("<script src=",html)
        if len(ml):
            self.assertEqual(models(ml).Slots.sum(),ml.returned.sum())
            self.assertIn("Ranking operations",html)

    def test_filters(self):
        df,_=read_data()
        app = AppTest.from_file(str(Path(__file__).with_name("dashboard.py")),default_timeout=30).run()
        self.assertFalse(app.exception)
        for k, key in enumerate(["category","geo","company_token"]):
            value=df[key].iloc[0]
            df=df[df[key]==value]
            app.multiselect[k].select(value).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.metric[0].value,overview(df)["Postings"])


if __name__=="__main__":
    unittest.main()
