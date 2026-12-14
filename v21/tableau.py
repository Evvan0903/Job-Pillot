"""Single-upload aggregates for the five Tableau sheets. No applicant records."""
from pathlib import Path
import pandas as pd

def build(root=Path('out')):
    j=pd.read_csv(root/'tableau_jobs.csv')
    s=pd.read_csv(root/'tableau_skills.csv')
    assert j.job_id.is_unique and s.job_id.isin(j.job_id).all()
    pay=j[(j.pay_currency=='USD')&(j.pay_period=='annual')&(j.pay_type=='base')].dropna(subset=['annual_base_mid_usd'])
    pieces=[]
    for name,counts in [('Market',j.category.value_counts()),('Skills',s.groupby('skill').job_id.nunique().nlargest(10)),
                        ('Geography',j.geo.value_counts()),('Seniority',j.title_seniority.value_counts())]:
        pieces.extend((name,k,int(n),'Postings') for k,n in counts.items())
    for board,g in pay.groupby('company_token'):
        if len(g)>=5:
            pieces.append(('Salary',f'{board} (n={len(g)})',g.annual_base_mid_usd.median(),'USD median midpoint'))
    df=pd.DataFrame(pieces,columns=['Panel','Label','Value','Unit'])
    assert not df.duplicated(['Panel','Label']).any()
    for k in ['Market','Geography','Seniority']:
        assert df.loc[df.Panel==k,'Value'].sum()==len(j)
    df.to_csv(root/'Tableau21.csv',index=False)

if __name__=='__main__':
    build()
