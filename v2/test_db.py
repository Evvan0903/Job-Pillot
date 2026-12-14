import unittest,uuid
import pandas as pd
import psycopg
from v2.db import connect,setup,load
from src.clean_jobs import clean_jobs
from src.deduplicate import deduplicate_jobs
from v2.prepare import pay
from streamlit.testing.v1 import AppTest

class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=pd.read_csv('data/greenhouse_jobs.csv')
        cls.mix=pd.concat([cls.a,clean_jobs(cls.a)])
    def setUp(self):
        self.c=connect()
        self.addCleanup(self.c.close)
        self.addCleanup(self.c.rollback)
        setup(self.c,'test_'+uuid.uuid4().hex)
    def test_mixed(self):
        self.assertEqual(self.mix.job_hash.nunique(),848)
        self.assertEqual(len(deduplicate_jobs(self.mix)[0]),424)
        result=load(self.c,self.mix,'archive')
        self.assertEqual((result['duplicates'],result['inserted']),(424,424))
        self.assertEqual(self.c.execute('select count(*),count(distinct board) from jobs').fetchone(),(424,10))
        print('Mixed replay',result)
    def test_repeat(self):
        load(self.c,self.a,'archive')
        self.assertEqual(load(self.c,self.a,'archive')['unchanged'],424)
    def test_update(self):
        a=self.a.head(2).copy()
        load(self.c,a,'archive')
        a.loc[0,'title']='Edited'
        a.loc[0,'skills']='SQL'
        self.assertEqual(load(self.c,a,'archive')['updated'],1)
        self.assertEqual(self.c.execute('select skill from job_skills where job_id=%s',(a.job_id[0],)).fetchall(),[('SQL',)])
    def test_same_title(self):
        a=self.a.head(2).copy()
        a.loc[1,['title','company','location','job_hash']]=a.loc[0,['title','company','location','job_hash']]
        self.assertEqual(len(deduplicate_jobs(a)[0]),2)
        self.assertEqual(load(self.c,a,'archive')['inserted'],2)
    def test_bad_id(self):
        a=self.a.head(2).copy()
        a.loc[0,'job_id']='x'
        self.assertEqual(load(self.c,a,'archive')['rejected'],1)
    def test_rollback(self):
        a=self.a.head(2).copy()
        a['pay_low']=200
        a['pay_high']=100
        with self.assertRaises(psycopg.errors.CheckViolation):load(self.c,a,'archive')
        self.assertEqual(self.c.execute('SELECT count(*) FROM companies').fetchone()[0],0)
    def test_fk(self):
        with self.assertRaises(psycopg.errors.ForeignKeyViolation),self.c.transaction():
            self.c.execute("INSERT INTO job_skills VALUES ('bad','unknown')")
    def test_pay(self):
        text='Annual Base Salary Range: $100,000 — $150,000 USD'
        self.assertEqual(pay(text)[:2],(100000,150000))
        for bad in [text.replace('Annual','Hourly'),text.replace('USD','CAD'),text.replace('Base','Total'),text*2]:
            self.assertIsNone(pay(bad)[0])
    def test_old_app(self):
        at=AppTest.from_file('app.py',default_timeout=60).run()
        at.button(key='workflow-run-match').click().run()
        self.assertFalse(at.exception)
        self.assertGreater(len(at.session_state.ranked_results),0)
        print('Original app returned',len(at.session_state.ranked_results))
    def test_real_replay(self):
        self.c.execute('set search_path to jobpilot')
        curr=pd.read_csv('out/prepared.csv')
        stats=load(self.c,curr,'current')
        print('Current replay',stats)
        self.assertEqual(stats['unchanged'],len(curr))
        self.assertEqual(self.c.execute('select count(*) from market').fetchone()[0],len(curr))
        self.assertEqual(self.c.execute('select count(*) from job_skills s left join jobs j using(job_id) left join skills k using(skill) where j.job_id is null or k.skill is null').fetchone()[0],0)
    def test_sql_pandas(self):
        d=pd.read_csv('out/current.csv')
        t=d[d.category.isin(['Analytics/BI','Data Science'])]
        skills=t.skills.fillna('').str.split('|',regex=False)
        both=skills.map(lambda s:{'Python','SQL'}.issubset(s))
        pairs=pd.read_csv('out/sql/06_pairs.csv')
        row=pairs.query("skill_a=='Python' and skill_b=='SQL'").iloc[0]
        self.assertEqual((int(both.sum()),int((both & t.bay_area).sum())),(row.n,row.bay_area))
        inv=pd.read_csv('out/sql/01_inventory.csv').iloc[0]
        self.assertEqual((len(d),d.company_token.nunique(),d.pay_low.count()),(inv.postings,inv.boards,inv.comparable_pay))
