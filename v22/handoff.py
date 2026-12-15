"""Create aggregate panel inputs for a private local workbook and a market-only cloud demo."""
from pathlib import Path
import pandas as pd
from v22.views import OUT,read

def export():
    j=pd.read_csv(OUT.parent/'tableau_jobs.csv')
    s=pd.read_csv(OUT.parent/'tableau_skills.csv')
    base=pd.read_csv(OUT.parent/'Tableau21.csv')
    assert len(j)==j.job_id.nunique() and len(s)==len(s.drop_duplicates())
    panels=[]
    def add(panel,label,value,unit,source,denominator=None):
        panels.append([panel,label,value,unit,source,denominator])
    for label,v in [('Postings',len(j)),('Employer boards',j.company_token.nunique()),
                    ('Skill links',len(s)),('Annual USD ranges',j.annual_base_mid_usd.count())]:
        add('Overview',label,v,'Count','Greenhouse')
    for r in base.itertuples():
        add(r.Panel,r.Label,r.Value,r.Unit,'Greenhouse',len(j) if r.Unit=='Postings' else None)
    for r in read('funnel').itertuples():
        add('Funnel',f'{r.step} · {r.label}',r.reached,'Strict process count','JTH',r.prior_n)
    for r in read('segments').itertuples():
        add('Segments',f'{r.segment} · {r.mean_openings:.1f} openings / {r.median_span_days:.0f} days',r.candidates,'Candidates','JTH',3381)
    for r in read('ml_metrics').itertuples():
        add('Models',r.model,r.pr_auc,'Average precision','JTH')
    pd.DataFrame(panels,columns=['Panel','Label','Value','Unit','Source','Denominator']).to_csv(OUT/'Tableau22_local.csv',index=False)
    j.groupby(['category','geo'],as_index=False).agg(postings=('job_id','size'),pay_count=('annual_base_mid_usd','count')).to_csv(OUT/'market_cloud.csv',index=False)
if __name__=='__main__':export()
