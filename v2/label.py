"""Local single-reviewer tool. Public job text, four built-in demo personas."""
from pathlib import Path
import json
import os
import pandas as pd
import streamlit as st

st.set_page_config(page_title="JobPilot • Blind review", layout="centered")
st.title("Candidate fit review")
st.caption("Private, single-reviewer workspace • Review each job independently of model rank.")
root = Path(os.environ.get("JOBPILOT_ML_OUT", "out"))
pairs = pd.read_csv(root/"ml_pairs.csv", keep_default_na=False)
labels = root/"ml_human.csv"
reviewed = pd.read_csv(labels) if labels.exists() else pd.DataFrame(columns=["pair_id","grade","reason"])
todo = pairs[~pairs.pair_id.isin(reviewed.pair_id)]
st.progress(1-len(todo)/len(pairs), text=f"{len(pairs)-len(todo)} of {len(pairs)} reviewed")
if todo.empty:
    st.success("All pairs reviewed. Run python -m v2.ml_eval to compute pooled pilot metrics.")
    st.stop()
row = todo.iloc[0]
p = json.loads(row.candidate)
st.subheader("Profile")
st.text(p["resume_text"])
st.write("Targets", ", ".join(p["target_roles"]))
st.write("Location preferences", ", ".join(p["preferred_locations"]))
st.write("Industries", ", ".join(p["preferred_industries"]) or "Any")
st.write("Skills", ", ".join(p["extracted_skills"]))
st.write("Constraints", ", ".join(p["dealbreakers"]))
st.write(f"Minimum annual pay USD {p['minimum_salary']:,} • Visa support required: {p['visa_requirement']}")
st.subheader("Job")
st.text(f"{row.title} • {row.company} • {row.location}")
with st.container(height=330):
    st.text(row.description)
st.info("0 · clear mismatch or unmet requirement    |    1 · plausible but uncertain    |    2 · strong fit. Missing information alone is not disqualifying.")
with st.form(row.pair_id):
    grade = st.radio("Independent human judgment", [0,1,2], index=None, horizontal=True)
    reason = st.selectbox("Primary consideration", ["Role", "Experience", "Qualifications", "Location", "Pay", "Visa", "Other"],index=None)
    if st.form_submit_button("Save and continue"):
        if grade is None or reason is None:
            st.error("Choose both a grade and a consideration.")
        else:
            reviewed.loc[len(reviewed)] = [row.pair_id, grade, reason]
            tmp = labels.with_suffix(".tmp")
            reviewed.to_csv(tmp, index=False)
            tmp.replace(labels)
            st.rerun()
