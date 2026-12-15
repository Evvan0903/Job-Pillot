"""Run from the project root with python -m streamlit run v2/dashboard.py."""
import streamlit as st

from v2.eda import OUT, NOTE, SCOPE, insight, models, overview, panels, read_data

st.set_page_config(page_title="JobPilot | Hiring snapshot", layout="wide")
if not (OUT / "current.csv").is_file():
    st.info("Run the current PostgreSQL export first. See v2/BI.md.")
    st.stop()


@st.cache_data
def load(snapshot_mtime, benchmark_mtime):
    return read_data()


def changed(name):
    file = OUT / name
    return file.stat().st_mtime_ns if file.exists() else None


from v22.views import SECTIONS, render
if (OUT / "v22" / "Research.html").exists():
    section = st.selectbox("Analysis", ["Hiring snapshot"] + SECTIONS)
    if section != "Hiring snapshot":
        st.title(section)
        render(section)
        st.stop()

all_rows, ml = load(changed("current.csv"), changed("ml.csv"))
st.caption(f"JOBPILOT   /   MARKET ANALYTICS     •     LAST COLLECTION   {all_rows.collected_utc.max()} UTC")
st.title("Hiring snapshot")
st.caption(SCOPE)
selected = all_rows
for col, (label, key) in zip(st.columns(3), [("Role", "category"), ("Location", "geo"), ("Employer board", "company_token")]):
    chosen = col.multiselect(label, sorted(all_rows[key].unique()), placeholder="All")
    if chosen:
        selected = selected[selected[key].isin(chosen)]
if selected.empty:
    st.warning("No matches. Clear one or more selections.")
    st.stop()
for col, (label, value) in zip(st.columns(4), overview(selected).items()):
    col.metric(label, value, border=True)
st.info(insight(selected))
for i, (title, caption, fig) in enumerate(panels(selected)):
    if i % 2 == 0:
        columns = st.columns(2)
    with columns[i%2].container(border=True):
        st.subheader(title)
        st.caption(caption)
        st.plotly_chart(fig, theme=None, config={"displayModeBar":False}, key=f"view_{i}")
st.subheader("Ranking operations")
st.caption(NOTE)
if ml.empty:
    st.info("Run the benchmark to populate this table.")
else:
    st.dataframe(models(ml), hide_index=True)
    with st.expander("Inspect profiles"):
        st.dataframe(ml, hide_index=True)

if (OUT/"depth.csv").exists():
    from v2.eda import depth_table
    st.subheader("Retrieval depth experiment")
    st.caption("Full snapshot • Backfill preserves the first list and fills vacancies from positions 101–300. Relevance remains unjudged.")
    st.dataframe(depth_table(),hide_index=True)
