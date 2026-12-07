"""Centralized Design System & Reusable UI Components for FRESHFOOD_ANALYTICS_AGENT.

Design Style: MODERN BI DASHBOARD – SOFT BLUE & LAVENDER.
Single source of truth for:
- Color Design Tokens (Backgrounds, Primary Indigo & Lavender, Typography, Borders, Status).
- Inter Typography scale with full Vietnamese diacritic support.
- Unified Global CSS (cards, buttons, tabs, tables, inputs, progress bars, steppers).
- Shared Components: Page Header, Section Header, KPI Card (with circular Pale Lavender
  Lucide SVG icons), Status Badge, Chart Container, Data Table, Pipeline Stepper,
  Approval Card, Empty State, and Alert Message.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Dict, Iterator, List, Optional

import pandas as pd
import streamlit as st

from src.hitl_controller import CHECKPOINT_ORDER
from src.localization_vi import CHECKPOINT_NAMES_VI, CHECKPOINT_SHORT_SUB_VI, translate_status_vi

# =============================================================================
# 1. CENTRALIZED COLOR & DESIGN TOKENS (SOFT BLUE & LAVENDER)
# =============================================================================
DESIGN_TOKENS: Dict[str, str] = {
    # Background
    "bg_main": "#EEF1F7",
    "bg_secondary": "#F5F6FA",
    "bg_card": "#FFFFFF",
    "bg_chart": "#F8F9FC",
    # Primary Colors (Indigo & Lavender — NO green primary accents)
    "primary": "#5962A6",
    "primary_dark": "#464E8A",
    "secondary_indigo": "#7078B8",
    "lavender": "#8585C7",
    "soft_lavender": "#B8B5E3",
    "pale_lavender": "#E5E4F5",
    "hover_lavender": "#F2F1FA",
    # Typography
    "text_primary": "#26334B",
    "text_secondary": "#8490A5",
    "text_muted": "#A0A9B9",
    # Borders & Dividers
    "border": "#DCE1EB",
    "card_border": "#E1E5EF",
    "divider": "#E7EAF1",
    # Status Colors (strictly for business/system status & alerts)
    "success": "#2D9B78",
    "success_bg": "#EBF7F3",
    "success_border": "#BFE4D7",
    "warning": "#D69B45",
    "warning_bg": "#FDF6EB",
    "warning_border": "#F2DAB4",
    "error": "#D96C78",
    "error_bg": "#FCEFF1",
    "error_border": "#F0C2C8",
    "info": "#6677B9",
    "info_bg": "#EEF1FA",
    "info_border": "#CFD6EE",
    # Font, Radii & Shadows
    "font_family": "'Inter', Arial, sans-serif",
    "radius_card": "14px",
    "radius_sm": "10px",
    "radius_pill": "999px",
    "shadow_card": "0 2px 10px rgba(38, 51, 75, 0.045)",
    "shadow_hover": "0 6px 18px rgba(89, 98, 166, 0.10)",
}

CHART_PALETTE: List[str] = [
    DESIGN_TOKENS["primary"],           # #5962A6 Indigo
    DESIGN_TOKENS["secondary_indigo"],  # #7078B8 Secondary Indigo
    DESIGN_TOKENS["lavender"],          # #8585C7 Lavender
    DESIGN_TOKENS["soft_lavender"],     # #B8B5E3 Soft Lavender
    DESIGN_TOKENS["info"],              # #6677B9 Muted Blue
    DESIGN_TOKENS["border"],            # #DCE1EB Light Gray
]

# Crisp Lucide SVG inner paths for KPI cards, empty states, and section badges
KPI_ICON_PATHS: Dict[str, str] = {
    "package": (
        '<path d="m7.5 4.27 9 5.15"/>'
        '<path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/>'
        '<path d="m3.3 7 8.7 5 8.7-5"/>'
        '<path d="M12 22V12"/>'
    ),
    "wallet": (
        '<path d="M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1"/>'
        '<path d="M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4"/>'
    ),
    "trending-up": (
        '<polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/>'
        '<polyline points="16 7 22 7 22 13"/>'
    ),
    "trending-down": (
        '<polyline points="22 17 13.5 8.5 8.5 13.5 2 7"/>'
        '<polyline points="16 17 22 17 22 11"/>'
    ),
    "percent": (
        '<line x1="19" x2="5" y1="5" y2="19"/>'
        '<circle cx="6.5" cy="6.5" r="2.5"/>'
        '<circle cx="17.5" cy="17.5" r="2.5"/>'
    ),
    "target": (
        '<circle cx="12" cy="12" r="10"/>'
        '<circle cx="12" cy="12" r="6"/>'
        '<circle cx="12" cy="12" r="2"/>'
    ),
    "file-check": (
        '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/>'
        '<path d="M14 2v4a2 2 0 0 0 2 2h4"/>'
        '<path d="m9 15 2 2 4-4"/>'
    ),
    "shield-check": (
        '<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/>'
        '<path d="m9 12 2 2 4-4"/>'
    ),
    "key": (
        '<circle cx="7.5" cy="15.5" r="5.5"/>'
        '<path d="m21 2-9.6 9.6"/>'
        '<path d="m15.5 7.5 3 3L22 7l-3-3"/>'
    ),
    "database": (
        '<ellipse cx="12" cy="5" rx="9" ry="3"/>'
        '<path d="M3 5V19A9 3 0 0 0 21 19V5"/>'
        '<path d="M3 12A9 3 0 0 0 21 12"/>'
    ),
    "alert-triangle": (
        '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/>'
        '<path d="M12 9v4"/>'
        '<path d="M12 17h.01"/>'
    ),
    "copy": (
        '<rect width="14" height="14" x="8" y="8" rx="2" ry="2"/>'
        '<path d="M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2"/>'
    ),
    "git-merge": (
        '<circle cx="18" cy="18" r="3"/>'
        '<circle cx="6" cy="6" r="3"/>'
        '<path d="M6 21V9a9 9 0 0 0 9 9"/>'
    ),
    "activity": (
        '<path d="M22 12h-2.48a2 2 0 0 0-1.93 1.46l-2.35 8.36a.25.25 0 0 1-.48 0L9.24 2.18a.25.25 0 0 0-.48 0l-2.35 8.36A2 2 0 0 1 4.49 12H2"/>'
    ),
    "clock": (
        '<circle cx="12" cy="12" r="10"/>'
        '<polyline points="12 6 12 12 16 14"/>'
    ),
    "search": (
        '<circle cx="11" cy="11" r="8"/>'
        '<path d="m21 21-4.3-4.3"/>'
    ),
    "receipt": (
        '<path d="M4 2v20l2-1 2 1 2-1 2 1 2-1 2 1 2-1 2 1V2l-2 1-2-1-2 1-2-1-2 1-2-1-2 1Z"/>'
        '<path d="M16 8h-6a2 2 0 1 0 0 4h4a2 2 0 1 1 0 4H8"/>'
        '<path d="M12 17.5v-11"/>'
    ),
    "store": (
        '<path d="m2 7 4.41-4.41A2 2 0 0 1 7.83 2h8.34a2 2 0 0 1 1.42.59L22 7"/>'
        '<path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/>'
        '<path d="M15 22v-4a2 2 0 0 0-2-2h-2a2 2 0 0 0-2 2v4"/>'
        '<path d="M2 7h20"/>'
    ),
    "bar-chart": (
        '<line x1="12" x2="12" y1="20" y2="10"/>'
        '<line x1="18" x2="18" y1="20" y2="4"/>'
        '<line x1="6" x2="6" y1="20" y2="16"/>'
    ),
    "check-circle": (
        '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>'
        '<path d="m9 11 3 3L22 4"/>'
    ),
    "flask": (
        '<path d="M10 2v7.527a2 2 0 0 1-.211.896L4.72 20.55a1 1 0 0 0 .9 1.45h12.76a1 1 0 0 0 .9-1.45l-5.069-10.127A2 2 0 0 1 14 9.527V2"/>'
        '<path d="M8.5 2h7"/>'
        '<path d="M7 16.5h10"/>'
    ),
    "lock": (
        '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/>'
        '<path d="M7 11V7a5 5 0 0 1 10 0v4"/>'
    ),
    "info": (
        '<circle cx="12" cy="12" r="10"/>'
        '<path d="M12 16v-4"/>'
        '<path d="M12 8h.01"/>'
    ),
}


def render_lucide_svg(icon_name: str, color: str = "#5962A6", size: int = 18) -> str:
    """Return an inline crisp Lucide SVG icon string."""
    inner = KPI_ICON_PATHS.get(icon_name, KPI_ICON_PATHS["bar-chart"])
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        f"{inner}</svg>"
    )


# =============================================================================
# 2. GLOBAL UNIFIED DESIGN SYSTEM CSS
# =============================================================================
def get_global_css() -> str:
    t = DESIGN_TOKENS
    return f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&subset=vietnamese&display=swap');

    :root {{
        --ff-bg-main: {t['bg_main']};
        --ff-bg-secondary: {t['bg_secondary']};
        --ff-bg-card: {t['bg_card']};
        --ff-bg-chart: {t['bg_chart']};
        --ff-primary: {t['primary']};
        --ff-primary-dark: {t['primary_dark']};
        --ff-secondary-indigo: {t['secondary_indigo']};
        --ff-lavender: {t['lavender']};
        --ff-soft-lavender: {t['soft_lavender']};
        --ff-pale-lavender: {t['pale_lavender']};
        --ff-hover-lavender: {t['hover_lavender']};
        --ff-text-primary: {t['text_primary']};
        --ff-text-secondary: {t['text_secondary']};
        --ff-text-muted: {t['text_muted']};
        --ff-border: {t['border']};
        --ff-card-border: {t['card_border']};
        --ff-divider: {t['divider']};
        --ff-success: {t['success']};
        --ff-warning: {t['warning']};
        --ff-error: {t['error']};
        --ff-info: {t['info']};
        --ff-radius-card: {t['radius_card']};
        --ff-radius-sm: {t['radius_sm']};
        --ff-shadow-card: {t['shadow_card']};
        --ff-shadow-hover: {t['shadow_hover']};
    }}

    /* Global Font & Surface */
    html, body, [class*="css"], .stApp, button, input, select, textarea {{
        font-family: {t['font_family']} !important;
        color: var(--ff-text-primary);
    }}
    .stApp {{
        background-color: var(--ff-bg-main) !important;
        color: var(--ff-text-primary) !important;
    }}
    [data-testid="stHeader"] {{
        background-color: transparent !important;
    }}
    #MainMenu, footer {{ visibility: hidden; }}

    .block-container {{
        padding-top: 1.35rem !important;
        padding-bottom: 2.4rem !important;
        padding-left: 2rem !important;
        padding-right: 2rem !important;
        max-width: 1460px;
    }}

    /* Typography Hierarchy */
    .stApp p, .stApp li {{
        font-size: 14.5px;
        line-height: 1.55;
        color: var(--ff-text-primary);
    }}
    .stApp [data-testid="stCaptionContainer"] p {{
        font-size: 12px !important;
        color: var(--ff-text-secondary) !important;
        line-height: 1.45 !important;
    }}
    .stApp code {{
        background-color: var(--ff-bg-secondary) !important;
        color: var(--ff-primary) !important;
        border: 1px solid var(--ff-divider) !important;
        border-radius: 6px !important;
        padding: 0.1rem 0.35rem !important;
        font-size: 0.84em !important;
    }}

    /* Unified White Surface Cards for st.container(border=True) */
    .stMain [data-testid="stVerticalBlockBorderWrapper"] {{
        background-color: var(--ff-bg-card) !important;
        border: 1px solid var(--ff-card-border) !important;
        border-radius: var(--ff-radius-card) !important;
        box-shadow: var(--ff-shadow-card) !important;
        padding: 1.05rem 1.25rem !important;
        margin-bottom: 0.85rem !important;
    }}

    /* Unified Main-Area Buttons (Indigo Primary / Crisp White Secondary) */
    .stMain .stButton > button[kind="primary"],
    .stMain .stButton > button[data-testid="stBaseButton-primary"],
    .stMain .stDownloadButton > button[kind="primary"],
    .stMain .stDownloadButton > button[data-testid="stBaseButton-primary"] {{
        background-color: var(--ff-primary) !important;
        border: 1px solid var(--ff-primary) !important;
        color: #FFFFFF !important;
        border-radius: var(--ff-radius-sm) !important;
        font-weight: 600 !important;
        font-size: 14px !important;
        min-height: 40px !important;
        box-shadow: 0 2px 6px rgba(89, 98, 166, 0.18) !important;
        transition: all 160ms ease !important;
    }}
    .stMain .stButton > button[kind="primary"]:hover,
    .stMain .stButton > button[data-testid="stBaseButton-primary"]:hover,
    .stMain .stDownloadButton > button[kind="primary"]:hover,
    .stMain .stDownloadButton > button[data-testid="stBaseButton-primary"]:hover {{
        background-color: var(--ff-primary-dark) !important;
        border-color: var(--ff-primary-dark) !important;
    }}
    .stMain .stButton > button[kind="secondary"],
    .stMain .stButton > button[data-testid="stBaseButton-secondary"],
    .stMain .stDownloadButton > button[kind="secondary"],
    .stMain .stDownloadButton > button[data-testid="stBaseButton-secondary"] {{
        background-color: var(--ff-bg-card) !important;
        border: 1px solid var(--ff-border) !important;
        color: var(--ff-text-primary) !important;
        border-radius: var(--ff-radius-sm) !important;
        font-weight: 500 !important;
        font-size: 14px !important;
        min-height: 40px !important;
        transition: all 160ms ease !important;
    }}
    .stMain .stButton > button[kind="secondary"]:hover,
    .stMain .stButton > button[data-testid="stBaseButton-secondary"]:hover,
    .stMain .stDownloadButton > button[kind="secondary"]:hover,
    .stMain .stDownloadButton > button[data-testid="stBaseButton-secondary"]:hover {{
        background-color: var(--ff-hover-lavender) !important;
        border-color: var(--ff-soft-lavender) !important;
        color: var(--ff-primary) !important;
    }}

    /* Tabs styled like Modern BI Reference (subtle Indigo underline) */
    .stMain [data-baseweb="tab-list"] {{
        gap: 0.35rem;
        border-bottom: 1px solid var(--ff-divider);
        margin-bottom: 0.85rem;
    }}
    .stMain [data-baseweb="tab"] {{
        background-color: transparent !important;
        color: var(--ff-text-secondary) !important;
        font-weight: 500 !important;
        font-size: 13.5px !important;
        padding: 0.45rem 0.9rem !important;
        border-radius: 8px 8px 0 0 !important;
    }}
    .stMain [data-baseweb="tab"][aria-selected="true"] {{
        color: var(--ff-primary) !important;
        font-weight: 600 !important;
        background-color: var(--ff-hover-lavender) !important;
    }}
    .stMain [data-baseweb="tab-highlight"] {{
        background-color: var(--ff-primary) !important;
    }}

    /* Inputs, Selectboxes, File Uploader & Progress Bar */
    .stMain [data-baseweb="input"] > div,
    .stMain [data-baseweb="select"] > div {{
        background-color: var(--ff-bg-secondary) !important;
        border: 1px solid var(--ff-border) !important;
        border-radius: var(--ff-radius-sm) !important;
        color: var(--ff-text-primary) !important;
    }}
    .stMain [data-testid="stFileUploaderDropzone"] {{
        background-color: var(--ff-bg-chart) !important;
        border: 1.5px dashed var(--ff-soft-lavender) !important;
        border-radius: var(--ff-radius-card) !important;
    }}
    .stMain [data-testid="stProgress"] > div > div > div {{
        background-color: var(--ff-pale-lavender) !important;
        border-radius: 999px !important;
    }}
    .stMain [data-testid="stProgress"] > div > div > div > div {{
        background: linear-gradient(90deg, var(--ff-primary) 0%, var(--ff-lavender) 100%) !important;
        border-radius: 999px !important;
    }}
    .stMain [data-testid="stDataFrame"] {{
        border: 1px solid var(--ff-divider) !important;
        border-radius: var(--ff-radius-sm) !important;
        overflow: hidden;
    }}
    .stMain [data-testid="stExpander"] {{
        background-color: var(--ff-bg-card) !important;
        border: 1px solid var(--ff-card-border) !important;
        border-radius: var(--ff-radius-card) !important;
        box-shadow: var(--ff-shadow-card) !important;
    }}

    /* ===================================================================== */
    /* SHARED COMPONENT STYLES                                               */
    /* ===================================================================== */

    /* Top BI Header */
    .ff-topbar {{
        background: var(--ff-bg-card);
        border: 1px solid var(--ff-card-border);
        border-radius: var(--ff-radius-card);
        padding: 1.15rem 1.45rem;
        margin-bottom: 1.1rem;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 0.9rem;
        box-shadow: var(--ff-shadow-card);
    }}
    .ff-topbar-title {{
        font-size: 25px;
        font-weight: 700;
        color: var(--ff-text-primary);
        margin: 0;
        line-height: 1.24;
        letter-spacing: -0.015em;
    }}
    .ff-topbar-sub {{
        font-size: 14px;
        font-weight: 400;
        color: var(--ff-text-secondary);
        margin: 0.25rem 0 0 0;
    }}
    .ff-meta-pills {{
        display: flex;
        flex-wrap: wrap;
        gap: 0.5rem;
        align-items: center;
    }}
    .ff-meta-pill {{
        background: var(--ff-bg-secondary);
        border: 1px solid var(--ff-border);
        border-radius: 999px;
        padding: 0.34rem 0.78rem;
        font-size: 12px;
        color: var(--ff-text-primary);
        font-weight: 500;
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
    }}
    .ff-meta-dot {{
        width: 7px;
        height: 7px;
        border-radius: 50%;
        background: var(--ff-lavender);
        display: inline-block;
    }}

    /* KPI Card (matches Soft Blue & Lavender BI reference) */
    .ff-kpi-card {{
        background: var(--ff-bg-card);
        border: 1px solid var(--ff-card-border);
        border-radius: var(--ff-radius-card);
        padding: 1.05rem 1.15rem;
        box-shadow: var(--ff-shadow-card);
        height: 100%;
        transition: border-color 160ms ease, box-shadow 160ms ease, transform 160ms ease;
    }}
    .ff-kpi-card:hover {{
        border-color: var(--ff-soft-lavender);
        box-shadow: var(--ff-shadow-hover);
        transform: translateY(-1px);
    }}
    .ff-kpi-top {{
        display: flex;
        align-items: center;
        gap: 0.68rem;
        margin-bottom: 0.65rem;
    }}
    .ff-kpi-icon-circle {{
        width: 36px;
        height: 36px;
        border-radius: 50%;
        background-color: var(--ff-pale-lavender);
        display: inline-flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
    }}
    .ff-kpi-label {{
        font-size: 13px;
        font-weight: 600;
        color: var(--ff-text-secondary);
        line-height: 1.25;
    }}
    .ff-kpi-value {{
        font-size: 25px;
        font-weight: 700;
        color: var(--ff-text-primary);
        font-variant-numeric: tabular-nums;
        line-height: 1.22;
        letter-spacing: -0.02em;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }}
    .ff-kpi-sub {{
        font-size: 12px;
        font-weight: 400;
        color: var(--ff-text-secondary);
        margin-top: 0.45rem;
        display: flex;
        align-items: center;
        gap: 0.4rem;
        flex-wrap: wrap;
        line-height: 1.35;
    }}

    /* Section & Card Headers */
    .ff-section-head {{
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 0.5rem;
        margin: 0.35rem 0 0.7rem 0;
    }}
    .ff-section-title {{
        font-size: 19px;
        font-weight: 600;
        color: var(--ff-text-primary);
        margin: 0;
        line-height: 1.3;
    }}
    .ff-section-sub {{
        font-size: 13px;
        color: var(--ff-text-secondary);
        margin: 0.15rem 0 0 0;
    }}
    .ff-panel {{
        background: var(--ff-bg-card);
        border: 1px solid var(--ff-card-border);
        border-radius: var(--ff-radius-card);
        padding: 1.1rem 1.3rem;
        margin-bottom: 0.95rem;
        box-shadow: var(--ff-shadow-card);
    }}
    .ff-panel-title {{
        font-size: 14.5px;
        font-weight: 600;
        color: var(--ff-text-primary);
        margin: 0 0 0.2rem 0;
        line-height: 1.35;
    }}
    .ff-panel-sub {{
        font-size: 12.5px;
        color: var(--ff-text-secondary);
        margin: 0 0 0.75rem 0;
        line-height: 1.4;
    }}

    /* Status Badges (Status Colors ONLY — Indigo for neutral/info) */
    .ff-badge {{
        display: inline-flex;
        align-items: center;
        gap: 0.28rem;
        padding: 0.2rem 0.62rem;
        border-radius: 999px;
        font-size: 11.5px;
        font-weight: 600;
        letter-spacing: 0.015em;
        white-space: nowrap;
    }}
    .b-success {{ background: {t['success_bg']}; color: {t['success']}; border: 1px solid {t['success_border']}; }}
    .b-warning {{ background: {t['warning_bg']}; color: #A67223; border: 1px solid {t['warning_border']}; }}
    .b-error   {{ background: {t['error_bg']}; color: #B44956; border: 1px solid {t['error_border']}; }}
    .b-info    {{ background: {t['info_bg']}; color: {t['primary']}; border: 1px solid {t['info_border']}; }}
    .b-lavender {{ background: {t['pale_lavender']}; color: {t['primary']}; border: 1px solid {t['soft_lavender']}; }}

    /* Pipeline Horizontal Stepper */
    .ff-stepper {{
        display: grid;
        grid-template-columns: repeat(5, minmax(0, 1fr));
        gap: 0.75rem;
        margin-top: 0.8rem;
    }}
    .ff-step {{
        background: var(--ff-bg-chart);
        border: 1px solid var(--ff-border);
        border-radius: 12px;
        padding: 0.82rem 0.9rem;
    }}
    .ff-step-approved {{
        border-top: 3px solid {t['success']};
        background: #FFFFFF;
    }}
    .ff-step-pending {{
        border-top: 3px solid {t['warning']};
        background: #FFFFFF;
    }}
    .ff-step-rejected {{
        border-top: 3px solid {t['error']};
        background: #FFFFFF;
    }}
    .ff-step-stale {{
        border-top: 3px dashed {t['warning']};
        background: {t['warning_bg']};
    }}
    .ff-step-head {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 0.38rem;
    }}
    .ff-step-id {{
        font-size: 12.5px;
        font-weight: 700;
        color: var(--ff-primary);
    }}
    .ff-step-name {{
        font-size: 13.5px;
        font-weight: 600;
        color: var(--ff-text-primary);
        margin-bottom: 0.18rem;
    }}
    .ff-step-time {{
        font-size: 11.5px;
        color: var(--ff-text-secondary);
        line-height: 1.35;
    }}

    /* Alert Messages & Report Status Banners */
    .ff-alert {{
        display: flex;
        align-items: flex-start;
        gap: 0.7rem;
        padding: 0.9rem 1.1rem;
        border-radius: 12px;
        margin-bottom: 0.95rem;
        font-size: 13.5px;
        line-height: 1.48;
    }}
    .ff-alert-success {{
        background: {t['success_bg']};
        border: 1px solid {t['success_border']};
        border-left: 4px solid {t['success']};
        color: #1F6F55;
    }}
    .ff-alert-warning {{
        background: {t['warning_bg']};
        border: 1px solid {t['warning_border']};
        border-left: 4px solid {t['warning']};
        color: #8F611D;
    }}
    .ff-alert-error {{
        background: {t['error_bg']};
        border: 1px solid {t['error_border']};
        border-left: 4px solid {t['error']};
        color: #9A3B47;
    }}
    .ff-alert-info {{
        background: {t['info_bg']};
        border: 1px solid {t['info_border']};
        border-left: 4px solid {t['info']};
        color: var(--ff-text-primary);
    }}

    /* Approval Card Header & Metadata Grid */
    .ff-approval-head {{
        border-left: 4px solid var(--ff-primary);
        padding-left: 0.95rem;
        margin-bottom: 0.8rem;
    }}
    .ff-cp-meta-grid {{
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 0.65rem;
        margin-top: 0.65rem;
        background: var(--ff-bg-chart);
        border: 1px solid var(--ff-divider);
        border-radius: 10px;
        padding: 0.65rem 0.8rem;
    }}
    .ff-cp-meta-item {{
        min-width: 0;
    }}
    .ff-cp-meta-lbl {{
        font-size: 11px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: var(--ff-text-muted);
        margin-bottom: 0.15rem;
    }}
    .ff-cp-meta-val {{
        font-size: 12.5px;
        font-weight: 600;
        color: var(--ff-text-primary);
        word-break: break-word;
    }}
    .ff-cp-locked {{
        background: {t['success_bg']};
        border: 1px solid {t['success_border']};
        border-radius: 10px;
        padding: 0.6rem 0.9rem;
        font-size: 13px;
        color: #1F6F55;
        display: flex;
        align-items: center;
        gap: 0.55rem;
        margin-top: 0.5rem;
    }}

    /* Integration Flow Diagram */
    .ff-flow-grid {{
        display: grid;
        grid-template-columns: 1.2fr 0.22fr 1.25fr 0.22fr 1.2fr;
        align-items: center;
        gap: 0.45rem;
        margin: 0.55rem 0 0.3rem 0;
    }}
    .ff-flow-box {{
        background: var(--ff-bg-chart);
        border: 1px solid var(--ff-border);
        border-radius: 12px;
        padding: 0.85rem 0.95rem;
        font-size: 13px;
        color: var(--ff-text-primary);
        line-height: 1.48;
    }}
    .ff-flow-arrow {{
        text-align: center;
        font-size: 1.35rem;
        color: var(--ff-primary);
        font-weight: 700;
    }}

    /* Empty State Component */
    .ff-empty-state {{
        background: var(--ff-bg-card);
        border: 1px dashed var(--ff-soft-lavender);
        border-radius: var(--ff-radius-card);
        padding: 2rem 1.5rem;
        text-align: center;
        margin: 0.75rem 0;
    }}
    .ff-empty-icon {{
        width: 48px;
        height: 48px;
        border-radius: 50%;
        background: var(--ff-pale-lavender);
        display: inline-flex;
        align-items: center;
        justify-content: center;
        margin-bottom: 0.75rem;
    }}
    .ff-empty-title {{
        font-size: 15px;
        font-weight: 600;
        color: var(--ff-text-primary);
        margin-bottom: 0.3rem;
    }}
    .ff-empty-msg {{
        font-size: 13px;
        color: var(--ff-text-secondary);
        max-width: 520px;
        margin: 0 auto;
    }}

    /* Responsive adjustments */
    @media (max-width: 1120px) {{
        .ff-stepper {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        .ff-cp-meta-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
        .ff-flow-grid {{ grid-template-columns: 1fr; }}
    }}
    </style>
    """


def clean_html(html: str) -> str:
    """Strip leading indentation and blank lines so CommonMark never parses nested HTML as code blocks."""
    return "".join(line.strip() for line in html.splitlines() if line.strip())


def inject_global_theme() -> None:
    """Inject centralized Soft Blue & Lavender CSS once at app startup."""
    st.markdown(get_global_css(), unsafe_allow_html=True)


# =============================================================================
# 3. REUSABLE STANDARDIZED COMPONENTS
# =============================================================================
def short_ts(ts: str) -> str:
    if not ts:
        return "Chưa phê duyệt"
    return ts.replace("T", " ")[:19] + " UTC"


def _selected_run_timestamp(snap: Dict[str, Any]) -> str:
    """Return timestamp strictly from the selected run in latest_run_state.json."""
    ts = snap.get("run_updated_at") or ""
    if ts:
        return short_ts(ts)
    return "Chưa cập nhật"


def render_status_badge(text: str, tone: str = "") -> str:
    """Status Badge component using semantic business status colors and standardized Vietnamese labels."""
    up = str(text).upper()
    if not tone:
        if up in {"APPROVED", "RELEASED", "VALID", "VALIDATED", "COMPLETED", "ACHIEVED", "PASS", "0 FAN-OUT"}:
            tone = "b-success"
        elif up in {"PENDING", "PENDING APPROVAL", "STALE", "DRAFT – NOT APPROVED", "DRAFT_NOT_APPROVED", "BELOW_TARGET"} or up.startswith("STOPPED_AT"):
            tone = "b-warning"
        elif up in {"REJECTED", "INVALID", "FAILED", "HALTED_ON_ERROR"}:
            tone = "b-error"
        elif up in {"VERIFIED", "INFO"}:
            tone = "b-lavender"
        else:
            tone = "b-info"
    display_text = translate_status_vi(text)
    return f'<span class="ff-badge {tone}" title="{text}">{display_text}</span>'


def render_page_header(title: str, subtitle: str, snap: Dict[str, Any]) -> None:
    """Top Dashboard Header with strictly ONE report status badge and same-run Run ID & timestamp."""
    run_id = snap.get("run_id") or "Chưa có"
    run_short = run_id if len(run_id) <= 24 else f"{run_id[:16]}…{run_id[-6:]}"
    last_upd = _selected_run_timestamp(snap)
    single_status_badge = render_status_badge(snap["report_release_state"])
    st.markdown(
        clean_html(
            f"""
            <div class="ff-topbar">
                <div>
                    <h1 class="ff-topbar-title">{title}</h1>
                    <p class="ff-topbar-sub">{subtitle}</p>
                </div>
                <div class="ff-meta-pills">
                    <span class="ff-meta-pill" title="Phiên chạy chính thức của hệ thống"><b>PHIÊN CHẠY CHÍNH THỨC</b></span>
                    <span class="ff-meta-pill" title="{run_id}"><span class="ff-meta-dot"></span>Mã phiên: <b>{run_short}</b></span>
                    <span class="ff-meta-pill">Cập nhật: <b>{last_upd}</b></span>
                    {single_status_badge}
                </div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def render_section_header(title: str, subtitle: str = "", badge_html: str = "") -> None:
    """Section Header component (Inter SemiBold 19px)."""
    sub_html = f'<p class="ff-section-sub">{subtitle}</p>' if subtitle else ""
    st.markdown(
        clean_html(
            f"""
            <div class="ff-section-head">
                <div>
                    <h2 class="ff-section-title">{title}</h2>
                    {sub_html}
                </div>
                <div>{badge_html}</div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    sub: str,
    icon_name: str = "bar-chart",
    badge_html: str = "",
) -> None:
    """KPI Card: white surface, #E1E5EF border, 14px radius, circular Pale Lavender Lucide icon, bold Navy value."""
    icon_svg = render_lucide_svg(icon_name, color=DESIGN_TOKENS["primary"], size=18)
    st.markdown(
        clean_html(
            f"""
            <div class="ff-kpi-card">
                <div class="ff-kpi-top">
                    <span class="ff-kpi-icon-circle">{icon_svg}</span>
                    <span class="ff-kpi-label">{label}</span>
                </div>
                <div class="ff-kpi-value" title="{value}">{value}</div>
                <div class="ff-kpi-sub">{sub} {badge_html}</div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


@contextmanager
def render_chart_container(title: str, subtitle: str = "", footnote: str = "") -> Iterator[None]:
    """Unified white card container for interactive and static charts."""
    with st.container(border=True):
        st.markdown(f'<div class="ff-panel-title">{title}</div>', unsafe_allow_html=True)
        if subtitle:
            st.markdown(f'<div class="ff-panel-sub">{subtitle}</div>', unsafe_allow_html=True)
        yield
        if footnote:
            st.caption(footnote)


def render_data_table(
    df: Optional[pd.DataFrame],
    title: str = "",
    subtitle: str = "",
    caption: str = "",
    empty_message: str = "Chưa có dữ liệu bảng để hiển thị.",
) -> None:
    """Unified Data Table component inside a white bordered card."""
    with st.container(border=True):
        if title:
            st.markdown(f'<div class="ff-panel-title">{title}</div>', unsafe_allow_html=True)
        if subtitle:
            st.markdown(f'<div class="ff-panel-sub">{subtitle}</div>', unsafe_allow_html=True)
        if df is None or df.empty:
            render_empty_state(title or "Không có dữ liệu", empty_message)
        else:
            st.dataframe(df, width="stretch", hide_index=True)
        if caption:
            st.caption(caption)


def render_pipeline_stepper(snap: Dict[str, Any]) -> None:
    """Horizontal 5-step HITL Pipeline Stepper synced 100% with verified governance state (zero raw HTML)."""
    prog = snap["progress"]
    cards_html: List[str] = []
    for cp in CHECKPOINT_ORDER:
        cstate = snap["hitl_states"].get(cp, {})
        st_val = cstate.get("status", "PENDING")
        cls = (
            "ff-step-approved"
            if st_val == "APPROVED"
            else (
                "ff-step-rejected"
                if st_val == "REJECTED"
                else ("ff-step-stale" if st_val == "STALE" else "ff-step-pending")
            )
        )
        name = CHECKPOINT_NAMES_VI[cp]
        desc = CHECKPOINT_SHORT_SUB_VI[cp]
        time_line = (
            f"Đã duyệt: {short_ts(cstate.get('timestamp', ''))}"
            if st_val == "APPROVED"
            else (
                f"Từ chối: {short_ts(cstate.get('timestamp', ''))}"
                if st_val == "REJECTED"
                else (
                    "Cần chạy lại (STALE)"
                    if st_val == "STALE"
                    else "Đang chờ người dùng phê duyệt"
                )
            )
        )
        cards_html.append(
            clean_html(
                f"""
                <div class="ff-step {cls}">
                    <div class="ff-step-head">
                        <span class="ff-step-id">{cp}</span>
                        {render_status_badge(st_val)}
                    </div>
                    <div class="ff-step-name">{name}</div>
                    <div class="ff-step-time">{desc}</div>
                    <div class="ff-step-time" style="margin-top:0.3rem;">{time_line}</div>
                </div>
                """
            )
        )

    stepper_html = clean_html(
        f"""
        <div class="ff-panel">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
                <div>
                    <div class="ff-panel-title">Tiến độ quy trình và kiểm duyệt của con người (CP1 – CP5)</div>
                    <div class="ff-panel-sub" style="margin-bottom:0;">{prog['stage_label']} · Đồng bộ trực tiếp với bộ kiểm soát phê duyệt</div>
                </div>
                <div>{render_status_badge(f"{prog['approved_checkpoints']}/{prog['total_checkpoints']} Đã phê duyệt ({prog['percent']}%)", "b-lavender")}</div>
            </div>
            <div class="ff-stepper">{''.join(cards_html)}</div>
        </div>
        """
    )
    st.markdown(stepper_html, unsafe_allow_html=True)
    st.progress(prog["percent"] / 100.0)


def render_approval_card_header(
    cp: str,
    description: str,
    cstate: Dict[str, Any],
    doc_name: str,
    summary_txt: str,
) -> None:
    """Standardized Modern BI Checkpoint Card header with clean 4-column metadata grid (zero raw HTML)."""
    st_val = cstate.get("status", "PENDING")
    border_color = (
        DESIGN_TOKENS["success"]
        if st_val == "APPROVED"
        else (DESIGN_TOKENS["error"] if st_val == "REJECTED" else DESIGN_TOKENS["warning"])
    )
    approver_txt = cstate.get("approver") or "Chưa phê duyệt"
    ts_txt = short_ts(cstate.get("timestamp", "")) if st_val in {"APPROVED", "REJECTED", "STALE"} else "Chưa phê duyệt"
    reason_txt = cstate.get("reason") or "Chưa có ghi chú."
    stage_ver = int(cstate.get("stage_version") or 1)
    display_desc = CHECKPOINT_NAMES_VI.get(cp, description)

    card_html = clean_html(
        f"""
        <div class="ff-approval-head" style="border-left-color:{border_color};">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
                <span style="font-size:15.5px; font-weight:700; color:{DESIGN_TOKENS['text_primary']};">{cp} — {display_desc} <span style="font-size:12px;font-weight:600;color:{DESIGN_TOKENS['primary']};">(v{stage_ver})</span></span>
                {render_status_badge(st_val)}
            </div>
            <div style="font-size:13.5px; color:{DESIGN_TOKENS['text_primary']}; margin-top:0.4rem;">{summary_txt}</div>
            <div class="ff-cp-meta-grid">
                <div class="ff-cp-meta-item">
                    <div class="ff-cp-meta-lbl">Điểm kiểm duyệt / Phiên bản</div>
                    <div class="ff-cp-meta-val">{cp} · Phiên bản kết quả v{stage_ver}</div>
                </div>
                <div class="ff-cp-meta-item">
                    <div class="ff-cp-meta-lbl">Người thực hiện</div>
                    <div class="ff-cp-meta-val">{approver_txt}</div>
                </div>
                <div class="ff-cp-meta-item">
                    <div class="ff-cp-meta-lbl">Thời gian ghi nhận</div>
                    <div class="ff-cp-meta-val">{ts_txt}</div>
                </div>
                <div class="ff-cp-meta-item">
                    <div class="ff-cp-meta-lbl">Tài liệu cần duyệt</div>
                    <div class="ff-cp-meta-val"><code>{doc_name}</code></div>
                </div>
            </div>
            <div style="font-size:12.5px; color:{DESIGN_TOKENS['text_secondary']}; margin-top:0.45rem;"><i>Ghi chú / Lý do gần nhất: {reason_txt}</i></div>
        </div>
        """
    )
    st.markdown(card_html, unsafe_allow_html=True)


def render_locked_approval_notice(cp: str, approver: str, timestamp: str, run_id: str) -> None:
    """Read-only locked confirmation bar displayed when a checkpoint is already APPROVED."""
    icon_svg = render_lucide_svg("shield-check", color=DESIGN_TOKENS["success"], size=17)
    st.markdown(
        clean_html(
            f"""
            <div class="ff-cp-locked">
                <span style="flex-shrink:0;">{icon_svg}</span>
                <span><b>Điểm kiểm duyệt {cp} đã được phê duyệt hợp lệ</b> bởi <b>{approver or 'Người dùng'}</b> lúc <code>{short_ts(timestamp)}</code> (Mã phiên: <code>{run_id or 'Chưa có'}</code>). Nút Phê duyệt và Từ chối đã được khóa để chống ghi trùng lịch sử.</span>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def render_empty_state(title: str, message: str, icon_name: str = "info") -> None:
    """Standardized Empty State placeholder."""
    icon_svg = render_lucide_svg(icon_name, color=DESIGN_TOKENS["primary"], size=22)
    st.markdown(
        clean_html(
            f"""
            <div class="ff-empty-state">
                <div class="ff-empty-icon">{icon_svg}</div>
                <div class="ff-empty-title">{title}</div>
                <div class="ff-empty-msg">{message}</div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )


def render_alert_message(message: str, tone: str = "info", title: str = "") -> None:
    """Standardized Alert Message component (success, warning, error, info)."""
    tone_clean = tone if tone in {"success", "warning", "error", "info"} else "info"
    icon_map = {
        "success": ("check-circle", DESIGN_TOKENS["success"]),
        "warning": ("alert-triangle", DESIGN_TOKENS["warning"]),
        "error": ("alert-triangle", DESIGN_TOKENS["error"]),
        "info": ("info", DESIGN_TOKENS["info"]),
    }
    icon_name, icon_color = icon_map[tone_clean]
    icon_svg = render_lucide_svg(icon_name, color=icon_color, size=18)
    title_html = f"<strong>{title}</strong> — " if title else ""
    st.markdown(
        clean_html(
            f"""
            <div class="ff-alert ff-alert-{tone_clean}">
                <span style="flex-shrink:0; margin-top:2px;">{icon_svg}</span>
                <div>{title_html}{message}</div>
            </div>
            """
        ),
        unsafe_allow_html=True,
    )
