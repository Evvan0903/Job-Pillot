from __future__ import annotations

from io import BytesIO

import pandas as pd
import streamlit as st

from src.application_tracker import load_applications, update_application_status, upsert_application
from src.analytics import company_counts, role_category_counts, salary_distribution, seniority_counts, top_locations, top_skills
from src.clean_jobs import clean_jobs
from src.deduplicate import deduplicate_jobs
from src.evaluation import PERSONAS, evaluate_persona
from src.feedback_learning import build_feedback_weights, load_feedback, save_feedback, simulate_feedback_rounds
from src.ingest_greenhouse import greenhouse_summary, ingest_greenhouse, load_company_tokens, parse_greenhouse_input, save_company_tokens
from src.load_kaggle import load_kaggle_or_fallback
from src.ranking import rank_jobs
from src.resume_generator import ApplicationPackage, generate_application_package, generate_tailored_resume, package_to_zip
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
    render_warning_box,
)
from src.utils import DATA_DIR, GREENHOUSE_JOBS_PATH, JOBS_CLEAN_PATH, coerce_schema, is_valid_url, make_job_hash, save_jobs


st.set_page_config(page_title="JobPilot AI Career Copilot", page_icon="✈️", layout="wide")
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
        "generated_package": None,
        "candidate_name": "",
        "contact_line": "",
        "applications": load_applications(),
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
        render_metric_card("Live Company Jobs", len(live), "Current roles from configured company Greenhouse boards.")
    with c2:
        render_metric_card("Offline Demo Jobs", len(offline), "Used only for demos and model evaluation.")
    with c3:
        valid_links = int(live["apply_url"].map(is_valid_url).sum()) if not live.empty else 0
        render_metric_card("Verified Apply Links", valid_links)
    with c4:
        mode_label = {
            MODE_FRESH: "Live Jobs",
            MODE_OFFLINE: "Offline Demo",
            MODE_HYBRID: "Hybrid",
        }[st.session_state.selected_mode]
        render_metric_card("Current Mode", mode_label)


init_state()

with st.sidebar:
    st.subheader("Job Sources")
    st.session_state.selected_mode = st.radio(
        "Candidate pool",
        [MODE_FRESH, MODE_OFFLINE, MODE_HYBRID],
        index=[MODE_FRESH, MODE_OFFLINE, MODE_HYBRID].index(st.session_state.selected_mode),
        format_func=lambda value: {
            MODE_FRESH: "Live company jobs",
            MODE_OFFLINE: "Offline demo data",
            MODE_HYBRID: "Hybrid mode",
        }[value],
        help="Live mode uses company-direct Greenhouse postings. Offline data is for demos and model evaluation only.",
    )
    st.divider()
    st.caption("Saved links may expire. Check availability on the employer site.")

render_hero("JobPilot AI Career Copilot", "Upload one resume, match with jobs, tailor your application, and track every submission")
render_source_metrics()

primary_tabs = st.tabs(["🚀 Career Workspace", "🌐 Job Sources", "🎯 Recommendations", "📊 Analytics", "⚙️ Advanced Tools"])
workflow_tab, sources_tab, recommendations_tab, analytics_tab, advanced_tab = primary_tabs
# Preserve the original course-project tools while keeping them out of the
# candidate's primary path. Multiple legacy sections intentionally share a tab.
tabs = [
    sources_tab,
    sources_tab,
    advanced_tab,
    recommendations_tab,
    analytics_tab,
    advanced_tab,
    advanced_tab,
    advanced_tab,
]

with workflow_tab:
    st.markdown("### From one resume to a submission-ready application")
    st.caption("Live jobs come from official company career pages. Offline records are for demos only. Review all generated content before submitting.")
    step_upload, step_match, step_materials, step_track = st.tabs(
        ["1  Upload Resume", "2  Match Jobs", "3  Build Application", "4  Track Applications"]
    )

    with step_upload:
        profile_left, profile_right = st.columns([1.15, 1])
        with profile_left:
            workflow_upload = st.file_uploader(
                "Upload your resume (PDF or DOCX)",
                type=["pdf", "docx"],
                key="workflow-resume-upload",
            )
            workflow_pasted = st.text_area(
                "Or paste your resume text",
                value=st.session_state.resume_text,
                height=260,
                key="workflow-resume-text",
            )
        with profile_right:
            st.session_state.candidate_name = st.text_input(
                "Full name",
                value=st.session_state.candidate_name,
                placeholder="Used on your resume and cover letter",
                key="workflow-name",
            )
            st.session_state.contact_line = st.text_input(
                "Contact details",
                value=st.session_state.contact_line,
                placeholder="email | phone | LinkedIn | city",
                key="workflow-contact",
            )
            workflow_roles = st.text_area(
                "Target roles (comma-separated)",
                value=", ".join(st.session_state.profile.target_roles),
                height=90,
                key="workflow-roles",
            )
            workflow_locations = st.text_input(
                "Preferred locations",
                value=", ".join(st.session_state.profile.preferred_locations),
                key="workflow-locations",
            )
            workflow_skills = st.text_input(
                "Additional skills to include in matching",
                value=", ".join(st.session_state.profile.extracted_skills),
                key="workflow-skills",
            )
            workflow_years = st.number_input(
                "Years of experience",
                min_value=0.0,
                max_value=40.0,
                value=float(st.session_state.profile.years_experience),
                step=0.5,
                key="workflow-years",
            )
            workflow_visa = st.checkbox(
                "I need visa sponsorship",
                value=st.session_state.profile.visa_requirement,
                key="workflow-visa",
            )
        if st.button("Save Resume and Build Profile", type="primary", width="stretch", key="workflow-save-profile"):
            parsed_resume = parse_resume(workflow_upload, workflow_pasted)
            if not parsed_resume:
                st.error("Upload or paste a readable resume first.")
            else:
                st.session_state.resume_text = parsed_resume
                st.session_state.profile = profile_from_inputs(
                    resume_text=parsed_resume,
                    target_roles=workflow_roles,
                    preferred_locations=workflow_locations,
                    minimum_salary=0,
                    dealbreakers=["no Senior/Staff titles"],
                    visa_requirement=workflow_visa,
                    preferred_industries="",
                    excluded_industries="",
                    years_experience=workflow_years,
                    strict_location=False,
                    manual_skills=workflow_skills,
                )
                st.session_state.ranked_results = pd.DataFrame()
                st.success("Your candidate profile has been saved. You can now start matching jobs.")
        if st.session_state.profile.extracted_skills:
            st.markdown("**Extracted skills**")
            render_chips(st.session_state.profile.extracted_skills)

    with step_match:
        source_note = {
            MODE_FRESH: "Searching saved company postings. Check dates and confirm availability at the source.",
            MODE_OFFLINE: "You are using offline demo data. These jobs may no longer be open.",
            MODE_HYBRID: "You are searching a mix of live jobs and offline demo data. Check each source label.",
        }[st.session_state.selected_mode]
        st.info(source_note)
        search_left, search_right = st.columns([2, 1])
        with search_left:
            st.write(
                f"Target roles: {', '.join(st.session_state.profile.target_roles) or 'Not set'}  ·  "
                f"Locations: {', '.join(st.session_state.profile.preferred_locations) or 'Any'}"
            )
        with search_right:
            workflow_top_n = st.select_slider("Number of results", options=[5, 10, 15, 20, 30], value=10, key="workflow-top-n")
        if st.button("Find My Best-Matching Jobs", type="primary", width="stretch", key="workflow-run-match"):
            if not st.session_state.resume_text.strip():
                st.error("Save your resume in Step 1 first.")
            else:
                workflow_ranked = run_matching(st.session_state.selected_mode, top_n=workflow_top_n)
                if workflow_ranked.empty:
                    st.warning("No matches were found in the current pool. Try Hybrid mode or refresh company jobs under Job Sources.")
                else:
                    st.success(f"Found {len(workflow_ranked)} candidate jobs, ranked by fit.")
        workflow_ranked = st.session_state.ranked_results
        if workflow_ranked.empty:
            st.caption("Job matching has not been run yet.")
        else:
            preview_cols = ["rank", "title", "company", "location", "final_score", "source"]
            preview = workflow_ranked[[column for column in preview_cols if column in workflow_ranked]].copy()
            if "final_score" in preview:
                preview["final_score"] = preview["final_score"].map(lambda value: f"{float(value) * 100:.0f}%")
            st.dataframe(preview, width="stretch", hide_index=True)
            st.caption("Before applying, open the official job page and confirm the role is still active and the description has not changed.")

    with step_materials:
        source_choice = st.radio(
            "Job source",
            ["Choose from matched jobs", "Paste any job description"],
            horizontal=True,
            key="workflow-package-source",
        )
        selected_job: dict | None = None
        workflow_ranked = st.session_state.ranked_results
        if source_choice == "Choose from matched jobs":
            if workflow_ranked.empty:
                st.info("Run job matching in Step 2, or choose “Paste any job description.”")
            else:
                job_options = workflow_ranked["job_id"].astype(str).tolist()
                labels = {
                    str(row["job_id"]): f"#{int(row['rank'])}  {row['title']} · {row['company']} · {row['location']}"
                    for _, row in workflow_ranked.iterrows()
                }
                selected_id = st.selectbox(
                    "Choose a job to tailor your application for",
                    job_options,
                    format_func=lambda value: labels.get(str(value), str(value)),
                    key="workflow-selected-job",
                )
                selected_job = workflow_ranked[workflow_ranked["job_id"].astype(str) == str(selected_id)].iloc[0].to_dict()
                st.caption(selected_job.get("explanation", ""))
        else:
            manual_company = st.text_input("Company", key="manual-company")
            manual_title = st.text_input("Job title", key="manual-title")
            manual_url = st.text_input("Official application URL (optional)", key="manual-url")
            manual_jd = st.text_area("Paste the full job description", height=260, key="manual-jd")
            if manual_title and manual_company and manual_jd:
                manual_id = "manual-" + make_job_hash(manual_company, manual_title, "", manual_url)[:12]
                selected_job = {
                    "job_id": manual_id,
                    "company": manual_company,
                    "title": manual_title,
                    "description": manual_jd,
                    "skills": "",
                    "apply_url": manual_url,
                    "source": "manual",
                }

        if st.button("Generate Resume + Cover Letter", type="primary", width="stretch", key="workflow-generate-package"):
            if not st.session_state.resume_text.strip():
                st.error("Save your resume first.")
            elif selected_job is None:
                st.error("Choose a matched job or provide a complete job description.")
            else:
                generated = generate_application_package(
                    st.session_state.resume_text,
                    selected_job,
                    st.session_state.candidate_name,
                    st.session_state.contact_line,
                )
                st.session_state.generated_package = generated.to_dict()
                st.session_state.generated_resume = generated.tailored_resume
                st.session_state.applications = upsert_application(generated.to_dict())
                st.success("Your application package is ready and has been added to the tracker.")

        package_data = st.session_state.generated_package
        if package_data:
            package = ApplicationPackage(**package_data)
            m1, m2, m3 = st.columns(3)
            m1.metric("Keyword Fit", f"{package.fit_score}%")
            m2.metric("Matched Keywords", len(package.matched_keywords))
            m3.metric("Gaps to Review", len(package.missing_keywords))
            if package.missing_keywords:
                st.warning("These job-description keywords were not found in your resume. Do not add skills you cannot support: " + ", ".join(package.missing_keywords[:12]))
            resume_preview, letter_preview, review_preview = st.tabs(["Tailored Resume", "Cover Letter", "Pre-Submission Review"])
            with resume_preview:
                st.text_area("Resume draft", package.tailored_resume, height=420, key="package-resume-preview")
            with letter_preview:
                st.text_area("Cover letter draft", package.cover_letter, height=420, key="package-letter-preview")
            with review_preview:
                st.markdown(package.review_notes)
            download_col, apply_col = st.columns(2)
            with download_col:
                st.download_button(
                    "Download Complete Application Package (ZIP)",
                    package_to_zip(package),
                    file_name=f"{package.company}_{package.title}_application.zip".replace(" ", "_"),
                    mime="application/zip",
                    width="stretch",
                )
            with apply_col:
                if is_valid_url(package.apply_url):
                    st.link_button("Open Official Application Page", package.apply_url, width="stretch")
                else:
                    st.button("No verified official application link", disabled=True, width="stretch")

    with step_track:
        st.session_state.applications = load_applications()
        applications = st.session_state.applications
        if applications.empty:
            st.info("Your first tracker entry will appear here after you generate an application package.")
        else:
            status_counts = applications["status"].value_counts()
            status_columns = st.columns(4)
            for column, status in zip(status_columns, ["Materials Ready", "Ready to Apply", "Applied", "Interview"]):
                column.metric(status, int(status_counts.get(status, 0)))
            st.dataframe(
                applications[["company", "title", "status", "fit_score", "updated_at"]],
                width="stretch",
                hide_index=True,
            )
            tracker_labels = {
                str(row["job_id"]): f"{row['company']} · {row['title']}"
                for _, row in applications.iterrows()
            }
            tracker_job_id = st.selectbox(
                "Application to update",
                applications["job_id"].astype(str).tolist(),
                format_func=lambda value: tracker_labels.get(str(value), str(value)),
                key="tracker-job-id",
            )
            tracker_status = st.selectbox(
                "Status",
                ["Materials Ready", "Ready to Apply", "Applied", "Interview", "Offer", "Rejected", "Withdrawn"],
                key="tracker-status",
            )
            tracker_notes = st.text_input("Notes", key="tracker-notes")
            if st.button("Save Application Status", width="stretch", key="tracker-save"):
                st.session_state.applications = update_application_status(tracker_job_id, tracker_status, tracker_notes)
                st.success("Application status updated.")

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
    st.caption("Simulation only. Rule-derived labels measure self-agreement, not independent relevance. Fresh mode uses demo jobs here.")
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
        c1.metric("Before proxy P@10", f"{result['before_precision_at_10']:.2f}")
        c2.metric("After proxy P@10", f"{result['after_precision_at_10']:.2f}")
        c3.metric("Rounds", result["rounds"])
        progress_df = pd.DataFrame(
            {"round": [0, result["rounds"]], "Proxy P@10": [result["before_precision_at_10"], result["after_precision_at_10"]]}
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
