"""Shared UI styling and reusable visual components for Smart Academic Scheduler."""

from __future__ import annotations

import streamlit as st


def inject_custom_css() -> None:
    st.markdown(
        """
        <style>
        /* Clean SaaS University Dashboard Theme */
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1280px;
        }
        [data-testid="stSidebar"] {
            background-color: #FFFFFF;
            border-right: 1px solid #E2E8F0;
        }
        .page-header {
            margin-bottom: 1.25rem;
            padding-bottom: 0.75rem;
            border-bottom: 1px solid #E2E8F0;
        }
        .page-title {
            font-size: 1.55rem;
            font-weight: 700;
            color: #0F172A;
            margin: 0;
            letter-spacing: -0.01em;
        }
        .page-subtitle {
            font-size: 0.92rem;
            color: #475569;
            margin-top: 0.25rem;
            margin-bottom: 0;
        }
        .metric-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 1rem 1.15rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }
        .metric-label {
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            color: #64748B;
            margin-bottom: 0.35rem;
        }
        .metric-value {
            font-size: 1.6rem;
            font-weight: 700;
            color: #0F172A;
            line-height: 1.2;
        }
        .metric-sub {
            font-size: 0.8rem;
            color: #64748B;
            margin-top: 0.25rem;
        }
        .badge {
            display: inline-block;
            padding: 0.2rem 0.6rem;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
        }
        .badge-green { background-color: #DCFCE7; color: #166534; }
        .badge-amber { background-color: #FEF3C7; color: #92400E; }
        .badge-blue  { background-color: #DBEAFE; color: #1E40AF; }
        .badge-red   { background-color: #FEE2E2; color: #991B1B; }
        .badge-slate { background-color: #F1F5F9; color: #334155; }
        .info-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 1.1rem 1.25rem;
            margin-bottom: 1rem;
        }
        .login-box {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 1.75rem;
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.05);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="page-header">
            <h1 class="page-title">{title}</h1>
            <p class="page-subtitle">{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric_card(label: str, value: str | int, sub: str = "") -> None:
    sub_html = f'<div class="metric-sub">{sub}</div>' if sub else ""
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-label">{label}</div>
            <div class="metric-value">{value}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_badge_html(status: str) -> str:
    s = str(status).strip()
    mapping = {
        "Published": ("Dipublikasikan", "badge-green"),
        "Draft": ("Draf", "badge-amber"),
        "Belum Dibuat": ("Belum Dibuat", "badge-slate"),
        "Pending": ("Pending", "badge-amber"),
        "Under Review": ("Under Review", "badge-blue"),
        "Approved": ("Approved", "badge-green"),
        "Resolved": ("Resolved", "badge-green"),
        "Rejected": ("Rejected", "badge-red"),
        "regular": ("Reguler", "badge-blue"),
        "retake": ("Mengulang", "badge-amber"),
    }
    label, cls = mapping.get(s, (s, "badge-slate"))
    return f'<span class="badge {cls}">{label}</span>'
