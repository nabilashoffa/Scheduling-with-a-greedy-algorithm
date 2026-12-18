"""Soft 3D Neumorphic / Glassmorphic Blue UI theme for Smart Academic Scheduler."""

from __future__ import annotations

import streamlit as st


LOGO_SVG = """
<svg width="64" height="64" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="wave1" x1="12" y1="54" x2="38" y2="18" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#0A2499"/>
      <stop offset="55%" stop-color="#1D4ED8"/>
      <stop offset="100%" stop-color="#2563EB"/>
    </linearGradient>
    <linearGradient id="wave2" x1="18" y1="48" x2="48" y2="12" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#0284C7"/>
      <stop offset="50%" stop-color="#2563EB"/>
      <stop offset="100%" stop-color="#60A5FA"/>
    </linearGradient>
    <linearGradient id="wave3" x1="28" y1="40" x2="54" y2="10" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#C7D7FE"/>
      <stop offset="55%" stop-color="#EEF4FF"/>
      <stop offset="100%" stop-color="#FFFFFF"/>
    </linearGradient>
    <filter id="softDrop" x="-15%" y="-15%" width="130%" height="130%">
      <feDropShadow dx="0" dy="3" stdDeviation="2.5" flood-color="#1E40AF" flood-opacity="0.28"/>
    </filter>
  </defs>
  <g filter="url(#softDrop)">
    <path d="M29 55C20 48 14 40 16 30C18 22 25 22 28 29C31 35 37 40 34 49C33 52 31 54 29 55Z" fill="url(#wave1)"/>
    <path d="M35 48C26 41 21 31 25 21C28 14 35 15 37 22C39 29 45 34 41 43C39 46 37 47 35 48Z" fill="url(#wave2)"/>
    <path d="M44 39C36 33 32 23 36 13C38 9 41 8 42 12C44 18 52 24 49 34C48 37 46 38 44 39Z" fill="url(#wave3)"/>
  </g>
</svg>
"""


def inject_custom_css(dark_mode: bool = False) -> None:
    if dark_mode:
        bg_grad = "radial-gradient(circle at 12% 10%, #1E3A8A 0%, #0B1228 45%, #070C1B 100%)"
        sidebar_bg = "rgba(15, 23, 48, 0.88)"
        card_bg = "rgba(21, 31, 61, 0.82)"
        card_border = "rgba(148, 163, 184, 0.18)"
        card_shadow = "0 10px 28px rgba(2, 6, 23, 0.55), inset 0 1px 0 rgba(255, 255, 255, 0.08)"
        input_bg = "rgba(15, 23, 48, 0.78)"
        input_border = "rgba(148, 163, 184, 0.24)"
        input_shadow = "0 6px 18px rgba(2, 6, 23, 0.45), inset 0 1px 0 rgba(255,255,255,0.06)"
        text_primary = "#F1F5F9"
        text_secondary = "#94A3B8"
        divider_color = "rgba(148, 163, 184, 0.2)"
        orb1 = "radial-gradient(circle at 35% 35%, rgba(59,130,246,0.35), rgba(30,64,175,0.12) 70%)"
        orb2 = "radial-gradient(circle at 30% 30%, rgba(99,102,241,0.35), rgba(37,99,235,0.10) 70%)"
        logo_bg = "linear-gradient(145deg, #1E294B, #111A36)"
        logo_shadow = "-6px -6px 18px rgba(59, 130, 246, 0.12), 10px 14px 28px rgba(2, 6, 23, 0.65)"
        dark_mode_overrides = """
        /* High-contrast light typography for Dark Mode ONLY */
        [data-testid="stSidebar"],
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] span,
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] div[data-testid="stMarkdownContainer"],
        [data-testid="stSidebar"] div[data-testid="stRadio"] label,
        [data-testid="stSidebar"] div[data-testid="stRadio"] label p,
        [data-testid="stSidebar"] div[data-testid="stRadio"] div[role="radiogroup"] p {
            color: #F1F5F9 !important;
        }
        [data-testid="stSidebar"] [data-testid="stCaptionContainer"],
        [data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {
            color: #CBD5E1 !important;
        }
        .stApp h1, .stApp h2, .stApp h3, .stApp h4,
        .stApp label,
        .stApp div[data-testid="stRadio"] label p,
        .stApp div[data-testid="stCheckbox"] label p,
        .stApp div[data-testid="stExpander"] summary,
        .stApp div[data-testid="stExpander"] summary p,
        .stApp div[data-testid="stMarkdownContainer"] p,
        .stApp div[data-testid="stMarkdownContainer"] li {
            color: #F1F5F9 !important;
        }
        .stApp [data-testid="stCaptionContainer"] p {
            color: #94A3B8 !important;
        }
        .stApp div[data-testid="stSelectbox"] span,
        .stApp div[data-testid="stMultiSelect"] span {
            color: #F1F5F9 !important;
        }
        """
    else:
        bg_grad = "radial-gradient(circle at 15% 10%, #F7FAFF 0%, #EDF2FF 48%, #E4ECFF 100%)"
        sidebar_bg = "rgba(247, 250, 255, 0.86)"
        card_bg = "rgba(255, 255, 255, 0.78)"
        card_border = "rgba(255, 255, 255, 0.92)"
        card_shadow = "0 10px 28px rgba(99, 129, 208, 0.14), -4px -4px 14px rgba(255, 255, 255, 0.9), inset 0 1px 0 rgba(255, 255, 255, 0.95)"
        input_bg = "rgba(255, 255, 255, 0.84)"
        input_border = "rgba(255, 255, 255, 0.95)"
        input_shadow = "0 8px 20px rgba(105, 136, 214, 0.14), -3px -3px 10px rgba(255, 255, 255, 0.95), inset 0 1px 2px rgba(255, 255, 255, 0.9)"
        text_primary = "#0B1437"
        text_secondary = "#64748B"
        divider_color = "rgba(148, 163, 184, 0.28)"
        orb1 = "radial-gradient(circle at 35% 35%, rgba(255,255,255,0.95), rgba(147,183,255,0.55) 68%, rgba(59,130,246,0.32) 100%)"
        orb2 = "radial-gradient(circle at 30% 30%, rgba(235,243,255,0.95), rgba(147,183,255,0.65) 75%)"
        logo_bg = "linear-gradient(145deg, #FFFFFF, #EAF1FF)"
        logo_shadow = "-8px -8px 20px rgba(255, 255, 255, 0.95), 12px 14px 30px rgba(96, 130, 214, 0.24)"
        dark_mode_overrides = ""

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"], .stApp {{
            font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif !important;
            color: {text_primary};
        }}

        .stApp {{
            background: {bg_grad} !important;
            background-attachment: fixed !important;
        }}

        /* Subtle 3D Floating Orbs inspired by soft neumorphic design */
        .bg-orb {{
            position: fixed;
            border-radius: 50%;
            pointer-events: none;
            z-index: 0;
        }}
        .bg-orb-1 {{
            width: 260px;
            height: 260px;
            top: -85px;
            left: -85px;
            background: {orb1};
            box-shadow: 0 20px 45px rgba(59, 130, 246, 0.18), inset 0 0 0 2px rgba(255,255,255,0.65);
            opacity: 0.72;
        }}
        .bg-orb-2 {{
            width: 170px;
            height: 170px;
            top: 22%;
            right: -65px;
            background: {orb2};
            box-shadow: 0 18px 40px rgba(59, 130, 246, 0.20), inset 0 0 0 2px rgba(255,255,255,0.65);
            opacity: 0.78;
        }}
        .bg-orb-3 {{
            width: 220px;
            height: 220px;
            bottom: -95px;
            left: -70px;
            background: {orb2};
            box-shadow: 0 18px 40px rgba(59, 130, 246, 0.16), inset 0 0 0 2px rgba(255,255,255,0.6);
            opacity: 0.65;
        }}
        .bg-orb-4 {{
            width: 240px;
            height: 240px;
            bottom: -100px;
            right: -85px;
            background: {orb1};
            box-shadow: 0 20px 45px rgba(59, 130, 246, 0.16), inset 0 0 0 2px rgba(255,255,255,0.6);
            opacity: 0.62;
        }}

        .block-container {{
            position: relative;
            z-index: 1;
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1260px;
        }}

        /* Sidebar glassmorphic styling */
        [data-testid="stSidebar"] {{
            background: {sidebar_bg} !important;
            backdrop-filter: blur(18px);
            -webkit-backdrop-filter: blur(18px);
            border-right: 1px solid {card_border};
            box-shadow: 4px 0 24px rgba(96, 130, 214, 0.08);
        }}

        /* Squircle 3D Logo Badge */
        .logo-squircle {{
            width: 108px;
            height: 108px;
            margin: 0 auto 1.15rem auto;
            border-radius: 30px;
            background: {logo_bg};
            border: 1.5px solid {card_border};
            box-shadow: {logo_shadow};
            display: flex;
            align-items: center;
            justify-content: center;
        }}
        .logo-squircle-sm {{
            width: 54px;
            height: 54px;
            border-radius: 16px;
            background: {logo_bg};
            border: 1px solid {card_border};
            box-shadow: {logo_shadow};
            display: flex;
            align-items: center;
            justify-content: center;
        }}

        /* Login Headings */
        .login-title {{
            text-align: center;
            font-size: 2rem;
            font-weight: 800;
            color: {text_primary};
            margin: 0;
            letter-spacing: -0.02em;
        }}
        .login-subtitle {{
            text-align: center;
            font-size: 0.85rem;
            font-weight: 500;
            color: {text_secondary};
            letter-spacing: 0.18em;
            text-transform: uppercase;
            margin-top: 0.45rem;
            margin-bottom: 1.5rem;
        }}
        .login-divider {{
            display: flex;
            align-items: center;
            text-align: center;
            color: {text_secondary};
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.16em;
            text-transform: uppercase;
            margin: 1.35rem 0 0.95rem 0;
        }}
        .login-divider::before,
        .login-divider::after {{
            content: '';
            flex: 1;
            border-bottom: 1px solid {divider_color};
        }}
        .login-divider:not(:empty)::before {{ margin-right: 0.85rem; }}
        .login-divider:not(:empty)::after {{ margin-left: 0.85rem; }}

        .login-footer {{
            text-align: center;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.2em;
            color: {text_secondary};
            margin-top: 1.5rem;
            text-transform: uppercase;
        }}

        /* Frosted Neumorphic Input Fields */
        div[data-testid="stTextInput"] > div > div,
        div[data-testid="stNumberInput"] > div > div,
        div[data-testid="stTextArea"] > div > div,
        div[data-testid="stSelectbox"] > div > div {{
            background: {input_bg} !important;
            border: 1.5px solid {input_border} !important;
            border-radius: 16px !important;
            box-shadow: {input_shadow} !important;
            transition: all 0.2s ease;
        }}
        div[data-testid="stTextInput"] > div > div:focus-within,
        div[data-testid="stTextArea"] > div > div:focus-within,
        div[data-testid="stSelectbox"] > div > div:focus-within {{
            border-color: #3B82F6 !important;
            box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.18), {input_shadow} !important;
        }}
        div[data-testid="stTextInput"] input,
        div[data-testid="stTextArea"] textarea {{
            color: {text_primary} !important;
            font-weight: 500 !important;
        }}

        /* Glossy Electric-Blue Pill Primary Buttons */
        button[kind="primary"],
        div[data-testid="stFormSubmitButton"] > button {{
            background: linear-gradient(95deg, #1E90FF 0%, #2563EB 52%, #4F46E5 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(255, 255, 255, 0.35) !important;
            border-radius: 999px !important;
            font-weight: 700 !important;
            letter-spacing: 0.01em !important;
            padding: 0.62rem 1.4rem !important;
            box-shadow: 0 10px 24px rgba(37, 99, 235, 0.36), inset 0 1.5px 0 rgba(255, 255, 255, 0.42) !important;
            transition: transform 0.16s ease, box-shadow 0.16s ease !important;
        }}
        button[kind="primary"]:hover,
        div[data-testid="stFormSubmitButton"] > button:hover {{
            transform: translateY(-1px) !important;
            box-shadow: 0 14px 28px rgba(37, 99, 235, 0.45), inset 0 1.5px 0 rgba(255, 255, 255, 0.5) !important;
        }}

        /* Soft Neumorphic Secondary Buttons */
        button[kind="secondary"] {{
            background: {card_bg} !important;
            color: {text_primary} !important;
            border: 1.5px solid {card_border} !important;
            border-radius: 16px !important;
            font-weight: 600 !important;
            box-shadow: {card_shadow} !important;
            transition: all 0.16s ease !important;
        }}
        button[kind="secondary"]:hover {{
            border-color: #60A5FA !important;
            transform: translateY(-1px) !important;
        }}

        /* Clean Page Header */
        .page-header {{
            margin-bottom: 1.3rem;
            padding: 1.1rem 1.35rem;
            border-radius: 20px;
            background: {card_bg};
            border: 1.5px solid {card_border};
            box-shadow: {card_shadow};
            backdrop-filter: blur(14px);
        }}
        .page-title {{
            font-size: 1.48rem;
            font-weight: 800;
            color: {text_primary};
            margin: 0;
            letter-spacing: -0.02em;
        }}
        .page-subtitle {{
            font-size: 0.9rem;
            color: {text_secondary};
            margin-top: 0.28rem;
            margin-bottom: 0;
        }}

        /* Soft Neumorphic Metric Cards */
        .metric-card {{
            background: {card_bg};
            border: 1.5px solid {card_border};
            border-radius: 20px;
            padding: 1.1rem 1.25rem;
            box-shadow: {card_shadow};
            backdrop-filter: blur(14px);
            transition: transform 0.18s ease;
        }}
        .metric-card:hover {{
            transform: translateY(-2px);
        }}
        .metric-label {{
            font-size: 0.74rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: {text_secondary};
            margin-bottom: 0.35rem;
        }}
        .metric-value {{
            font-size: 1.65rem;
            font-weight: 800;
            color: {text_primary};
            line-height: 1.2;
        }}
        .metric-sub {{
            font-size: 0.78rem;
            color: {text_secondary};
            margin-top: 0.25rem;
        }}

        /* Info Card */
        .info-card {{
            background: {card_bg};
            border: 1.5px solid {card_border};
            border-radius: 20px;
            padding: 1.15rem 1.35rem;
            margin-bottom: 1rem;
            box-shadow: {card_shadow};
            backdrop-filter: blur(14px);
            color: {text_primary};
        }}

        /* Status Badges */
        .badge {{
            display: inline-block;
            padding: 0.24rem 0.72rem;
            border-radius: 999px;
            font-size: 0.75rem;
            font-weight: 700;
        }}
        .badge-green {{ background-color: #DCFCE7; color: #166534; }}
        .badge-amber {{ background-color: #FEF3C7; color: #92400E; }}
        .badge-blue  {{ background-color: #DBEAFE; color: #1D4ED8; }}
        .badge-red   {{ background-color: #FEE2E2; color: #991B1B; }}
        .badge-slate {{ background-color: #E2E8F0; color: #334155; }}

        /* Tabs styling */
        div[data-testid="stTabs"] button[role="tab"] {{
            border-radius: 12px 12px 0 0 !important;
            font-weight: 600 !important;
            color: {text_secondary} !important;
        }}
        div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {{
            color: #2563EB !important;
            font-weight: 700 !important;
        }}

        /* Dataframe & Plotly Chart glassmorphic rounded containers */
        div[data-testid="stDataFrame"],
        div[data-testid="stPlotlyChart"] {{
            background: {card_bg};
            border: 1.5px solid {card_border};
            border-radius: 20px;
            padding: 0.65rem 0.75rem;
            box-shadow: {card_shadow};
            backdrop-filter: blur(14px);
            overflow: hidden;
        }}

        /* Clean form container on login */
        div[data-testid="stForm"] {{
            background: transparent !important;
            border: none !important;
            padding: 0 !important;
        }}
        {dark_mode_overrides}
        </style>
        <div class="bg-orb bg-orb-1"></div>
        <div class="bg-orb bg-orb-2"></div>
        <div class="bg-orb bg-orb-3"></div>
        <div class="bg-orb bg-orb-4"></div>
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
