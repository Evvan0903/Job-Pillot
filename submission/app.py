from __future__ import annotations

from io import BytesIO

import pandas as pd
import streamlit as st

from src.analytics import company_counts, role_category_counts, salary_distribution, seniority_counts, top_locations, top_skills
from src.clean_jobs import clean_jobs
from src.deduplicate import deduplicate_jobs
from src.evaluation import PERSONAS, evaluate_persona
from src.feedback_learning import build_feedback_weights, load_feedback, save_feedback, simulate_feedback_rounds
from src.ingest_greenhouse import greenhouse_summary, ingest_greenhouse, load_company_tokens, parse_greenhouse_input, save_company_tokens
from src.load_kaggle import load_kaggle_or_fallback
from src.ranking import rank_jobs
from src.resume_generator import generate_tailored_resume
from src.resume_parser import parse_resume
from src.retrieval import retrieve_candidates
from src.skill_extractor import UserProfile, profile_from_inputs
from src.ui_helpers import (
    inject_custom_css,
    render_chips,
    render_feedback_controls,
    render_hero,
    render_job_card,
    render_link_or_status,
    render_metric_card,
    render_mode_badge,
    render_warning_box,
)
from src.utils import DATA_DIR, GREENHOUSE_JOBS_PATH, JOBS_CLEAN_PATH, coerce_schema, is_valid_url, save_jobs


st.set_page_config(page_title="JobPilot", page_icon="JP", layout="wide")
inject_custom_css()

MODE_FRESH = "Fresh Jobs Mode"
MODE_OFFLINE = "Offline Benchmark Mode"
MODE_HYBRID = "Hybrid Mode"

DEFAULT_RESUME = (
    "MSBA new graduate with analytics internships and projects using Python, SQL, R, Tableau, pandas, "
    "scikit-learn, PySpark, and basic NLP. Interested in data analyst, BI analyst, business analyst, "
    "analytics engineer, and junior data scientist roles in San Francisco, the Bay Area, or remote teams."
)

DEFAULT_PROFILE = UserProfile(
    resume_text=DEFAULT_RESUME,
    target_roles=["Data Analyst", "BI Analyst", "Business Analyst", "Analytics Engineer", "Junior Data Scientist"],
    preferred_locations=["San Francisco", "Bay Area", "Remote"],
    minimum_salary=80000,
    dealbreakers=["no Senior/Staff titles", "no contract", "no 3+ years experience", "no defense/military"],
    years_experience=1,
    strict_location=False,
    extracted_skills=["Python", "SQL", "R", "Tableau", "scikit-learn", "PySpark", "NLP"],
)


def read_csv_if_exists(path) -> pd.DataFrame:
    if path.exists():
        return coerce_schema(pd.read_csv(path))
    return pd.DataFrame()


def load_greenhouse_jobs() -> pd.DataFrame:
    if GREENHOUSE_JOBS_PATH.exists():
        return coerce_schema(pd.read_csv(GREENHOUSE_JOBS_PATH))
    if JOBS_CLEAN_PATH.exists():
        jobs = coerce_schema(pd.read_csv(JOBS_CLEAN_PATH))
        live = jobs[jobs["source"].fillna("").str.lower().isin(["greenhouse", "greenhouse_live"])]
        return coerce_schema(live)
    return pd.DataFrame()


def load_offline_jobs() -> pd.DataFrame:
    return coerce_schema(load_kaggle_or_fallback())


def init_state() -> None:
    defaults = {
        "greenhouse_jobs": load_greenhouse_jobs(),
        "offline_jobs": load_offline_jobs(),
        "selected_mode": MODE_FRESH,
        "profile": DEFAULT_PROFILE,
        "resume_text": DEFAULT_RESUME,
        "ranked_results": pd.DataFrame(),
        "feedback_log": load_feedback(),
        "greenhouse_errors": [],
        "ingestion_summary": {},
        "generated_resume": "",
        "company_tokens": load_company_tokens(),
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def get_candidate_pool(mode: str) -> pd.DataFrame:
    live = st.session_state.greenhouse_jobs
    offline = st.session_state.offline_jobs
    if mode == MODE_OFFLINE:
        return coerce_schema(offline)
    if mode == MODE_HYBRID:
        combined = pd.concat([offline, live], ignore_index=True)
        return coerce_schema(deduplicate_jobs(combined)[0]) if not combined.empty else pd.DataFrame()
    if not live.empty:
        return coerce_schema(live)
    render_warning_box("No live Greenhouse jobs loaded. Go to Live Company Jobs and fetch jobs first.")
    return pd.DataFrame()


def run_matching(mode: str, top_n: int) -> pd.DataFrame:
    pool = get_candidate_pool(mode)
    if pool.empty:
        st.session_state.ranked_results = pd.DataFrame()
        return pd.DataFrame()
    feedback = load_feedback()
    weights = build_feedback_weights(feedback)
    candidates = retrieve_candidates(pool, st.session_state.profile, top_k=min(100, len(pool)))
    source_boost = {"greenhouse_live": 0.035, "greenhouse": 0.035} if mode in {MODE_FRESH, MODE_HYBRID} else {}
    ranked = rank_jobs(candidates, st.session_state.profile, top_n=top_n, feedback_weights=weights, source_boost=source_boost)
    st.session_state.ranked_results = ranked
    return ranked


def prepare_download_frame(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    cols = [
        "rank",
        "source",
        "company_token",
        "link_status",
        "title",
        "company",
        "location",
        "salary_min",
        "salary_max",
        "apply_url",
        "final_score",
        "explanation",
        "description",
    ]
    out = df[[c for c in cols if c in df.columns]].copy()
    if "final_score" in out:
        out["final_score"] = out["final_score"].map(lambda x: round(float(x), 4))
    return out


def to_excel_bytes(df: pd.DataFrame) -> bytes:
    output = BytesIO()
    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="top_jobs")
    return output.getvalue()


def render_source_metrics() -> None:
    live = st.session_state.greenhouse_jobs
    offline = st.session_state.offline_jobs
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_metric_card("Greenhouse live jobs", len(live), "Current company-direct postings with real apply URLs.")
    with c2:
        render_metric_card("Offline benchmark rows", len(offline), "Kaggle or bundled offline benchmark corpus.")
    with c3:
        valid_links = int(live["apply_url"].map(is_valid_url).sum()) if not live.empty else 0
        render_metric_card("Live apply links", valid_links)
    with c4:
        render_metric_card("Mode", st.session_state.selected_mode)


init_state()

with st.sidebar:
    st.subheader("Recommendation Mode")
    st.session_state.selected_mode = st.radio(
        "Candidate pool",
        [MODE_FRESH, MODE_OFFLINE, MODE_HYBRID],
        index=[MODE_FRESH, MODE_OFFLINE, MODE_HYBRID].index(st.session_state.selected_mode),
        help="Fresh uses Greenhouse live jobs; Offline uses Kaggle/fallback benchmark data; Hybrid combines both with source labels.",
    )
    render_mode_badge(st.session_state.selected_mode)
    st.divider()
    st.caption("Fresh Jobs Mode shows current company-direct postings when Greenhouse is available.")

render_hero()
render_source_metrics()

tabs = st.tabs(["Data", "Live Company Jobs", "Upload CV / Profile", "Recommendations", "Analytics", "Adaptive Learning", "Persona Tests", "Download"])

with tabs[0]:
    st.subheader("Data Ingestion")
    st.markdown('<div class="jp-soft-card">Kaggle is the offline benchmark corpus. Greenhouse is the live source for current clickable postings.</div>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### Offline Benchmark Mode")
        st.write("Loads `data/kaggle_jobs.csv` when present, otherwise the bundled offline sample.")
        if st.button("Load Kaggle / offline benchmark", width="stretch"):
            offline = load_offline_jobs()
            st.session_state.offline_jobs = offline
            st.session_state.ranked_results = pd.DataFrame()
            st.success(f"Loaded {len(offline)} offline benchmark jobs.")
    with c2:
        st.markdown("#### Fresh Jobs Mode")
        st.write("Fetches public company-direct jobs from Greenhouse and saves `data/greenhouse_jobs.csv`.")
        if st.button("Fetch live Greenhouse jobs", width="stretch"):
            live, errors = ingest_greenhouse()
            attempted = len(load_company_tokens())
            summary = greenhouse_summary(live, errors, attempted)
            if live.empty:
                st.warning("No live Greenhouse jobs returned. Offline Benchmark Mode is still available.")
            else:
                deduped, report = deduplicate_jobs(clean_jobs(live))
                deduped.to_csv(GREENHOUSE_JOBS_PATH, index=False)
                st.session_state.greenhouse_jobs = coerce_schema(deduped)
                save_jobs(deduped)
                summary.update(report)
                st.success(f"Fetched {len(deduped)} real Greenhouse jobs.")
            st.session_state.greenhouse_errors = errors
            st.session_state.ingestion_summary = summary
            st.session_state.ranked_results = pd.DataFrame()

    if st.session_state.ingestion_summary:
        st.markdown("#### Greenhouse Summary")
        s = st.session_state.ingestion_summary
        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Attempted", s.get("companies_attempted", 0))
        m2.metric("Successful", s.get("companies_successful", 0))
        m3.metric("Jobs fetched", s.get("jobs_fetched", 0))
        m4.metric("Failed tokens", s.get("failed_tokens", 0))
        m5.metric("After dedupe", s.get("after_fuzzy", s.get("jobs_fetched", 0)))
        if s.get("latest_updated_at"):
            st.caption(f"Latest updated_at: {s['latest_updated_at']}")

    if st.session_state.greenhouse_errors:
        with st.expander("Failed Greenhouse tokens"):
            for err in st.session_state.greenhouse_errors:
                st.write(err)

    mode_pool = get_candidate_pool(st.session_state.selected_mode)
    st.markdown("#### Current Candidate Pool")
    st.dataframe(mode_pool.head(20), width="stretch")

with tabs[1]:
    st.subheader("Live Company Jobs")
    st.markdown(
        '<div class="jp-soft-card">Add Greenhouse board tokens or board URLs here, then fetch current company-direct jobs. '
        'Invalid tokens are logged and skipped without crashing the app.</div>',
        unsafe_allow_html=True,
    )
    left, right = st.columns([1, 1])
    with left:
        raw_company_input = st.text_area(
            "Greenhouse board tokens or URLs, one per line",
            value="",
            height=160,
            placeholder="stripe\ndatabricks\nhttps://boards.greenhouse.io/airbnb",
        )
        add_col, fetch_col, clear_col = st.columns(3)
        with add_col:
            if st.button("Add Companies", width="stretch"):
                parsed = parse_greenhouse_input(raw_company_input)
                tokens, added = save_company_tokens(parsed)
                st.session_state.company_tokens = tokens
                st.success(f"Added {added} new companies. Saved companies: {len(tokens)}.")
        with fetch_col:
            if st.button("Fetch Live Jobs", width="stretch"):
                tokens = load_company_tokens()
                live, errors = ingest_greenhouse()
                summary = greenhouse_summary(live, errors, len(tokens))
                if live.empty:
                    render_warning_box("No jobs returned. Check tokens, internet connection, or Greenhouse availability.")
                    st.session_state.greenhouse_jobs = pd.DataFrame()
                else:
                    deduped, report = deduplicate_jobs(clean_jobs(live))
                    deduped.to_csv(GREENHOUSE_JOBS_PATH, index=False)
                    st.session_state.greenhouse_jobs = coerce_schema(deduped)
                    summary.update(report)
                    st.success(f"Fetched {len(deduped)} live Greenhouse jobs.")
                st.session_state.greenhouse_errors = errors
                st.session_state.ingestion_summary = summary
                st.session_state.company_tokens = tokens
                st.session_state.ranked_results = pd.DataFrame()
        with clear_col:
            if st.button("Clear Live Jobs", width="stretch"):
                pd.DataFrame(columns=coerce_schema(pd.DataFrame()).columns).to_csv(GREENHOUSE_JOBS_PATH, index=False)
                st.session_state.greenhouse_jobs = pd.DataFrame()
                st.session_state.ranked_results = pd.DataFrame()
                st.success("Cleared live Greenhouse jobs.")

    with right:
        st.markdown("#### Saved Companies")
        st.session_state.company_tokens = load_company_tokens()
        st.dataframe(st.session_state.company_tokens, width="stretch", hide_index=True)

    st.markdown("#### Fetch Summary")
    s = st.session_state.ingestion_summary or {}
    m1, m2, m3, m4, m5, m6 = st.columns(6)
    m1.metric("Attempted", s.get("companies_attempted", 0))
    m2.metric("Successful", s.get("companies_successful", 0))
    m3.metric("Failed", s.get("failed_tokens", 0))
    m4.metric("Jobs fetched", s.get("jobs_fetched", len(st.session_state.greenhouse_jobs)))
    m5.metric("After dedupe", s.get("after_fuzzy", len(st.session_state.greenhouse_jobs)))
    m6.metric("Last updated", s.get("latest_updated_at", "")[:10] if s.get("latest_updated_at") else "n/a")

    if st.session_state.greenhouse_errors:
        with st.expander("Failed tokens"):
            for err in st.session_state.greenhouse_errors:
                st.write(err)

    st.markdown("#### Live Jobs Preview")
    st.dataframe(st.session_state.greenhouse_jobs.head(20), width="stretch")

with tabs[2]:
    st.subheader("Upload CV / Resume")
    st.markdown(
        '<div class="jp-soft-card"><strong>Step 1:</strong> Upload your CV/resume PDF, or paste your resume text below. '
        '<strong>Step 2:</strong> Click Save profile. <strong>Step 3:</strong> Click Find Matching Jobs.</div>',
        unsafe_allow_html=True,
    )
    left, right = st.columns([1.1, 1])
    with left:
        uploaded = st.file_uploader("Upload CV / Resume PDF", type=["pdf"], help="Upload your CV or resume as a PDF.")
        pasted = st.text_area("Or paste CV / resume text", value=st.session_state.resume_text, height=190)
        manual_skills = st.text_input("Additional skills", value="Python, SQL, R, Tableau, scikit-learn, PySpark, NLP")
    with right:
        st.markdown("#### Job Search Preferences")
        target_roles = st.text_area("Target roles", value=", ".join(st.session_state.profile.target_roles), height=80)
        preferred_locations = st.text_input("Preferred locations", value=", ".join(st.session_state.profile.preferred_locations))
        minimum_salary = st.number_input("Minimum salary", min_value=0, max_value=500000, value=int(st.session_state.profile.minimum_salary), step=5000)
        years_experience = st.number_input("Years of experience", min_value=0.0, max_value=40.0, value=float(st.session_state.profile.years_experience), step=0.5)
        strict_location = st.checkbox("Strict location preference", value=st.session_state.profile.strict_location)
        visa_requirement = st.checkbox("Needs visa sponsorship", value=st.session_state.profile.visa_requirement)
        dealbreakers = st.multiselect(
            "Dealbreakers",
            [
                "no Senior/Staff titles",
                "no Junior titles",
                "no contract",
                "no defense/military",
                "no 3+ years experience",
                "no 5+ years ML experience",
                "no companies with fewer than 100 employees",
                "US only",
                "no companies that do not sponsor",
            ],
            default=st.session_state.profile.dealbreakers,
        )

    if st.button("Save profile", width="stretch"):
        resume_text = parse_resume(uploaded, pasted)
        profile = profile_from_inputs(
            resume_text=resume_text,
            target_roles=target_roles,
            preferred_locations=preferred_locations,
            minimum_salary=minimum_salary,
            dealbreakers=dealbreakers,
            visa_requirement=visa_requirement,
            preferred_industries="",
            excluded_industries="defense, military" if "no defense/military" in dealbreakers else "",
            years_experience=years_experience,
            strict_location=strict_location,
            manual_skills=manual_skills,
        )
        st.session_state.profile = profile
        st.session_state.resume_text = resume_text
        st.session_state.ranked_results = pd.DataFrame()
        st.success("Profile saved.")

    st.markdown("#### Extracted Skills")
    render_chips(st.session_state.profile.extracted_skills or DEFAULT_PROFILE.extracted_skills)
    with st.expander("Extracted resume text preview"):
        st.write(st.session_state.resume_text[:4000] or "No resume text saved yet.")
    st.markdown("#### Profile Summary")
    st.write(
        f"Targets: {', '.join(st.session_state.profile.target_roles)} | "
        f"Locations: {', '.join(st.session_state.profile.preferred_locations)} | "
        f"Minimum salary: USD {int(st.session_state.profile.minimum_salary):,}"
    )
    st.write("Dealbreakers: " + (", ".join(st.session_state.profile.dealbreakers) or "none"))
    if st.button("Find Matching Jobs", width="stretch"):
        ranked = run_matching(st.session_state.selected_mode, top_n=20)
        st.success(f"Found {len(ranked)} ranked jobs in {st.session_state.selected_mode}.")

with tabs[3]:
    st.subheader("Ranked Recommendations")
    top_n = st.slider("Top jobs", min_value=5, max_value=30, value=20, step=5)
    if st.button("Run matching", width="stretch"):
        ranked = run_matching(st.session_state.selected_mode, top_n=top_n)
        st.success(f"Ranked {len(ranked)} jobs.")

    ranked = st.session_state.ranked_results
    if ranked.empty:
        st.info("Save a profile, choose a mode, then click Run matching.")
    else:
        source_mix = ranked["source"].value_counts().rename_axis("source").reset_index(name="count")
        st.caption("Source mix in current recommendations")
        st.dataframe(source_mix, width="stretch", hide_index=True)
        for _, row in ranked.iterrows():
            render_job_card(row)
            action_cols = st.columns([1.2, 1.4, 2])
            with action_cols[0]:
                render_link_or_status(row.get("apply_url"), row.get("link_status"))
            with action_cols[1]:
                if st.button("Generate Resume", key=f"resume-{row.get('job_id')}", width="stretch"):
                    st.session_state.generated_resume = generate_tailored_resume(st.session_state.profile.resume_text, row.to_dict())
            with action_cols[2]:
                render_feedback_controls(row, save_feedback)
        if st.session_state.generated_resume:
            st.text_area("Tailored resume draft", value=st.session_state.generated_resume, height=320)

with tabs[4]:
    st.subheader("Batch Analytics")
    analytics_jobs = coerce_schema(pd.concat([st.session_state.offline_jobs, st.session_state.greenhouse_jobs], ignore_index=True))
    a1, a2 = st.columns(2)
    with a1:
        st.write("Top skills")
        st.bar_chart(top_skills(analytics_jobs).set_index("skill"))
        st.write("Top locations")
        st.bar_chart(top_locations(analytics_jobs).set_index("location"))
        st.write("Source distribution")
        st.bar_chart(analytics_jobs["source"].fillna("unknown").value_counts())
    with a2:
        st.write("Role category distribution")
        st.bar_chart(role_category_counts(analytics_jobs).set_index("role_category"))
        st.write("Seniority distribution")
        st.bar_chart(seniority_counts(analytics_jobs).set_index("seniority"))
        st.write("Top companies")
        st.bar_chart(company_counts(analytics_jobs).head(15).set_index("company"))
    salaries = salary_distribution(analytics_jobs)
    st.write("Salary distribution")
    if salaries.empty:
        st.info("No reliable salary values available.")
    else:
        st.bar_chart(salaries["salary_mid"])

with tabs[5]:
    st.subheader("Adaptive Learning")
    st.markdown(
        '<div class="jp-soft-card">Accepted jobs increase similar skill, title, and company weights. '
        'Rejected jobs decrease them. Skipped jobs apply a small penalty.</div>',
        unsafe_allow_html=True,
    )
    feedback = load_feedback()
    st.session_state.feedback_log = feedback
    st.dataframe(feedback.tail(30), width="stretch")
    weights = build_feedback_weights(feedback)
    if weights:
        st.write("Current learned weights")
        st.dataframe(pd.DataFrame(sorted(weights.items(), key=lambda x: abs(x[1]), reverse=True)[:20], columns=["feature", "weight"]), width="stretch")
    if st.button("Run 50-round simulation", width="stretch"):
        pool = get_candidate_pool(MODE_OFFLINE) if st.session_state.selected_mode == MODE_FRESH else get_candidate_pool(st.session_state.selected_mode)
        result = simulate_feedback_rounds(pool, st.session_state.profile, rounds=50)
        c1, c2, c3 = st.columns(3)
        c1.metric("Before Precision@10", f"{result['before_precision_at_10']:.2f}")
        c2.metric("After Precision@10", f"{result['after_precision_at_10']:.2f}")
        c3.metric("Rounds", result["rounds"])
        progress_df = pd.DataFrame(
            {"round": [0, result["rounds"]], "Precision@10": [result["before_precision_at_10"], result["after_precision_at_10"]]}
        ).set_index("round")
        st.line_chart(progress_df)

with tabs[6]:
    st.subheader("Persona Tests")
    persona_name = st.selectbox("Persona", list(PERSONAS.keys()))
    persona_mode = st.radio("Persona candidate pool", [MODE_OFFLINE, MODE_HYBRID, MODE_FRESH], horizontal=True)
    if st.button("Run persona test", width="stretch"):
        pool = get_candidate_pool(persona_mode)
        ranked, checks = evaluate_persona(pool, persona_name)
        st.session_state.persona_ranked = ranked
        st.session_state.persona_checks = checks
    if "persona_checks" in st.session_state:
        c1, c2 = st.columns([1, 2])
        with c1:
            st.write("Pass/fail checklist")
            st.dataframe(st.session_state.persona_checks, width="stretch", hide_index=True)
            if not st.session_state.persona_ranked.empty:
                st.write("Source mix")
                st.dataframe(st.session_state.persona_ranked["source"].value_counts().rename_axis("source").reset_index(name="count"), hide_index=True)
        with c2:
            show_cols = ["rank", "source", "title", "company", "location", "final_score", "explanation"]
            st.dataframe(st.session_state.persona_ranked[[c for c in show_cols if c in st.session_state.persona_ranked]], width="stretch")

with tabs[7]:
    st.subheader("Download Top Jobs")
    ranked = prepare_download_frame(st.session_state.ranked_results)
    if ranked.empty:
        st.info("Run matching before downloading top jobs.")
    else:
        st.dataframe(ranked, width="stretch")
        st.download_button("Download CSV", ranked.to_csv(index=False).encode("utf-8"), "jobpilot_top_jobs.csv", "text/csv", width="stretch")
        st.download_button(
            "Download Excel",
            to_excel_bytes(ranked),
            "jobpilot_top_jobs.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
        )
