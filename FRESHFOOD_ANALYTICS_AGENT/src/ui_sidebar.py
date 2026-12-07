"""Modern BI Enterprise Sidebar component for FRESHFOOD_ANALYTICS_AGENT.

Design Style: MODERN BI DASHBOARD – SOFT BLUE & LAVENDER (tokens from ``src/ui_theme.py``).
Features:
- Expanded width 288px (#FFFFFF surface, 1px #DCE1EB divider, zero horizontal scroll).
- True icon-only collapsed rail mode (78px) with top-right collapse/expand toggle and
  hover tooltips showing each page name.
- 44x44px FreshFood leaf logo badge in Primary Indigo gradient (#7078B8 -> #5962A6).
- 4 clearly separated menu groups & 11 items using crisp Lucide SVG line icons
  rendered via CSS ``mask-image`` (ZERO emojis, smooth 175ms transitions).
- Default (#FFFFFF / #26334B / #5962A6 icon), Hover (#F2F1FA / #5962A6), Active (#E5E4F5 /
  #5962A6 + left #5962A6 indicator, border-radius 10px, Inter Medium/SemiBold).
- Compact bottom System Status block showing live status dot, Pipeline Status, and
  shortened Run ID directly from verified backend snapshot.
"""

from __future__ import annotations

import urllib.parse
from typing import Any, Dict, List, Optional, Tuple

import streamlit as st

from src.config import PipelineConfig
from src.demo_controller import DemoController
from src.localization_vi import (
    MENU_GROUP_LABELS_VI,
    MENU_LABELS_VI,
    SIDEBAR_BRAND_SUBTITLE_VI,
    translate_status_vi,
)
from src.ui_demo import ENV_DEMO, ENV_PRODUCTION, enter_demo_mode, exit_demo_mode
from src.ui_theme import DESIGN_TOKENS, clean_html

# 4 Menu Groups & 11 Standardized Vietnamese Navigation Items + Lucide icon names
SIDEBAR_NAV_GROUPS: List[Tuple[str, List[Tuple[str, str, str]]]] = [
    (
        MENU_GROUP_LABELS_VI["overview"],
        [
            ("overview", "layout-dashboard", MENU_LABELS_VI["overview"]),
        ],
    ),
    (
        MENU_GROUP_LABELS_VI["data"],
        [
            ("ingestion", "database", MENU_LABELS_VI["ingestion"]),
            ("profiling", "scan-search", MENU_LABELS_VI["profiling"]),
            ("cleaning", "brush-cleaning", MENU_LABELS_VI["cleaning"]),
            ("integration", "git-merge", MENU_LABELS_VI["integration"]),
        ],
    ),
    (
        MENU_GROUP_LABELS_VI["analytics"],
        [
            ("eda", "chart-no-axes-combined", MENU_LABELS_VI["eda"]),
            ("kpi", "target", MENU_LABELS_VI["kpi"]),
            ("diagnostic", "microscope", MENU_LABELS_VI["diagnostic"]),
        ],
    ),
    (
        MENU_GROUP_LABELS_VI["governance"],
        [
            ("approval", "clipboard-check", MENU_LABELS_VI["approval"]),
            ("reports", "file-text", MENU_LABELS_VI["reports"]),
            ("history", "history", MENU_LABELS_VI["history"]),
        ],
    ),
]

SIDEBAR_PAGE_IDS: List[str] = [
    page_id for _, items in SIDEBAR_NAV_GROUPS for page_id, _, _ in items
]

# Crisp Lucide 24x24 stroke icons (stroke-width="1.85", round caps/joins)
LUCIDE_SVG_INNER: Dict[str, str] = {
    "layout-dashboard": (
        '<rect width="7" height="9" x="3" y="3" rx="1.5"/>'
        '<rect width="7" height="5" x="14" y="3" rx="1.5"/>'
        '<rect width="7" height="9" x="14" y="12" rx="1.5"/>'
        '<rect width="7" height="5" x="3" y="16" rx="1.5"/>'
    ),
    "database": (
        '<ellipse cx="12" cy="5" rx="9" ry="3"/>'
        '<path d="M3 5V19A9 3 0 0 0 21 19V5"/>'
        '<path d="M3 12A9 3 0 0 0 21 12"/>'
    ),
    "scan-search": (
        '<path d="M3 7V5a2 2 0 0 1 2-2h2"/>'
        '<path d="M17 3h2a2 2 0 0 1 2 2v2"/>'
        '<path d="M21 17v2a2 2 0 0 1-2 2h-2"/>'
        '<path d="M7 21H5a2 2 0 0 1-2-2v-2"/>'
        '<circle cx="12" cy="12" r="3"/>'
        '<path d="m16 16-1.9-1.9"/>'
    ),
    "brush-cleaning": (
        '<path d="m16 22-1-4"/>'
        '<path d="M19 13.99a1 1 0 0 0 1-1V12a2 2 0 0 0-2-2h-3a1 1 0 0 1-1-1V4a2 2 0 0 0-4 0v5a1 1 0 0 1-1 1H6a2 2 0 0 0-2 2v.99a1 1 0 0 0 1 1"/>'
        '<path d="M5 14h14l1.973 6.767A1 1 0 0 1 20 22H4a1 1 0 0 1-.973-1.233z"/>'
        '<path d="m8 22 1-4"/>'
    ),
    "git-merge": (
        '<circle cx="18" cy="18" r="3"/>'
        '<circle cx="6" cy="6" r="3"/>'
        '<path d="M6 21V9a9 9 0 0 0 9 9"/>'
    ),
    "chart-no-axes-combined": (
        '<path d="M12 16v5"/>'
        '<path d="M16 14v7"/>'
        '<path d="M20 10v11"/>'
        '<path d="m22 3-8.646 8.646a.5.5 0 0 1-.708 0L9.354 8.354a.5.5 0 0 0-.707 0L2 15"/>'
        '<path d="M4 18v3"/>'
        '<path d="M8 14v7"/>'
    ),
    "target": (
        '<circle cx="12" cy="12" r="10"/>'
        '<circle cx="12" cy="12" r="6"/>'
        '<circle cx="12" cy="12" r="2"/>'
    ),
    "microscope": (
        '<path d="M6 18h8"/>'
        '<path d="M3 22h18"/>'
        '<path d="M14 22a7 7 0 1 0 0-14h-1"/>'
        '<path d="M9 14h2"/>'
        '<path d="M9 12a2 2 0 0 1-2-2V6h6v4a2 2 0 0 1-2 2Z"/>'
        '<path d="M12 6V3a1 1 0 0 0-1-1H9a1 1 0 0 0-1 1v3"/>'
    ),
    "clipboard-check": (
        '<rect width="8" height="4" x="8" y="2" rx="1" ry="1"/>'
        '<path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/>'
        '<path d="m9 14 2 2 4-4"/>'
    ),
    "file-text": (
        '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/>'
        '<path d="M14 2v4a2 2 0 0 0 2 2h4"/>'
        '<path d="M10 9H8"/>'
        '<path d="M16 13H8"/>'
        '<path d="M16 17H8"/>'
    ),
    "history": (
        '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/>'
        '<path d="M3 3v5h5"/>'
        '<path d="M12 7v5l4 2"/>'
    ),
    "panel-left-close": (
        '<rect width="18" height="18" x="3" y="3" rx="2"/>'
        '<path d="M9 3v18"/>'
        '<path d="m16 15-3-3 3-3"/>'
    ),
    "panel-left-open": (
        '<rect width="18" height="18" x="3" y="3" rx="2"/>'
        '<path d="M9 3v18"/>'
        '<path d="m14 9 3 3-3 3"/>'
    ),
    "lock": (
        '<rect width="18" height="11" x="3" y="11" rx="2" ry="2"/>'
        '<path d="M7 11V7a5 5 0 0 1 10 0v4"/>'
    ),
}


def _svg_data_uri(icon_name: str) -> str:
    inner = LUCIDE_SVG_INNER[icon_name]
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
        'fill="none" stroke="black" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
        f"{inner}</svg>"
    )
    encoded = urllib.parse.quote(svg, safe="")
    return f"url(\"data:image/svg+xml,{encoded}\")"


def _build_sidebar_css(collapsed: bool, locked_pages: Optional[set] = None) -> str:
    t = DESIGN_TOKENS
    width_px = "78px" if collapsed else "306px"
    pad_lr = "9px" if collapsed else "14px"
    toggle_icon = _svg_data_uri("panel-left-open" if collapsed else "panel-left-close")
    locked_set = locked_pages or set()
    lock_uri = _svg_data_uri("lock")

    icon_rules: List[str] = []
    for _, items in SIDEBAR_NAV_GROUPS:
        for page_id, icon_name, _ in items:
            uri = lock_uri if page_id in locked_set else _svg_data_uri(icon_name)
            extra_locked = (
                f"""
                .st-key-nav_{page_id} button {{
                    opacity: 0.62 !important;
                }}
                .st-key-nav_{page_id} button::before {{
                    background-color: {t['text_muted']} !important;
                }}
                """
                if page_id in locked_set
                else ""
            )
            icon_rules.append(
                f"""
                .st-key-nav_{page_id} button::before {{
                    -webkit-mask-image: {uri};
                    mask-image: {uri};
                }}
                {extra_locked}
                """
            )

    collapsed_nav_rules = (
        """
        [data-testid="stSidebar"] [class*="st-key-nav_"] button {
            justify-content: center !important;
            padding: 0 !important;
            gap: 0 !important;
        }
        [data-testid="stSidebar"] [class*="st-key-nav_"] button p {
            display: none !important;
        }
        """
        if collapsed
        else """
        [data-testid="stSidebar"] [class*="st-key-nav_"] button {
            justify-content: flex-start !important;
            padding: 9px 14px !important;
            gap: 12px !important;
        }
        """
    )

    return f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&subset=vietnamese&display=swap');

    /* Hide Streamlit's built-in sidebar header/collapse button so our top-right rail toggle handles expanded <-> icon-only cleanly */
    [data-testid="stSidebarHeader"],
    [data-testid="stSidebarCollapseButton"] {{
        display: none !important;
    }}

    /* Fixed-width crisp white SaaS Sidebar (306px expanded / 78px collapsed, Soft Blue & Lavender tokens) */
    section[data-testid="stSidebar"] {{
        background-color: {t['bg_card']} !important;
        border-right: 1px solid {t['border']} !important;
        min-width: {width_px} !important;
        max-width: {width_px} !important;
        width: {width_px} !important;
        transition: width 180ms ease, min-width 180ms ease, max-width 180ms ease !important;
        overflow-x: hidden !important;
        font-family: 'Inter', Arial, sans-serif !important;
    }}
    section[data-testid="stSidebar"] * {{
        font-family: 'Inter', Arial, sans-serif !important;
        box-sizing: border-box;
    }}
    section[data-testid="stSidebar"] > div:first-child {{
        padding: 0 !important;
        overflow-x: hidden !important;
        overflow-y: auto !important;
    }}
    section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {{
        padding: 16px {pad_lr} 20px {pad_lr} !important;
        overflow-x: hidden !important;
    }}
    section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{
        gap: 4px !important;
    }}
    section[data-testid="stSidebar"] [data-testid="stElementContainer"],
    section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {{
        overflow: visible !important;
        margin: 0 !important;
    }}
    section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] {{
        gap: 6px !important;
        align-items: center !important;
    }}
    section[data-testid="stSidebar"] [data-testid="stColumn"] {{
        padding: 0 !important;
        min-width: 0 !important;
    }}

    /* Brand Header (full display without early ellipsis or vertical clipping) */
    .ff-sb-brand-wrap {{
        display: flex;
        align-items: center;
        gap: 10px;
        min-width: 0;
        padding: 2px 0;
    }}
    .ff-sb-brand-text {{
        min-width: 0;
        flex: 1 1 auto;
        overflow: visible;
    }}
    .ff-sb-logo {{
        width: 42px;
        height: 42px;
        border-radius: 12px;
        background: linear-gradient(145deg, {t['secondary_indigo']} 0%, {t['primary']} 100%);
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
        box-shadow: 0 3px 10px rgba(89, 98, 166, 0.24);
    }}
    .ff-sb-logo-sm {{
        width: 42px;
        height: 42px;
        border-radius: 12px;
        background: linear-gradient(145deg, {t['secondary_indigo']} 0%, {t['primary']} 100%);
        display: flex;
        align-items: center;
        justify-content: center;
        margin: 0 auto 6px auto;
        box-shadow: 0 3px 10px rgba(89, 98, 166, 0.24);
    }}
    .ff-sb-title {{
        font-size: 13.5px;
        font-weight: 700;
        color: {t['text_primary']};
        letter-spacing: 0.01em;
        line-height: 1.4;
        margin: 0;
        padding: 0;
        white-space: nowrap;
        overflow: visible;
    }}
    .ff-sb-sub {{
        font-size: 11.5px;
        font-weight: 400;
        color: {t['text_secondary']};
        line-height: 1.45;
        margin: 2px 0 0 0;
        padding: 0;
        white-space: normal;
        overflow: visible;
    }}
    .ff-sb-divider {{
        height: 1px;
        background-color: {t['divider']};
        margin: 12px 0 8px 0;
        width: 100%;
    }}

    /* Collapse / Expand Toggle Button (top-right) */
    .st-key-sidebar_toggle button {{
        width: 32px !important;
        min-width: 32px !important;
        height: 32px !important;
        min-height: 32px !important;
        padding: 0 !important;
        border-radius: 9px !important;
        background-color: {t['bg_secondary']} !important;
        border: 1px solid {t['border']} !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        margin: {"0 auto 4px auto" if collapsed else "0 0 0 auto"} !important;
        transition: all 160ms ease !important;
        box-shadow: none !important;
    }}
    .st-key-sidebar_toggle button:hover {{
        background-color: {t['hover_lavender']} !important;
        border-color: {t['soft_lavender']} !important;
    }}
    .st-key-sidebar_toggle button::before {{
        content: "";
        width: 16px;
        height: 16px;
        display: inline-block;
        background-color: {t['primary']};
        -webkit-mask-image: {toggle_icon};
        mask-image: {toggle_icon};
        -webkit-mask-size: contain;
        mask-size: contain;
        -webkit-mask-repeat: no-repeat;
        mask-repeat: no-repeat;
        -webkit-mask-position: center;
        mask-position: center;
        transition: background-color 160ms ease;
    }}
    .st-key-sidebar_toggle button:hover::before {{
        background-color: {t['primary_dark']};
    }}
    .st-key-sidebar_toggle button p {{
        display: none !important;
    }}

    /* Group Headers (no vertical/horizontal clipping, full Vietnamese diacritic height, clear spacing) */
    .ff-sb-group-title {{
        display: block;
        font-size: 11.5px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: {t['text_muted']};
        line-height: 1.55;
        min-height: 22px;
        margin: 20px 0 9px 0;
        padding: 2px 6px 2px 10px;
        white-space: normal;
        overflow: visible;
        word-break: break-word;
    }}
    .ff-sb-group-title.ff-sb-group-first {{
        margin-top: 6px;
    }}
    .ff-sb-group-sep {{
        height: 1px;
        background-color: {t['divider']};
        margin: 10px 6px;
    }}

    /* Menu Items (45px min-height, 10px radius, Inter Medium 14.2px, crisp Lucide icon via ::before mask) */
    [data-testid="stSidebar"] [class*="st-key-nav_"] button {{
        width: 100% !important;
        height: auto !important;
        min-height: 45px !important;
        border-radius: 10px !important;
        display: flex !important;
        align-items: center !important;
        border: 1px solid transparent !important;
        box-shadow: none !important;
        transition: background-color 175ms ease, color 175ms ease, border-color 175ms ease !important;
        margin: 0 !important;
        overflow: visible !important;
    }}
    [data-testid="stSidebar"] [class*="st-key-nav_"] button > div {{
        display: flex !important;
        align-items: center !important;
        min-width: 0 !important;
        overflow: visible !important;
    }}
    [data-testid="stSidebar"] [class*="st-key-nav_"] button p {{
        font-size: 14.2px !important;
        line-height: 1.48 !important;
        color: inherit !important;
        margin: 0 !important;
        padding: 1px 0 !important;
        white-space: nowrap !important;
        overflow: visible !important;
    }}
    [data-testid="stSidebar"] [class*="st-key-nav_"] button::before {{
        content: "";
        width: 19px;
        height: 19px;
        min-width: 19px;
        display: inline-block;
        flex-shrink: 0;
        -webkit-mask-size: contain;
        mask-size: contain;
        -webkit-mask-repeat: no-repeat;
        mask-repeat: no-repeat;
        -webkit-mask-position: center;
        mask-position: center;
        transition: background-color 175ms ease;
    }}

    /* Default state: White bg, Navy text (#26334B), Indigo icon (#5962A6) */
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="secondary"],
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[data-testid="stBaseButton-secondary"] {{
        background-color: {t['bg_card']} !important;
        color: {t['text_primary']} !important;
        font-weight: 500 !important;
    }}
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="secondary"]::before,
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[data-testid="stBaseButton-secondary"]::before {{
        background-color: {t['primary']};
    }}

    /* Hover state: Soft Hover Lavender #F2F1FA, Indigo #5962A6 */
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="secondary"]:hover,
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[data-testid="stBaseButton-secondary"]:hover {{
        background-color: {t['hover_lavender']} !important;
        color: {t['primary']} !important;
    }}
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="secondary"]:hover::before,
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[data-testid="stBaseButton-secondary"]:hover::before {{
        background-color: {t['primary']};
    }}

    /* Active selected state: Pale Lavender #E5E4F5, Indigo text/icon #5962A6, left Indigo bar */
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="primary"],
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[data-testid="stBaseButton-primary"] {{
        background-color: {t['pale_lavender']} !important;
        color: {t['primary']} !important;
        font-weight: 600 !important;
        border-radius: 10px !important;
        box-shadow: inset 3.5px 0 0 {t['primary']} !important;
    }}
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="primary"]::before,
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[data-testid="stBaseButton-primary"]::before {{
        background-color: {t['primary']};
    }}
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[kind="primary"]:hover,
    [data-testid="stSidebar"] [class*="st-key-nav_"] button[data-testid="stBaseButton-primary"]:hover {{
        background-color: #DCD9F2 !important;
        color: {t['primary_dark']} !important;
    }}

    {collapsed_nav_rules}
    {''.join(icon_rules)}

    /* Sidebar Demo Mode Launcher Button */
    .st-key-sidebar_demo_toggle button {{
        width: 100% !important;
        min-height: 40px !important;
        border-radius: 10px !important;
        margin-top: 10px !important;
        background-color: {t['pale_lavender']} !important;
        border: 1px solid {t['soft_lavender']} !important;
        color: {t['primary']} !important;
        font-weight: 600 !important;
        font-size: 13.5px !important;
        transition: all 160ms ease !important;
    }}
    .st-key-sidebar_demo_toggle button:hover {{
        background-color: {t['primary']} !important;
        border-color: {t['primary']} !important;
        color: #FFFFFF !important;
    }}
    .st-key-sidebar_demo_toggle button p {{
        color: inherit !important;
        font-size: 13.5px !important;
        line-height: 1.4 !important;
        margin: 0 !important;
    }}

    /* Compact Bottom System Status Block */
    .ff-sb-footer {{
        margin-top: 20px;
        padding-top: 14px;
        border-top: 1px solid {t['divider']};
    }}
    .ff-sb-status-box {{
        background-color: {t['bg_secondary']};
        border: 1px solid {t['border']};
        border-radius: 11px;
        padding: 12px 13px;
    }}
    .ff-sb-status-top {{
        display: flex;
        align-items: center;
        gap: 8px;
        margin-bottom: 4px;
    }}
    .ff-sb-dot {{
        width: 9px;
        height: 9px;
        border-radius: 50%;
        flex-shrink: 0;
    }}
    .ff-sb-status-label {{
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        line-height: 1.45;
        color: {t['text_muted']};
    }}
    .ff-sb-status-val {{
        font-size: 12px;
        font-weight: 600;
        color: {t['text_primary']};
        line-height: 1.45;
        white-space: normal;
        word-break: break-word;
        overflow: visible;
    }}
    .ff-sb-status-run {{
        font-size: 11.5px;
        color: {t['text_secondary']};
        font-family: 'Inter', Arial, sans-serif !important;
        line-height: 1.45;
        margin-top: 3px;
        white-space: normal;
        word-break: break-word;
        overflow: visible;
    }}
    .ff-sb-footer-mini {{
        margin-top: 16px;
        padding-top: 12px;
        border-top: 1px solid {t['divider']};
        display: flex;
        justify-content: center;
    }}
    </style>
    """


def _shorten_run_id(run_id: str) -> str:
    if not run_id:
        return "N/A"
    parts = run_id.split("-")
    if len(parts) >= 4:
        return f"RUN-…-{parts[-1]}"
    return run_id[:16]


def _status_dot_color(pipeline_status: str) -> str:
    up = str(pipeline_status).upper()
    if up in {"RELEASED", "APPROVED_AWAITING_RELEASE", "COMPLETED"}:
        return DESIGN_TOKENS["success"]
    if up.startswith("STOPPED_AT") or up == "PENDING":
        return DESIGN_TOKENS["warning"]
    if "ERROR" in up or "HALT" in up or "FAIL" in up:
        return DESIGN_TOKENS["error"]
    return DESIGN_TOKENS["info"]


def render_enterprise_sidebar(
    snap: Dict[str, Any],
    prod_cfg: Optional[PipelineConfig] = None,
    page_access_map: Optional[Dict[str, Dict[str, Any]]] = None,
) -> str:
    """Render the redesigned Bonsai-inspired Enterprise SaaS Sidebar and return active page_id."""
    if "active_page" not in st.session_state or st.session_state["active_page"] not in SIDEBAR_PAGE_IDS:
        st.session_state["active_page"] = "overview"
    if "sidebar_collapsed" not in st.session_state:
        st.session_state["sidebar_collapsed"] = False
    if "app_environment" not in st.session_state:
        st.session_state["app_environment"] = ENV_PRODUCTION

    locked_pages = {
        pid for pid, info in (page_access_map or {}).items() if not info.get("allowed", True)
    }
    collapsed: bool = bool(st.session_state["sidebar_collapsed"])
    st.markdown(_build_sidebar_css(collapsed, locked_pages=locked_pages), unsafe_allow_html=True)

    leaf_svg = (
        '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="#FFFFFF" '
        'stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z"/>'
        '<path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12"/>'
        "</svg>"
    )

    with st.sidebar:
        # 1. Brand Header + Top-Right Collapse/Expand Button
        if collapsed:
            st.markdown(f'<div class="ff-sb-logo-sm" title="FRESHFOOD ANALYTICS">{leaf_svg}</div>', unsafe_allow_html=True)
            if st.button("Mở rộng thanh điều hướng", key="sidebar_toggle", help="Mở rộng thanh điều hướng"):
                st.session_state["sidebar_collapsed"] = False
                st.rerun()
        else:
            col_brand, col_toggle = st.columns([5.8, 1.0], gap="small", vertical_alignment="center")
            with col_brand:
                st.markdown(
                    clean_html(
                        f"""
                        <div class="ff-sb-brand-wrap">
                            <div class="ff-sb-logo">{leaf_svg}</div>
                            <div class="ff-sb-brand-text">
                                <div class="ff-sb-title">FRESHFOOD ANALYTICS</div>
                                <div class="ff-sb-sub">{SIDEBAR_BRAND_SUBTITLE_VI}</div>
                            </div>
                        </div>
                        """
                    ),
                    unsafe_allow_html=True,
                )
            with col_toggle:
                if st.button("Thu gọn thanh điều hướng", key="sidebar_toggle", help="Thu gọn thanh điều hướng"):
                    st.session_state["sidebar_collapsed"] = True
                    st.rerun()

        st.markdown('<div class="ff-sb-divider"></div>', unsafe_allow_html=True)

        # 2. Grouped Menu Items (4 clear groups, 11 Lucide-icon buttons)
        for group_idx, (group_title, items) in enumerate(SIDEBAR_NAV_GROUPS):
            if collapsed:
                if group_idx > 0:
                    st.markdown('<div class="ff-sb-group-sep"></div>', unsafe_allow_html=True)
            else:
                extra_cls = " ff-sb-group-first" if group_idx == 0 else ""
                st.markdown(
                    f'<div class="ff-sb-group-title{extra_cls}">{group_title}</div>',
                    unsafe_allow_html=True,
                )

            in_demo_now = (
                st.session_state.get("app_environment") == ENV_DEMO
                or bool(st.session_state.get("demo_mode_active", False))
            )
            for page_id, _, label in items:
                is_active = (not in_demo_now) and (st.session_state["active_page"] == page_id)
                is_locked = page_id in locked_pages
                if collapsed:
                    tooltip = label
                elif is_locked:
                    tooltip = f"[Đang bị khóa] {(page_access_map or {}).get(page_id, {}).get('reason', '')}"
                else:
                    tooltip = None
                if st.button(
                    label,
                    key=f"nav_{page_id}",
                    type="primary" if is_active else "secondary",
                    help=tooltip,
                    width="stretch",
                ):
                    if in_demo_now:
                        cfg_for_exit = prod_cfg or PipelineConfig.load()
                        exit_demo_mode(DemoController(cfg_for_exit), st.session_state, target_page=page_id)
                    else:
                        st.session_state["app_environment"] = ENV_PRODUCTION
                        st.session_state["demo_mode_active"] = False
                        st.session_state["active_page"] = page_id
                    try:
                        st.query_params["page"] = page_id
                    except Exception:
                        pass
                    st.rerun()

        # 3. Demo Mode Switcher Button + Compact Bottom System Status Block
        in_demo = (
            st.session_state.get("app_environment") == ENV_DEMO
            or bool(st.session_state.get("demo_mode_active", False))
        )
        demo_btn_lbl = "DEMO" if collapsed else ("Thoát Demo" if in_demo else "Chế độ trình diễn (Demo)")
        if st.button(
            demo_btn_lbl,
            key="sidebar_demo_toggle",
            help="Chuyển giữa Chế độ trình diễn cô lập và Môi trường Production",
            width="stretch",
        ):
            if in_demo:
                st.session_state["demo_exit_confirm_open"] = True
            else:
                enter_demo_mode(st.session_state, current_page=st.session_state.get("active_page", "overview"))
            st.rerun()

        prog = snap["progress"]
        status_val = prog["pipeline_status"]
        status_vi = translate_status_vi(status_val)
        dot_color = _status_dot_color(status_val)
        short_run = _shorten_run_id(snap.get("run_id", ""))
        mode_tag = "CHẾ ĐỘ TRÌNH DIỄN" if in_demo else "TRẠNG THÁI QUY TRÌNH"

        if collapsed:
            st.markdown(
                clean_html(
                    f"""
                    <div class="ff-sb-footer-mini" title="{mode_tag} | {status_vi} | {short_run}">
                        <span class="ff-sb-dot" style="background-color:{dot_color}; width:11px; height:11px;"></span>
                    </div>
                    """
                ),
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                clean_html(
                    f"""
                    <div class="ff-sb-footer">
                        <div class="ff-sb-status-box">
                            <div class="ff-sb-status-top">
                                <span class="ff-sb-dot" style="background-color:{dot_color};"></span>
                                <span class="ff-sb-status-label">{mode_tag}</span>
                            </div>
                            <div class="ff-sb-status-val">{status_vi}</div>
                            <div class="ff-sb-status-run" title="{snap.get('run_id', '')}">Mã phiên: {short_run}</div>
                        </div>
                    </div>
                    """
                ),
                unsafe_allow_html=True,
            )

    return st.session_state["active_page"]
