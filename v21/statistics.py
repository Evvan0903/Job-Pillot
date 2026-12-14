"""Paired board bootstrap for the posting-weighted SQL minus Python mention gap."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

def boards(root=Path("out")):
    jobs=pd.read_csv(root/"tableau_jobs.csv")
    skills=pd.read_csv(root/"tableau_skills.csv")
    if not jobs.job_id.is_unique or skills.duplicated(["job_id","skill"]).any():
        raise ValueError("Bad grain")
    target=jobs[jobs.category.isin(["Analytics/BI","Data Science"])].copy()
    for skill in ["SQL","Python"]:
        target[skill]=target.job_id.isin(skills.loc[skills.skill==skill,"job_id"])
    target["both"]=target.SQL & target.Python
    return target.groupby("company_token").agg(n=("job_id","size"),sql=("SQL","sum"),
                                               python=("Python","sum"),both=("both","sum"))

def estimate(g):
    rng=np.random.default_rng(21)
    diff=(g.sql-g.python).to_numpy()
    n=g.n.to_numpy()
    draws=rng.integers(0,len(g),size=(10000,len(g)))
    gap=100*diff.sum()/n.sum()
    boot=100*diff[draws].sum(axis=1)/n[draws].sum(axis=1)
    null=(rng.choice([-1,1],size=draws.shape)@diff)*100/n.sum()
    loo=100*(diff.sum()-diff)/(n.sum()-n)
    return dict(boards=len(g),**{k:int(v) for k,v in g.sum().items()},gap_pp=gap,
                ci95_pp=np.quantile(boot,[.025,.975]).tolist(),
                sign_flip_p=(1+int((abs(null)>=abs(gap)).sum()))/10001,
                equal_board_gap_pp=100*(diff/n).mean(),loo_pp=[loo.min(),loo.max()],
                ties=int((diff==0).sum()),sql_ahead=int((diff>0).sum()),python_ahead=int((diff<0).sum()))
if __name__=="__main__":
    result=estimate(boards())
    Path("out/stats21.json").write_text(json.dumps(result,indent=2))
    print(result)
