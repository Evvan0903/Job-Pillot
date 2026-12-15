"""External Criteo v2.1 noncommercial replication. Read v22/AB.md for assumptions."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import chisquare, norm, fisher_exact
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits

OUT = Path("out/v22")
FILE = OUT / "ab_criteo.csv.gz"
URL = "https://huggingface.co/datasets/criteo/criteo-uplift/resolve/main/criteo-research-uplift-v2.1.csv.gz"
SHA = "2716e1bf0fd157a93b5bf86924d9088419dfbac2022c6cd90030220634f616dc"
COLS = [f"f{i}" for i in range(12)]
TOTAL = 13_979_592
Z = norm.ppf(.975)


def contrast(n0, n1, c0, c1):
    """Assigned-group ITT difference. Rates in fractions and effects in points."""
    if not (0 < c0 < n0 and 0 < c1 < n1):
        raise ValueError("Both arms require converters and nonconverters")
    p0, p1 = c0/n0, c1/n1
    p = (c0+c1)/(n0+n1)
    z = (p1-p0)/np.sqrt(p*(1-p)*(1/n0 + 1/n1))
    se = np.sqrt(p0*(1-p0)/n0 + p1*(1-p1)/n1)
    return dict(n=n0+n1, control_n=n0, treatment_n=n1,
                control_conversions=c0, treatment_conversions=c1,
                control_rate=p0, treatment_rate=p1, ate_pp=100*(p1-p0),
                relative_change=p1/p0-1, z=z, p_value=2*norm.sf(abs(z)),
                se_pp=100*se, ci95_pp=[100*(p1-p0+i*Z*se) for i in [-1,1]])


def power(p0, delta, n0, n1):
    """Normal approximation, two-sided pooled test with unpooled alternative."""
    p1 = p0+delta
    mid = (p0*n0+p1*n1)/(n0+n1)
    cutoff = Z*np.sqrt(mid*(1-mid)*(1/n0+1/n1))
    sd = np.sqrt(p0*(1-p0)/n0+p1*(1-p1)/n1)
    return norm.sf((cutoff-delta)/sd)+norm.cdf((-cutoff-delta)/sd)


def design(n0, n1, p0):
    target=.0002
    mde = brentq(lambda d: power(p0,d,n0,n1)-.8, 0, min(.1,1-p0))
    expected_treated = .85
    srm = chisquare([n0,n1], np.array([1-expected_treated,expected_treated])*(n0+n1))
    return dict(mde_pp=100*mde, power=power(p0,target,n0,n1),
                planning_delta_pp=100*target, srm_expected_treatment=expected_treated,
                srm_stat=srm.statistic, srm_p=srm.pvalue)


def load():
    """Small memory footprint. Rows are ordered, so sample across the full file."""
    with FILE.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=SHA:
            raise ValueError("Official file checksum mismatch")
    n = np.zeros(2,dtype=np.int64)
    hits = np.zeros_like(n)
    sums = np.zeros((2,len(COLS)))
    squares = np.zeros_like(sums)
    rng = np.random.default_rng(2201)
    parts = []
    for rows in pd.read_csv(FILE, chunksize=200000, usecols=COLS+["treatment","conversion"],
                            dtype="float32"):
        if not (rows[["treatment","conversion"]].isin([0,1]).all().all() and
                np.isfinite(rows.to_numpy()).all()):
            raise ValueError("Invalid assignment, outcome or covariate")
        for key, arm in rows.groupby("treatment"):
            i=int(key)
            n[i]+=len(arm)
            hits[i]+=int(arm.conversion.sum())
            X=arm[COLS].to_numpy(dtype=float)
            sums[i]+=X.sum(0)
            squares[i]+=(X**2).sum(0)
        parts.append(rows.loc[rng.random(len(rows)) < .20])
    if n.sum()!=TOTAL:
        raise ValueError("Unexpected release size")
    means=sums/n[:,None]
    var=squares/n[:,None]-means**2
    smd=(means[1]-means[0])/np.sqrt(var.mean(0))
    sample=pd.concat(parts,ignore_index=True).sample(frac=1,random_state=2202)
    return [int(i) for i in (*n,*hits)],dict(zip(COLS,smd)),sample


def subgroup(row):
    """Newcombe difference interval combining Wilson bounds, including sparse arms."""
    def errors(k, n):
        p=k/n
        d=1+Z**2/n
        center=(p+Z**2/(2*n))/d
        radius=Z*np.sqrt(p*(1-p)/n+Z**2/(4*n**2))/d
        return p-center+radius,center+radius-p
    n0,n1=row["control_n"], row["treatment_n"]
    a,b=row["control_conversions"],row["treatment_conversions"]
    l0,u0=errors(a,n0)
    l1,u1=errors(b,n1)
    row["low_pp"]=row["ate_pp"]-100*np.hypot(l1,u0)
    row["high_pp"]=row["ate_pp"]+100*np.hypot(u1,l0)
    row["fisher_p"]=fisher_exact([[a,n0-a],[b,n1-b]]).pvalue
    for key in ["ci95_pp","p_value","z"]:
        row.pop(key)
    return row


def bands(t,y,tau):
    """Rank held-out users by predicted uplift. Break tied predictions by prior shuffle."""
    out=[]
    for k,idx in enumerate(np.array_split(np.argsort(-tau,kind="stable"),5),1):
        mask=t[idx].astype(bool)
        yc,yt = y[idx][~mask],y[idx][mask]
        row=contrast(len(yc),len(yt),int(yc.sum()),int(yt.sum()))
        row=subgroup(row)
        row.update(quintile=k,predicted_pp=float(100*tau[idx].mean()))
        out.append(row)
    diff=out[0]["ate_pp"]-out[-1]["ate_pp"]
    se=np.hypot(out[0]["se_pp"],out[-1]["se_pp"])
    return pd.DataFrame(out),dict(top_minus_bottom_pp=diff,
                                  contrast_ci95_pp=[diff-Z*se,diff+Z*se],
                                  contrast_p=2*norm.sf(abs(diff)/se))


def uplift(sample):
    train, holdout = np.array_split(np.arange(len(sample)),2)
    X=sample[COLS].to_numpy()
    t=sample.treatment.to_numpy(dtype=int)
    y=sample.conversion.to_numpy(dtype=int)
    pred=[]
    with threadpool_limits(limits=3):
        for i in (0,1):
            rows=train[t[train]==i]
            model=HistGradientBoostingClassifier(max_iter=50, max_leaf_nodes=8, min_samples_leaf=500,
                                                 learning_rate=.08, early_stopping=False, random_state=22)
            model.fit(X[rows],y[rows])
            pred.append(model.predict_proba(X[holdout])[:,1])
    frame, gap=bands(t[holdout],y[holdout],pred[1]-pred[0])
    return frame,dict(model_train=len(train),model_holdout=len(holdout),**gap)


def main():
    counts,smd,sample=load()
    result=contrast(*counts)
    result.update(design(counts[0],counts[1],result["control_rate"]))
    result.update(smd=smd,sha256=SHA)
    print(json.dumps(result,indent=2),flush=True)
    frame,gap=uplift(sample)
    result.update(gap)
    frame.to_csv(OUT/"ab_uplift.csv",index=False)
    (OUT/"ab_summary.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print(frame.to_string(index=False),gap)


if __name__=="__main__":
    main()
