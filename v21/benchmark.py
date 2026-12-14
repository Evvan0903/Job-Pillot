"""External JTH noncommercial retrospective benchmark. No individual results exported."""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (confusion_matrix, f1_score, ndcg_score,
                             precision_recall_fscore_support, precision_recall_curve, roc_auc_score)
from sklearn.model_selection import GridSearchCV, GroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

ROOT = Path("out/jth")
FIELDS = ["skills", "job_category", "expertise_area", "contract_type"]
KEY = ["candidate_id","job_id"]
STAGES = ["resume_sent_to_company_date", "1st_interview_date", "2nd_interview_date",
          "3rd_interview_date", "4th_interview_date", "job_offer_proposed_date",
          "job_offer_accepted_date"]


def tokens(text):
    return {x.strip().lower() for x in text.split(";") if x.strip() and "_rare_" not in x.lower()}


def data(root=ROOT):
    meta=json.loads((root/"meta.json").read_text())
    for f in meta["files"]:
        if f["key"].endswith(".csv"):
            if "md5:"+hashlib.md5((root/f["key"]).read_bytes()).hexdigest()!=f["checksum"]:
                raise ValueError("Source checksum mismatch")
    h=pd.read_csv(root/"history.csv",usecols=KEY+STAGES)
    h["advanced"]=h[STAGES].notna().any(axis=1).astype(int)
    pairs=h.groupby(KEY,as_index=False).advanced.max()
    for name,key in [("candidates","candidate_id"),("jobs","job_id")]:
        cols=[key]+FIELDS+(["create_date"] if name=="jobs" else [])
        df=pd.read_csv(root/(name+".csv"),usecols=cols,keep_default_na=False)
        pairs=pairs.merge(df,on=key,validate="many_to_one",suffixes=("_c","_j"),how="left")
    if pairs.isna().any().any():
        raise ValueError("Missing source join")
    features={}
    for k in FIELDS:
        a=pairs[k+"_c"].map(tokens)
        b=pairs[k+"_j"].map(tokens)
        shared=np.array([len(x&y) for x,y in zip(a,b)])
        nc,nj=a.map(len).to_numpy(),b.map(len).to_numpy()
        features[k+"_coverage"]=shared/np.maximum(nj,1)
        features[k+"_jaccard"]=shared/np.maximum(nc+nj-shared,1)
        features[k+"_available"]=((nc>0)&(nj>0)).astype(int)
    return pairs[KEY+["create_date","advanced"]],pd.DataFrame(features)


def split(pairs):
    cut=pairs.drop_duplicates("job_id").create_date.sort_values().iloc[int(.8*pairs.job_id.nunique())]
    test=pairs.index[pairs.create_date>=cut]
    train=pairs.index[(pairs.create_date<cut)&~pairs.candidate_id.isin(pairs.loc[test,"candidate_id"])]
    dev=pairs.loc[train].reset_index(drop=True)
    cv=[]
    for a,b in GroupKFold(5).split(dev,groups=dev.job_id):
        a=a[~dev.candidate_id.iloc[a].isin(dev.candidate_id.iloc[b]).to_numpy()]
        cv.append((a,b))
    return train,test,cv


def ranking(y,s,groups):
    vals=[]
    for idx in groups.groupby(groups).indices.values():
        if len(idx)>1 and len(np.unique(y[idx]))==2:
            vals.append(ndcg_score(y[idx][None,:],s[idx][None,:],k=10))
    return dict(mixed_candidates=len(vals),ndcg10=float(np.mean(vals)) if vals else None)


def evaluate(y,s,threshold,groups):
    pred=s>=threshold
    p,r,f,_=precision_recall_fscore_support(y,pred,average="binary",zero_division=0)
    tn,fp,fn,tp=confusion_matrix(y,pred).ravel()
    return dict(precision=p,recall=r,f1=f,auc=roc_auc_score(y,s),threshold=float(threshold),
                tn=int(tn),fp=int(fp),fn=int(fn),tp=int(tp),**ranking(y,s,groups))


def train():
    pairs,X=data()
    a,b,cv=split(pairs)
    dev,test=X.loc[a],X.loc[b]
    y=pairs.advanced.to_numpy()
    def counts(idx):
        g=pairs.loc[idx]
        return dict(pairs=len(g),candidates=g.candidate_id.nunique(),jobs=g.job_id.nunique(),
                    positive=int(g.advanced.sum()),first=g.create_date.min(),last=g.create_date.max())
    out=dict(total=counts(pairs.index),train=counts(a),test=counts(b),purged=len(X)-len(a)-len(b),
             features=len(X.columns),cv_sizes=[[len(i),len(j)] for i,j in cv])
    out["diagnostics"]={}
    for label,idx in [("train",a),("test",b)]:
        out["diagnostics"][label]={}
        for column in X.columns:
            if column.endswith("_available"):
                rates=pairs.loc[idx].groupby(X.loc[idx,column]).advanced.agg(["size","mean"])
                out["diagnostics"][label][column]=rates.to_dict("index")
    groups=pairs.loc[b,"candidate_id"]
    mixed=pairs.loc[b].groupby("candidate_id").advanced.agg(["size","nunique"])
    out["median_mixed_size"]=float(mixed.loc[mixed["nunique"]==2,"size"].median())
    out["coverage"]=evaluate(y[b],test.skills_coverage.to_numpy(),.5,groups)
    models={
        "logistic":(make_pipeline(StandardScaler(),LogisticRegression(max_iter=500)),
                    {"logisticregression__C":[.01,.1,1,10]}),
        "xgboost":(XGBClassifier(n_jobs=2,random_state=42,tree_method="hist",learning_rate=.08),
                    {"max_depth":[2,4],"n_estimators":[60,150]})}
    for name,(model,grid) in models.items():
        search=GridSearchCV(model,grid,cv=cv,scoring="roc_auc",error_score="raise").fit(dev,y[a])
        best=search.best_estimator_
        oof=cross_val_predict(best,dev,y[a],cv=cv,method="predict_proba")[:,1]
        p,r,t=precision_recall_curve(y[a],oof)
        threshold=t[np.argmax((2*p*r/np.maximum(p+r,1e-12))[:-1])]
        s=best.predict_proba(test)[:,1]
        importance=permutation_importance(best,test,y[b],n_repeats=5,random_state=42,scoring="roc_auc")
        out[name]=dict(params=search.best_params_,cv_auc=search.best_score_,
                       importance=dict(sorted(zip(test.columns,importance.importances_mean),key=lambda x:-x[1])),
                       **evaluate(y[b],s,threshold,groups))
        for flag in (0,1):
            mask=test.skills_available.to_numpy()==flag
            out[name]["skills_available_"+str(flag)]=dict(n=int(mask.sum()),
                f1=f1_score(y[b][mask],s[mask]>=threshold),positive_rate=float(y[b][mask].mean()))
    return out


if __name__=="__main__":
    path=Path("out/benchmark21.json")
    path.write_text(json.dumps(train(),indent=2,allow_nan=False))
    print(path.read_text())
