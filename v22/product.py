"""Analyze recruiter process records, never equate them with usage sessions."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import silhouette_score,adjusted_rand_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from v2.db import connect

OUT=Path('out/v22')

def read(c,sql):
    cur=c.execute(sql)
    return pd.DataFrame(cur.fetchall(),columns=[x.name for x in cur.description])

def segment(d):
    # Group recurring recruiting activity by opening volume, timing and late activity.
    d=d.loc[d.openings>=2].reset_index(drop=True).copy()
    x=StandardScaler().fit_transform(np.column_stack([np.log(d.openings),np.log1p(d.span_days),
                                                     d.later_processes/d.processes]))
    rows=[]
    labels={}
    with threadpool_limits(1):
        for k in range(1,8):
            model=KMeans(n_clusters=k,random_state=22,n_init=25).fit(x)
            y=model.labels_
            labels[k]=y
            share=np.bincount(y).min()/len(y)
            sil=silhouette_score(x,y) if k>1 else None
            ari=adjusted_rand_score(y,KMeans(n_clusters=k,random_state=107,n_init=10).fit_predict(x))
            rows.append(dict(k=k,inertia=model.inertia_,silhouette=sil,min_share=share,seed_ari=ari))
    scores=pd.DataFrame(rows)
    valid=scores[(scores.k>1)&(scores.min_share>=.05)]
    if valid.empty: raise ValueError("No supported segment size")
    k=int(valid.loc[valid.silhouette.idxmax(),'k'])
    d['segment']=labels[k]+1
    d["late_share"]=d.later_processes/d.processes
    d["repeat"]=(d.processes>d.openings).astype(float)
    summary=d.groupby('segment').agg(candidates=('candidate','size'),mean_openings=('openings','mean'),
          median_span_days=('span_days','median'),mean_active_days=('active_days','mean'),
          mean_late_share=("late_share","mean"),repeat_share=('repeat','mean')).reset_index()
    pca=PCA(n_components=2)
    points=pd.DataFrame(pca.fit_transform(x),columns=['pc1','pc2']).round(1)
    points['segment']=d.segment
    bins=points.groupby(['pc1','pc2','segment']).size().rename('n').reset_index()
    # Suppress small bins and omit identifiers from exports.
    bins[bins.n>=5].to_csv(OUT/'pca.csv',index=False)
    summary.to_csv(OUT/'segments.csv',index=False)
    scores.to_csv(OUT/'elbow.csv',index=False)
    return dict(k=k,n=len(d),silhouette=float(scores.loc[k-1,'silhouette']),
                pca_variance=float(pca.explained_variance_ratio_.sum()))

def run():
    with connect() as c:
        c.execute('set search_path to jp22')
        f=read(c,'select * from mart_funnel order by step')
        cohorts=read(c,'select * from mart_cohort order by month_start')
        d=read(c,'select * from mart_activity order by candidate')
        q=read(c,"""select count(interview_days) as timed,
             percentile_cont(0.5) within group(order by interview_days) as median_days,
             percentile_cont(0.9) within group(order by interview_days) as p90_days,
             count(*) filter(where interview is not null and sent is null) as missing_sent,
             count(*) filter(where accepted is not null and interview is null) as missing_interview,
             count(*) filter(where applied is null and shortlisted is null and qualified is null) as late_entry,
             count(*) filter(where interview_days=0) as same_day from fct_process""").to_dict('records')[0]
    f.to_csv(OUT/'funnel.csv',index=False)
    cohorts.to_csv(OUT/'cohort.csv',index=False)
    q.update(segment(d))
    q.update(eligible=len(d),activity_30_89=int((d.later_processes>0).sum()),
             months=len(cohorts),cohort_processes=int(cohorts.processes.sum()),
             interviews_30=int(cohorts.early_interviews.sum()))
    (OUT/'product.json').write_text(json.dumps(q,indent=2))
    print(f.to_string(index=False),q)
if __name__=='__main__':run()
