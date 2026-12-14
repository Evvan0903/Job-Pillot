"""Optional pooled-pair classifier. Do not use with the four demo profiles."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_recall_fscore_support, roc_auc_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from v2.ml import KEY

COLUMNS = ["tfidf","skill_overlap","title_fit","location_fit","seniority_fit","experience_gap"]


def fit_pilot(pairs, labels, features):
    frame = pairs.merge(labels, on="pair_id", how="left", validate="one_to_one")
    if not frame.grade.isin([0,1,2]).all():
        raise ValueError("Only complete independently reviewed pools can be used")
    if frame.profile.nunique() < 20:
        raise ValueError("Need >=20 independently authored profiles for this exploratory split")
    frame = frame.merge(features, on=KEY, how="inner", validate="one_to_one")
    frame = frame[frame.excluded.fillna("").eq("")].copy()
    if frame.profile.nunique() < 20:
        raise ValueError("Need >=20 profiles after feature and eligibility checks")
    frame["target"] = frame.grade.eq(2).astype(int)
    frame["text_key"] = frame.description.fillna("").str.lower().str.replace(r"\W+", "", regex=True)
    frame["role_key"] = (frame.company+" "+frame.title).str.lower().str.replace(r"\W+", "", regex=True)
    if frame.text_key.eq("").any():
        raise ValueError("Descriptions required for duplicate screening")
    def split(df, fraction):
        splitter = GroupShuffleSplit(n_splits=1, test_size=fraction, random_state=123)
        a,b = next(splitter.split(df, groups=df.profile))
        return df.iloc[a],df.iloc[b]
    def purge(df, other):
        for key in ["job_id","text_key","role_key","candidate"]:
            df = df[~df[key].isin(other[key])]
        return df
    dev,test = split(frame, .2)
    train,valid = split(dev, .25)
    train,valid = purge(train, pd.concat([valid,test])),purge(valid,test)
    for part in [train,valid,test]:
        if part.target.nunique() < 2:
            raise ValueError("Each disjoint partition must contain both target classes")
    model = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
                          StandardScaler(), LogisticRegression(max_iter=1000))
    model.fit(train[COLUMNS], train.target)
    def metrics(part):
        prob = model.predict_proba(part[COLUMNS])[:,1]
        pr,rc,f1,_ = precision_recall_fscore_support(part.target, prob>=.5, average="binary",
                                                      zero_division=0)
        return dict(precision=float(pr), recall=float(rc), f1=float(f1),
                    roc_auc=float(roc_auc_score(part.target,prob)))
    scores = dict(validation=metrics(valid), test=metrics(test),
                  standardized_coefficients=dict(zip(COLUMNS,model[-1].coef_[0].tolist())),
                  before_purge=len(frame), rows=[len(x) for x in (train,valid,test)],
                  groups=[sorted(x.profile.unique().tolist()) for x in (train,valid,test)])
    errors = test[KEY+["grade","reason"]].assign(probability=model.predict_proba(test[COLUMNS])[:,1])
    return scores,errors[errors.probability.ge(.5)!=errors.grade.eq(2)]


if __name__ == "__main__":
    root = Path("out")
    if not (root/"ml_human.csv").exists():
        raise SystemExit("No independent labels. Supervised training disabled.")
    scores, errors = fit_pilot(*(pd.read_csv(root/f"ml_{x}.csv") for x in ("pairs","human","features")))
    (root/"ml_logistic.json").write_text(json.dumps(scores,indent=2))
    errors.to_csv(root/"ml_errors.csv",index=False)
