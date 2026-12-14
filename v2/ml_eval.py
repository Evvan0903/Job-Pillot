"""Evaluate only completed independent reviews. Never substitute model labels."""
from pathlib import Path
import numpy as np
import pandas as pd
from v2.ml import MODELS, KEY


def measures(top, pool):
    """A positive is grade 2. Missing slots contribute zero."""
    gains = np.asarray(top, dtype=float)
    def dcg(v):
        return float(np.sum((2**v-1) / np.log2(np.arange(len(v))+2)))
    ideal = dcg(np.sort(pool)[::-1][:10])
    pos = np.flatnonzero(gains == 2)
    return dict(precision_at_10=len(pos)/10,
                pooled_ndcg_at_10=dcg(gains)/ideal if ideal else np.nan,
                mrr_at_10=1/(1+int(pos[0])) if len(pos) else 0.)


def evaluate(pairs, labels, ranks):
    if pairs.duplicated(KEY).any() or ranks.duplicated(["model",*KEY]).any():
        raise ValueError("Duplicate candidate-job pairs")
    judged = pairs.merge(labels, on="pair_id", how="left", validate="one_to_one")
    if not judged.grade.isin([0,1,2]).all():
        raise ValueError("Finish all blinded human judgments before evaluation")
    result = []
    for name, group in judged.groupby("profile"):
        for model in MODELS:
            top = ranks[(ranks.profile == name) & (ranks.model == model)].sort_values("rank")
            if top["rank"].tolist() != list(range(1,len(top)+1)) or len(top)>10:
                raise ValueError("Expected consecutive positions through at most 10")
            grades = group.set_index("job_id").grade.loc[top.job_id]
            result.append(dict(profile=name, model=model, **measures(grades, group.grade)))
    return pd.DataFrame(result)


def paired_inference(profile_deltas, seed=42):
    """Only for externally established independent units after power analysis."""
    if profile_deltas.index.has_duplicates or len(profile_deltas) < 2:
        raise ValueError("Supply one paired difference per independent profile")
    d = profile_deltas.to_numpy(float)
    if not np.isfinite(d).all():
        raise ValueError("Undefined metric")
    rng = np.random.default_rng(seed)
    observed = d.mean()
    boot, null = [], []
    for _ in range(100):
        boot.extend(rng.choice(d, (100,len(d))).mean(axis=1))
        null.extend((d*rng.choice([-1,1], (100,len(d)))).mean(axis=1))
    return dict(mean_difference=float(observed), ci95=np.quantile(boot,[.025,.975]).tolist(),
                permutation_p=float((1+(np.abs(null)>=abs(observed)).sum())/10001))


if __name__ == "__main__":
    root = Path("out")
    if not (root/"ml_human.csv").exists():
        raise SystemExit("No human labels. Run streamlit run v2/label.py locally.")
    results = evaluate(*(pd.read_csv(root/f"ml_{x}.csv") for x in ("pairs","human","rankings")))
    results.to_csv(root/"ml_pilot.csv", index=False)
    print(results.to_string(index=False))
