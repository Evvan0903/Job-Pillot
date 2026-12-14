"""Prepare the minimal unique pool for judging the three original top lists."""
from pathlib import Path
import pandas as pd
from v2.ml_eval import evaluate

def prepare(root=Path('out')):
    pairs=pd.read_csv(root/'ml_pairs.csv',keep_default_na=False)
    ranks=pd.read_csv(root/'ml_rankings.csv')
    keys=['profile','job_id']
    pool=ranks[keys].drop_duplicates()
    subset=pairs.merge(pool,on=keys,validate='one_to_one')
    if len(subset)!=len(pool) or not subset.pair_id.is_unique:
        raise ValueError('Review pool mismatch')
    folder=root/'review45'
    folder.mkdir(exist_ok=True)
    dest=folder/'ml_pairs.csv'
    if dest.exists() and pd.read_csv(dest).pair_id.tolist()!=subset.pair_id.tolist():
        raise ValueError('Archive previous queue first')
    subset.to_csv(dest,index=False)
    print(len(pairs),len(subset))
    human=folder/'ml_human.csv'
    if human.exists() and len(pd.read_csv(human))==len(subset):
        metrics=evaluate(subset,pd.read_csv(human),ranks)
        metrics.to_csv(folder/'pilot.csv',index=False)
        print(metrics)
if __name__=='__main__':
    prepare()
