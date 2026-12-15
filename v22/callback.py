"""Blocked audit of randomized name signals. Aggregate historical effects only."""
from pathlib import Path
import hashlib
import numpy as np
import pandas as pd
import requests
from scipy.stats import norm

ROOT=Path("out/v22")
URL="https://vincentarelbundock.github.io/Rdatasets/csv/openintro/resume.csv"
SHA="57031282a8bc735e1dc6e79bef45496940206d12793d108f6c1087ae8103b3ee"
COLS=['job_ad_id','job_city','received_callback','race']

def load():
    path=ROOT/'callback_pkg.csv'
    if not path.exists():
        r=requests.get(URL,timeout=60)
        r.raise_for_status()
        path.write_bytes(r.content)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=SHA:
        raise ValueError('Recheck changed source')
    return pd.read_csv(path,usecols=COLS)

def contrast(x):
    # Difference in means with an ad-clustered influence function.
    g=x.groupby(['job_ad_id','race']).received_callback.agg(['size','sum']).unstack()
    n=g['size']['black']
    if not n.equals(g['size']['white']) or n.isna().any():
        raise ValueError('Expected balanced within-ad assignment')
    totals=g['sum']
    d=totals['white']-totals['black']
    effect=d.sum()/n.sum()
    se=np.sqrt(len(n)/(len(n)-1)*np.sum((d-effect*n)**2))/n.sum()
    return dict(ads=len(g),resumes=len(x),white_signal=totals.white.sum()/n.sum(),
                black_signal=totals.black.sum()/n.sum(),effect_pp=100*effect,se_pp=100*se,
                low_pp=100*(effect-1.96*se),high_pp=100*(effect+1.96*se),p=2*norm.sf(abs(effect/se)))

def audit(x):
    if x.groupby('job_ad_id').job_city.nunique().max()!=1:
        raise ValueError('Ad spans multiple cities')
    rows={'Pooled':contrast(x),**{k:contrast(v) for k,v in x.groupby('job_city')}}
    df=pd.DataFrame(rows).T
    gap=df.loc['Boston','effect_pp']-df.loc['Chicago','effect_pp']
    se=np.hypot(df.loc['Boston','se_pp'],df.loc['Chicago','se_pp'])
    df.loc['Boston minus Chicago',['effect_pp','se_pp','low_pp','high_pp','p']]=[
        gap,se,gap-1.96*se,gap+1.96*se,2*norm.sf(abs(gap/se))]
    return df.rename_axis('scope').reset_index()

if __name__=='__main__':
    result=audit(load())
    result.to_csv(ROOT/'callback_effects.csv',index=False)
    print(result.to_string(index=False))
