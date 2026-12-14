"""Shared aggregations, static offline Plotly report and Tableau extracts."""
from pathlib import Path
from html import escape
from src.clean_jobs import extract_seniority
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.offline import get_plotlyjs

OUT = Path(__file__).resolve().parents[1] / "out"
INK, SEA, BLUE, GOLD = "#122E42", "#007C73", "#3664B7", "#BA5A2E"


def read_data(root=OUT):
    df = pd.read_csv(root / "current.csv", keep_default_na=False)
    if df.empty or df.job_id.eq("").any() or not df.job_id.is_unique:
        raise ValueError("Expected one record per nonblank source job key")
    lo, hi = [pd.to_numeric(df[c], errors="coerce") for c in ("pay_low", "pay_high")]
    valid = (df.pay_currency.eq("USD") & df.pay_period.eq("annual") &
             df.pay_type.eq("base") & (0 < lo) & (lo <= hi) & np.isfinite(hi))
    df["annual_base_mid_usd"] = ((lo + hi) / 2).where(valid)
    df["collected_utc"] = pd.to_datetime(df.ingested_at, utc=True, format="mixed").dt.date
    df["title_seniority"] = df.title.map(lambda title: extract_seniority(title, ""))
    model_file = root / "ml.csv"
    return df, pd.read_csv(model_file) if model_file.exists() else pd.DataFrame()


def bridge(df):
    pairs = df[["job_id", "skills"]].copy()
    pairs["skills"] = pairs.skills.fillna("").str.split("|", regex=False)
    pairs = pairs.explode("skills").rename(columns={"skills": "skill"})
    pairs["skill"] = pairs.skill.str.strip()
    return pairs[pairs.skill.ne("")].drop_duplicates()


def overview(df):
    n = len(df)
    return {
        "Postings": f"{n:,}",
        "Employer boards": f"{df.company_token.nunique():,}",
        "Skill detected": f"{bridge(df).job_id.nunique() / n:.1%}",
        "Comparable pay": f"{df.annual_base_mid_usd.count() / n:.1%}",
    }


def bars(series, color, unit=""):
    s = series.head(10).iloc[::-1]
    display = [f"${x/1000:,.1f}k" if unit else f"{x:,}" for x in s]
    names = [escape(str(x)) for x in s.index]
    fig = go.Figure(go.Bar(x=s.to_list(), y=names, orientation="h", text=display,
                           marker_color=color, textposition="outside", cliponaxis=False,
                           hovertemplate="%{y} · %{text}<extra></extra>"))
    fig.update_layout(height=max(230, 35*len(s)+50), margin=dict(t=5,b=10,l=10,r=20),
                      font=dict(family="Arial",color=INK,size=13), template="plotly_white",
                      xaxis=dict(range=[0, float(s.max())*1.37] if len(s) else [0,1],
                                 showticklabels=False, showgrid=False, zeroline=False),
                      yaxis=dict(type="category",automargin=True,fixedrange=True))
    if not len(s):
        fig.add_annotation(text="No eligible rows", showarrow=False, x=.5, y=.5,
                           xref="paper", yref="paper")
    return fig


def panels(df):
    counts = bridge(df).skill.value_counts()
    pay = df.dropna(subset=["annual_base_mid_usd"]).groupby("company_token").annual_base_mid_usd
    stats = pay.agg(["size","median"]).query("size >= 5").nlargest(10, "size").sort_values("median", ascending=False)
    stats.index = [f"{str(k).title()} ({n})" for k,n in stats["size"].items()]
    quality = pd.Series({
        "No eligible pay": int(df.annual_base_mid_usd.isna().sum()),
        "No skill detected": len(df)-bridge(df).job_id.nunique(),
        "Unknown seniority": int(df.title_seniority.str.lower().isin(["unknown",""]).sum()),
        "No HTTP(S) URL": int((~df.apply_url.str.startswith(("https://","http://"))).sum()),
    }).sort_values(ascending=False)
    return [
        ("Role mix", "Postings by title-based category", bars(df.category.value_counts(), BLUE)),
        ("Most requested skills", "Distinct postings per dictionary term · up to 10", bars(counts, SEA)),
        ("Location", "One geographic bucket per posting", bars(df.geo.value_counts(), SEA)),
        ("Seniority", "Title only · unmatched titles remain unknown", bars(df.title_seniority.value_counts(), BLUE)),
        ("Annual base pay", "Median USD midpoint · up to 10 boards by sample size, n ≥ 5", bars(stats["median"], GOLD, "USD")),
        ("Data quality", "Overlapping counts · URL format only", bars(quality, GOLD)),
    ]


def insight(df):
    counts = bridge(df).skill.value_counts()
    demand = (f"{counts.index[0]} appears in {counts.iloc[0]:,} of {len(df):,} postings "
              f"({counts.iloc[0]/len(df):.1%})." if len(counts) else "No dictionary terms detected.")
    share = df.company_token.value_counts(normalize=True).head(5).sum()
    return f"{demand} The five largest boards in this selection account for {share:.1%} of postings. Compare role and employer slices before prioritizing skills."


def models(ml):
    if ml.empty:
        return pd.DataFrame()
    agg = ml.groupby("model").agg(Profiles=("profile","nunique"), Slots=("returned","sum"),
                                  Employers=("unique_companies","mean"), Median=("latency_ms","median"))
    agg["Fill"] = (agg.Slots/(10*agg.Profiles)).map("{:.1%}".format)
    return agg.reset_index().rename(columns={"model":"Ranker","Employers":"Mean employers per list",
                                             "Median":"Median rerank (ms)"}).round(3)


SCOPE = ("Greenhouse sample · captured listings may close. Coverage depends on board selection and parsing. "
         "Pay charts exclude missing, unclassified and noncomparable amounts. Employer pay varies with role and location mix. Midpoints reflect posted ranges.")
NOTE = ("Fixed benchmark across the full snapshot. Timings cover warm reranking only. "
        "List fill and employer diversity describe output. Accuracy requires independent relevance judgments.")


def depth_table(root=OUT):
    d=pd.read_csv(root/"depth.csv",dtype={"depth":str})
    agg=d.groupby("depth",sort=False).agg(Profiles=("profile","size"),Filled=("filled","sum"),Retained=("original_retained","sum"))
    agg["Fill"]=agg.Filled.div(10*agg.Profiles).map("{:.1%}".format)
    return agg.reset_index().rename(columns={"depth":"Depth or strategy","Retained":"Original jobs retained"})

def export(root=OUT):
    df, ml = read_data(root)
    cols = ["job_id","company_token","company","title","category","geo","seniority","title_seniority","collected_utc",
            "pay_low","pay_high","pay_currency","pay_type","pay_period","annual_base_mid_usd"]
    df[cols].to_csv(root/"tableau_jobs.csv",index=False)
    bridge(df).to_csv(root/"tableau_skills.csv", index=False)
    metrics = "".join(f"<div><small>{k}</small><strong>{v}</strong></div>" for k,v in overview(df).items())
    cards = ""
    for i,(title,caption,chart) in enumerate(panels(df)):
        html = chart.to_html(full_html=False,include_plotlyjs=False,div_id=f"plot{i}",
                             config={"responsive":True, "displayModeBar":False})
        cards += f"<article><h2>{title}</h2><small>{caption}</small>{html}</article>"
    bench = ("<article class='bench'><h2>Ranking operations</h2><p>"+NOTE+"</p>"+
             models(ml).to_html(index=False,border=0)+"</article>") if len(ml) else ""
    if (root/"depth.csv").exists():
        bench += "<article class='bench'><h2>Retrieval depth experiment</h2><p>Fixed profiles and filters. Backfill preserves the original order and fills vacancies from positions 101–300. Relevance remains unjudged.</p>"+depth_table(root).to_html(index=False,border=0)+"</article>"
    style = """
    body{background:#eef3f5;color:#122e42;font:16px/1.45 -apple-system,BlinkMacSystemFont,Arial;margin:0}
    main{max-width:1120px;margin:auto;padding:30px 4vw}header{background:#122e42;color:white;padding:32px;border-radius:18px}
    h1{font-size:clamp(32px,5vw,52px);margin:6px 0;letter-spacing:-1.4px}h2{margin:0;font-size:21px}
    header small{color:#70e7ca;letter-spacing:2px;font-weight:bold}small,p{color:#4b6174}header p{color:#d5e1ed;max-width:850px}
    .stats,section{display:grid;gap:16px;grid-template-columns:repeat(4,1fr)}strong{display:block;font-size:30px}
    .stats{border-top:1px solid #466075;padding-top:18px;margin-top:24px}.stats small{letter-spacing:0;font-weight:normal}
    section{grid-template-columns:1fr 1fr}article{background:white;padding:22px;border-radius:16px;min-width:0}
    .bench{margin:16px 0;overflow:auto}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:10px;border-bottom:1px solid #dce4eb}
    .take{margin:22px 4px;color:#155e58;font-weight:550}
    @media(max-width:730px){section{grid-template-columns:1fr}.stats{grid-template-columns:1fr 1fr}header{padding:18px}}
    """
    report=f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1"><title>JobPilot | Hiring snapshot</title>
    <style>{style}</style><script>{get_plotlyjs()}</script></head><body><main>
    <header><small>JOBPILOT &nbsp; / &nbsp; {df.collected_utc.max()} UTC</small><h1>Hiring snapshot</h1>
    <p>{SCOPE}</p><div class="stats">{metrics}</div></header><p class="take">{escape(insight(df))}</p>
    <section>{cards}</section>{bench}</main></body></html>"""
    (root/"dashboard.html").write_text(report,encoding="utf-8")
    print(overview(df), insight(df))
    print(models(ml))


if __name__ == "__main__":
    export()
