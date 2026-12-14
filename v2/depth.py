"""Controlled offline depth comparison. No labels or inferred user effects."""
import pandas as pd
import numpy as np
from src.embeddings import EmbeddingIndex
from src.evaluation import PERSONAS
from src.ranking import hard_filter_reason, rank_jobs
from src.skill_extractor import profile_to_text

def compare(jobs):
    jobs=jobs.sort_values('job_id').reset_index(drop=True).copy()
    jobs[['salary_min','salary_max']]=np.nan
    index=EmbeddingIndex(False).fit(jobs)
    rows=[]
    for name,p in PERSONAS.items():
        pool=index.search(profile_to_text(p),top_k=300)
        base=set()
        for depth in (100,300):
            cand=pool.iloc[:depth]
            eligible=sum(hard_filter_reason(row,p) is None for _,row in cand.iterrows())
            top=rank_jobs(cand,p,top_n=10)
            ids=set(top.get('job_id',[]))
            if depth==100:
                base=ids
                initial=top.copy()
            rows.append([name,depth,eligible,len(ids),len(ids & base),
                         float(top.similarity_score.mean()) if ids else None])
        # Freeze the original positions. Fill only vacancies with newly retrieved jobs.
        extra=rank_jobs(pool.iloc[100:],p,top_n=10)
        filled=pd.concat([initial,extra],ignore_index=True).head(10)
        final=set(filled.get('job_id',[]))
        rows.append([name,'backfill',eligible,len(final),len(final & base),
                     float(filled.similarity_score.mean()) if final else None])
    return pd.DataFrame(rows,columns=['profile','depth','eligible','filled','original_retained','mean_cosine'])
if __name__=='__main__':
    df=compare(pd.read_csv('out/current.csv'))
    print(df.to_string(index=False))
    df.to_csv('out/depth.csv',index=False)
