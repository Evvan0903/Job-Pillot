"""External pairs only. All dates are half-open apart from the 90-day outcome horizon."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from v21.benchmark import ROOT, KEY, STAGES, data, split

PROTOCOL = Path(__file__).with_name("ml_protocol.json")
PLAN = json.loads(PROTOCOL.read_text())
OUT = Path("out/v22")
ANCHOR = ["spontaneous_application_date", "shortlist_date", "qualification_date"]


def outcomes(events):
    dates = events[ANCHOR + STAGES].apply(pd.to_datetime)
    keys = [events[c] for c in KEY]
    start = dates[ANCHOR].min(axis=1).groupby(keys).min()
    first = dates[STAGES].min(axis=1).groupby(keys).min()
    lag = (first - start).dt.days
    return pd.DataFrame({"anchor": start, "target": lag.between(0, 90).astype(int),
                         "eligible": start.notna() & ~lag.lt(0)}).reset_index()


def purge(p, earlier, later):
    return earlier[~np.logical_or.reduce([p.loc[earlier,k].isin(p.loc[later,k]) for k in KEY])]


def partitions(p):
    groups = {}
    excluded = pd.Index([],dtype=int)
    for section in ["holdout", "threshold", "calibration", "fit"]:
        start,end = PLAN[section]
        use = p.unused if section == "holdout" else p.development
        idx = p.index[use & p.eligible & p.anchor.ge(start) & p.anchor.lt(end)]
        groups[section] = purge(p, idx, excluded)
        excluded = excluded.union(groups[section])
    folds=[]
    fit=groups["fit"]
    for start,end in PLAN["rolling_windows"]:
        anchor=p.loc[fit,"anchor"]
        valid=fit[anchor.ge(start) & anchor.lt(end)]
        train=fit[(anchor+pd.Timedelta(days=90)).lt(start)]
        folds.append((purge(p,train,valid),valid))
    return groups, folds


def load():
    p,x = data()
    train,test,_ = split(p)
    p["development"] = p.index.isin(train)
    p["unused"] = ~p.index.isin(train.union(test))
    h=pd.read_csv(ROOT/"history.csv",usecols=KEY+ANCHOR+STAGES)
    joined=p.drop(columns="advanced").merge(outcomes(h),on=KEY,how="left",validate="one_to_one")
    if not p[KEY].equals(joined[KEY]):
        raise ValueError("Changed pair ordering")
    features = x.filter(regex="_(coverage|jaccard)$").copy()
    for col in features:
        field = col.rsplit("_",1)[0]
        features.loc[x[field+"_available"].eq(0),col] = np.nan
    return joined, features
