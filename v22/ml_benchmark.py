"""Frozen comparative study. Run once in protocol order. Write aggregates only."""
import hashlib
import itertools
import json

import numpy as np
import pandas as pd
import xgboost as xgb
from scipy.special import expit,logit
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score,brier_score_loss,confusion_matrix,
                             precision_recall_curve,precision_recall_fscore_support,roc_auc_score)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from v22.ml_data import load, partitions, OUT, PROTOCOL


def pipeline(name,param,weighted,y):
    balance = "balanced" if weighted else None
    if name=="Logistic":
        model=LogisticRegression(C=param,class_weight=balance,max_iter=500)
    elif name=="RF":
        model=RandomForestClassifier(n_estimators=100,max_depth=param,min_samples_leaf=10,
                                      class_weight=balance,random_state=22,n_jobs=1)
    elif name=="XGBoost":
        w=(1-y.mean())/y.mean() if weighted else 1.
        model=xgb.XGBClassifier(max_depth=param,n_estimators=100,learning_rate=.05,
                                scale_pos_weight=w,random_state=22,n_jobs=2,tree_method="hist")
    else:
        raise KeyError(name)
    return make_pipeline(SimpleImputer(strategy="median",keep_empty_features=True),StandardScaler(),model)


def tune(name,x,y,folds):
    rows=[]
    params=[.1,1.] if name=="Logistic" else [2,5]
    for scope,param,weighted in itertools.product(["skills","all"],params,[False,True]):
        cols=[c for c in x if scope=="all" or c.startswith("skills_")]
        scores=[]
        for i,j in folds:
            model=pipeline(name,param,weighted,y.loc[i]).fit(x.loc[i,cols],y.loc[i])
            pred=model.predict_proba(x.loc[j,cols])[:,1]
            scores.append((average_precision_score(y.loc[j],pred),roc_auc_score(y.loc[j],pred)))
        ap,auc=np.mean(scores,axis=0)
        rows.append(dict(model=name,scope=scope,param=param,weighted=weighted,ap=ap,auc=auc))
    return sorted(rows,key=lambda r:(-r["ap"],-r["auc"]))


def sigmoid(score,y):
    z=logit(np.clip(score,1e-5,1-1e-5))
    m=LogisticRegression(C=1.,max_iter=500).fit(z.reshape(-1,1),y)
    slope=float(m.coef_[0,0])
    return (slope,float(m.intercept_[0])) if slope>0 else (1.,0.)


def calibrate(score,ab):
    if ab==(1.,0.):return score
    return expit(ab[0]*logit(np.clip(score,1e-5,1-1e-5))+ab[1])


def threshold(y,score):
    p,r,t=precision_recall_curve(y,score)
    return float(t[np.argmax((2*p*r/np.maximum(p+r,1e-12))[:-1])])


def freeze(x,y,dev,cv):
    chosen,search={},[]
    for name in ["Skill coverage","Logistic","RF","XGBoost"]:
        a,b,c = [dev[k] for k in ("fit","calibration","threshold")]
        if name=="Skill coverage":
            specification={"feature":"skills_coverage","missing":0}
            score=lambda z:z.skills_coverage.fillna(0.).to_numpy()
            estimator=None
            cols=["skills_coverage"]
        else:
            trials=tune(name,x,y,cv)
            search.extend(trials)
            specification=trials[0]
            cols=[f for f in x if specification["scope"]=="all" or f.startswith("skills_")]
            estimator=pipeline(name,specification["param"],specification["weighted"],y.loc[a])
            estimator.fit(x.loc[a,cols],y.loc[a])
            score=lambda z,est=estimator,features=cols:est.predict_proba(z[features])[:,1]
        ab=sigmoid(score(x.loc[b]),y.loc[b])
        cut=threshold(y.loc[c],calibrate(score(x.loc[c]),ab))
        chosen[name]=(score,estimator,cols,dict(settings=specification,sigmoid=ab,threshold=cut))
    pd.DataFrame(search).to_csv(OUT/"ml_search.csv",index=False)
    lock={name:row[-1] for name,row in chosen.items()}
    (OUT/"ml_lock.json").write_text(json.dumps(lock,indent=2))
    return chosen


def assess(name,y,raw,ab,cut):
    score=calibrate(raw,ab)
    pred=score>=cut
    p,r,f,_=precision_recall_fscore_support(y,pred,average="binary",zero_division=0)
    tn,fp,fn,tp=confusion_matrix(y,pred,labels=[0,1]).ravel()
    return dict(model=name,roc_auc=roc_auc_score(y,score),pr_auc=average_precision_score(y,score),
                precision=p,recall=r,f1=f,brier=brier_score_loss(y,score),threshold=cut,
                tn=int(tn),fp=int(fp),fn=int(fn),tp=int(tp),raw_brier=brier_score_loss(y,raw),
                probability=float(score.mean()),trapezoid_pr_auc=trapezoid(y,score))


def trapezoid(y,score):
    p,r,_=precision_recall_curve(y,score)
    return float(np.trapezoid(p[::-1],r[::-1]))


def shap(est,x):
    transformed=est[:-1].transform(x)
    booster=est[-1].get_booster()
    dm=xgb.DMatrix(transformed,nthread=2)
    values=booster.predict(dm,pred_contribs=True)
    err=float(np.max(np.abs(values.sum(axis=1)-booster.predict(dm,output_margin=True))))
    if err>1e-4: raise ValueError("TreeSHAP additivity failed")
    table=pd.DataFrame({"feature":x.columns,"mean_abs_shap":np.abs(values[:,:-1]).mean(axis=0)})
    table.sort_values("mean_abs_shap",ascending=False).to_csv(OUT/"ml_shap.csv",index=False)
    return err


def run():
    OUT.mkdir(exist_ok=True,parents=True)
    p,x=load()
    groups,cv=partitions(p)
    b=groups["holdout"]
    dev={k:v for k,v in groups.items() if k!="holdout"}
    pool=dev["fit"].union(dev["calibration"]).union(dev["threshold"])
    chosen=freeze(x.loc[pool],p.loc[pool,"target"],dev,cv)
    # No model choice, calibration or threshold adjustment beyond this point.
    summary={"protocol_sha256":hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
             "partitions":{},"folds":[[len(i),len(j)] for i,j in cv]}
    for k,idx in groups.items():
        d=p.loc[idx]
        summary["partitions"][k]=dict(n=len(d),jobs=d.job_id.nunique(),candidates=d.candidate_id.nunique(),
               positives=int(d.target.sum()),rate=d.target.mean(),skills_missing=x.loc[idx].skills_coverage.isna().mean())
    y=p.loc[b,"target"].to_numpy()
    metrics,curves,errors=[],[],[]
    for name,(score,est,cols,record) in chosen.items():
        raw=score(x.loc[b])
        ab,cut=record["sigmoid"],record["threshold"]
        metrics.append(assess(name,y,raw,ab,cut))
        pred=calibrate(raw,ab)
        for bin_id in np.unique(np.minimum((pred*10).astype(int),9)):
            mask=np.minimum((pred*10).astype(int),9)==bin_id
            curves.append(dict(model=name,predicted=pred[mask].mean(),observed=y[mask].mean(),n=int(mask.sum())))
        for flag in [True,False]:
            mask=x.loc[b].skills_coverage.notna().to_numpy()==flag
            if mask.any():
                errors.append(dict(model=name,skills_available=flag,n=int(mask.sum()),observed=y[mask].mean(),
                                   predicted=pred[mask].mean(),false_positive=int(((pred>=cut)&(y==0)&mask).sum()),
                                   false_negative=int(((pred<cut)&(y==1)&mask).sum())))
        if name=="XGBoost":
            summary["max_shap_margin_error"]=shap(est,x.loc[b,cols])
    summary["metrics"]=metrics
    for filename,items in [("metrics",metrics),("calibration",curves),("errors",errors)]:
        pd.DataFrame(items).to_csv(OUT/f"ml_{filename}.csv",index=False)
    (OUT/"ml_results.json").write_text(json.dumps(summary,indent=2,allow_nan=False))
    print(pd.DataFrame(metrics).round(4).to_string(index=False))


if __name__=="__main__":
    run()
