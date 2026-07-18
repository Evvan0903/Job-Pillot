from __future__ import annotations

import html
from datetime import datetime

import pandas as pd
import streamlit as st

from .utils import is_valid_url, split_pipe


BG = "#FFFFFF"
NAVY = "#1F2937"
NAVY_2 = "#1F2937"
LIGHT_PANEL = "#FFF5F8"
ACCENT_BLUE = "#FF4F8B"
TEXT = "#1F2937"
MUTED = "#6B7280"
BORDER = "#E5E7EB"
SUCCESS = "#10B981"
WARNING = "#F59E0B"
DANGER = "#EF4444"
SOFT_PINK = "#FFE3ED"


def inject_custom_css() -> None:
    st.markdown(
        f"""
        <style>
        .stApp {{
            background: {BG};
            color: {TEXT};
        }}
        .block-container {{
            padding-top: 2rem;
            padding-bottom: 4rem;
            max-width: 1240px;
        }}
        h1, h2, h3, h4 {{
            color: {NAVY};
            letter-spacing: 0;
        }}
        p, li, span, label, div {{
            color: {TEXT};
        }}
        small, .caption, [data-testid="stCaptionContainer"], .jp-muted {{
            color: {MUTED} !important;
        }}

        div[data-testid="stTabs"] button {{
            color: {NAVY} !important;
            font-weight: 800;
            opacity: 1 !important;
            background: #FFFFFF;
            border: 1px solid {BORDER};
            border-radius: 8px 8px 0 0;
            margin-right: .25rem;
        }}
        div[data-testid="stTabs"] button p {{
            color: {NAVY} !important;
            font-weight: 800;
            opacity: 1 !important;
        }}
        div[data-testid="stTabs"] button[aria-selected="true"] {{
            background: {LIGHT_PANEL};
            border-color: {SOFT_PINK};
            border-bottom-color: {ACCENT_BLUE};
        }}
        div[data-testid="stTabs"] button[aria-selected="true"] p {{
            color: {ACCENT_BLUE} !important;
        }}

        .stButton > button, .stDownloadButton > button {{
            border-radius: 8px;
            border: 1px solid {ACCENT_BLUE};
            background: {ACCENT_BLUE};
            color: #FFFFFF !important;
            font-weight: 800;
        }}
        .stButton > button:hover, .stDownloadButton > button:hover {{
            border-color: {ACCENT_BLUE};
            background: {ACCENT_BLUE};
            color: #FFFFFF !important;
        }}
        .stLinkButton a, .stLinkButton a * {{
            background: {ACCENT_BLUE} !important;
            border-color: {ACCENT_BLUE} !important;
            color: #FFFFFF !important;
            font-weight: 800;
        }}

        div[data-testid="stMetric"] {{
            background: {LIGHT_PANEL};
            border: 1px solid {BORDER};
            border-radius: 8px;
            padding: 1rem;
            box-shadow: 0 8px 20px rgba(11, 31, 58, 0.04);
        }}
        div[data-testid="stMetric"] label,
        div[data-testid="stMetric"] label *,
        div[data-testid="stMetricValue"],
        div[data-testid="stMetricValue"] * {{
            color: {NAVY} !important;
            opacity: 1 !important;
            font-weight: 800;
        }}

        .jp-hero {{
            background: linear-gradient(135deg, #FFFFFF 0%, {LIGHT_PANEL} 100%);
            border: 1px solid {BORDER};
            border-radius: 8px;
            padding: 1.4rem 1.6rem;
            margin-bottom: 1rem;
            box-shadow: 0 12px 28px rgba(11, 31, 58, 0.05);
        }}
        .jp-hero h1 {{
            margin: 0 0 .3rem 0;
            font-size: 2.25rem;
            color: {NAVY};
        }}
        .jp-card {{
            border: 1px solid {BORDER};
            border-radius: 8px;
            padding: 1rem;
            background: #FFFFFF;
            box-shadow: 0 10px 24px rgba(11, 31, 58, 0.07);
            margin-bottom: .9rem;
        }}
        .jp-soft-card {{
            border: 1px solid {BORDER};
            border-radius: 8px;
            padding: .95rem;
            background: {LIGHT_PANEL};
        }}
        .jp-badge {{
            display: inline-block;
            padding: .24rem .6rem;
            border-radius: 999px;
            font-size: .78rem;
            font-weight: 800;
            border: 1px solid {BORDER};
            color: {TEXT};
            background: #FFFFFF;
            margin-right: .35rem;
            margin-bottom: .35rem;
        }}
        .jp-source-live {{
            background: #ECFDF5;
            border-color: #A7F3D0;
            color: #065F46;
        }}
        .jp-source-offline {{
            background: #F3F4F6;
            border-color: {BORDER};
            color: {MUTED};
        }}
        .jp-skill {{
            background: {SOFT_PINK};
            border-color: {SOFT_PINK};
            color: {NAVY_2};
        }}
        .jp-score {{
            display: inline-block;
            background: {ACCENT_BLUE};
            color: #FFFFFF !important;
            border-radius: 999px;
            padding: .38rem .72rem;
            font-weight: 900;
            font-size: 1.1rem;
            letter-spacing: 0;
        }}
        .jp-checklist {{
            background: {LIGHT_PANEL};
            border-left: 4px solid {ACCENT_BLUE};
            border-radius: 8px;
            padding: .8rem .95rem;
            color: {TEXT};
        }}
        .jp-checklist ul {{
            margin: .25rem 0 0 1.1rem;
            padding: 0;
        }}
        .jp-warning {{
            background: #FFFBEB;
            border: 1px solid #FDE68A;
            border-radius: 8px;
            padding: .85rem;
            color: #92400E;
        }}
        .jp-danger {{
            background: #FEF2F2;
            border: 1px solid #FECACA;
            border-radius: 8px;
            padding: .85rem;
            color: #991B1B;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_hero(title: str = "JobPilot", subtitle: str = "Enterprise job matching, recruiting analytics, and resume optimization") -> None:
    st.markdown(
        f"""
        <div class="jp-hero">
            <h1>{html.escape(title)}</h1>
            <div class="jp-muted">{html.escape(subtitle)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric_card(label: str, value: object, help_text: str = "") -> None:
    st.metric(label, value, help=help_text or None)


def source_label(source: object) -> str:
    return "Greenhouse Live" if str(source).lower() in {"greenhouse", "greenhouse_live"} else "Kaggle Offline"


def render_source_badge(source: object) -> None:
    source_text = source_label(source)
    klass = "jp-source-live" if str(source).lower() in {"greenhouse", "greenhouse_live"} else "jp-source-offline"
    st.markdown(f'<span class="jp-badge {klass}">{html.escape(source_text)}</span>', unsafe_allow_html=True)


def _badge(text: str, klass: str = "") -> str:
    return f'<span class="jp-badge {klass}">{html.escape(str(text))}</span>'


def render_skill_chips(values: list[str], secondary: bool = False) -> None:
    klass = "jp-source-offline" if secondary else "jp-skill"
    st.markdown(" ".join(_badge(v, klass) for v in values if v), unsafe_allow_html=True)


def render_explanation_checklist(row: pd.Series) -> None:
    items = [
        f"Matched skills: {', '.join(row.get('matched_skills', []) or []) or 'none detected'}",
        f"Missing skills: {', '.join(row.get('missing_skills', []) or []) or 'none from dictionary'}",
        f"Seniority fit: {float(row.get('seniority_fit', 0)):.2f}",
        f"Salary fit: {float(row.get('salary_fit', 0)):.2f}",
        f"Location fit: {float(row.get('location_fit', 0)):.2f}",
        str(row.get("explanation", "")),
    ]
    list_items = "".join(f"<li>{html.escape(item)}</li>" for item in items if item)
    st.markdown(f'<div class="jp-checklist"><strong>Why ranked here</strong><ul>{list_items}</ul></div>', unsafe_allow_html=True)


def render_warning_box(message: str, danger: bool = False) -> None:
    klass = "jp-danger" if danger else "jp-warning"
    st.markdown(f'<div class="{klass}">{html.escape(message)}</div>', unsafe_allow_html=True)


def render_job_card(row: pd.Series) -> None:
    source = str(row.get("source", "")).lower()
    updated = row.get("updated_at")
    updated_text = "" if pd.isna(updated) or not str(updated).strip() else f"Updated: {updated}"
    matched = row.get("matched_skills", [])
    missing = row.get("missing_skills", [])
    if isinstance(matched, str):
        matched = split_pipe(matched)
    if isinstance(missing, str):
        missing = split_pipe(missing)

    st.markdown('<div class="jp-card">', unsafe_allow_html=True)
    top_left, top_right = st.columns([4, 1])
    with top_left:
        render_source_badge(source)
        st.markdown(f"### #{int(row.get('rank', 0))} {row.get('title', 'Untitled role')}")
        st.caption(f"{row.get('company', 'Unknown company')} · {row.get('location', 'Unknown location')} · {updated_text}")
    with top_right:
        st.markdown(f'<span class="jp-score">{float(row.get("final_score", 0)):.3f}</span>', unsafe_allow_html=True)
        st.caption("Match score")

    if matched:
        st.caption("Matched skills")
        render_skill_chips(list(matched)[:10])
    if missing:
        st.caption("Missing skills")
        render_skill_chips(list(missing)[:8], secondary=True)
    render_explanation_checklist(row)
    st.markdown("</div>", unsafe_allow_html=True)


def render_link_or_status(apply_url: object, link_status: object = "") -> None:
    if is_valid_url(apply_url):
        st.link_button("Apply / View Job", str(apply_url), width="stretch")
    else:
        render_warning_box("Offline dataset record — no live apply link available.")


def render_feedback_controls(row: pd.Series, save_callback) -> None:
    job_id = str(row.get("job_id", f"job-{datetime.utcnow().timestamp()}"))
    cols = st.columns(3)
    payload = row.to_dict()
    with cols[0]:
        if st.button("Accept", key=f"accept-{job_id}", width="stretch"):
            save_callback({**payload, "feedback": "accept", "timestamp": datetime.utcnow().isoformat()})
            st.success("Saved accept feedback.")
    with cols[1]:
        if st.button("Reject", key=f"reject-{job_id}", width="stretch"):
            save_callback({**payload, "feedback": "reject", "timestamp": datetime.utcnow().isoformat()})
            st.warning("Saved reject feedback.")
    with cols[2]:
        if st.button("Skip", key=f"skip-{job_id}", width="stretch"):
            save_callback({**payload, "feedback": "skip", "timestamp": datetime.utcnow().isoformat()})
            st.info("Saved skip feedback.")


# Backward-compatible names used by older app code.
apply_theme = inject_custom_css
render_header = render_hero
render_chips = render_skill_chips
render_explanation_box = lambda text: st.markdown(
    f'<div class="jp-checklist">{html.escape(str(text))}</div>', unsafe_allow_html=True
)
render_mode_badge = lambda mode: st.markdown(
    f'<span class="jp-badge jp-source-offline">{html.escape(str(mode))}</span>', unsafe_allow_html=True
)
render_feedback_buttons = render_feedback_controls
