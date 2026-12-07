"""Pytest suite verifying Streamlit UI Service, Backend-Frontend consistency, multi-file upload, HITL, DOCX export & AppTest rendering."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.config import CANONICAL_TRANSACTION_COLUMNS, PipelineConfig
from src.data_preparation import compute_sha256
from src.hitl_controller import HITLCheckpointError
from src.ui_service import (
    DOCX_AVAILABLE,
    export_markdown_to_docx_bytes,
    inspect_uploaded_csv_files,
    load_dashboard_snapshot,
    submit_hitl_decision,
)


def test_35_ui_snapshot_matches_real_production_backend_and_syncs_hitl():
    """Verify live dashboard snapshot matches verified backend outputs and syncs 100% with HITLController."""
    from src.hitl_controller import HITLController

    cfg = PipelineConfig.load()
    hitl = HITLController(cfg.logs_dir)
    expected_states = hitl.get_all_states()
    snap = load_dashboard_snapshot(cfg)

    assert snap["data_version"] == "64c2fc05b37b0a8c053daf85df3f325f5e1e7a90b336fd45967260f8e8e6d652"
    for cp in ("CP1", "CP2", "CP3", "CP4", "CP5"):
        assert snap["hitl_states"][cp]["status"] == expected_states[cp]["status"]

    # Dashboard KPI figures MUST match backend kpi_summary.csv exactly
    assert snap["kpi_map"]["total_revenue"]["value"] == "11885129350"
    assert snap["kpi_map"]["total_gross_profit"]["value"] == "2317100698"
    assert snap["kpi_map"]["gross_margin_total"]["value"] == "0.194958"
    assert snap["kpi_map"]["target_achievement_rate"]["value"] == "0.968528"
    assert snap["reconciliation"]["clean_rows"] == 45120
    assert snap["reconciliation"]["quarantine_rows"] == 2880
    assert snap["reconciliation"]["duplicate_rows"] == 480

    # Progress MUST reflect exact approved count from HITLController (never overstated)
    expected_approved = sum(1 for cp in ("CP1", "CP2", "CP3", "CP4", "CP5") if expected_states[cp]["status"] == "APPROVED")
    assert snap["progress"]["approved_checkpoints"] == expected_approved
    if expected_states["CP5"]["status"] == "PENDING":
        assert snap["progress"]["percent"] == 80
        assert snap["report_release_state"] == "DRAFT – NOT APPROVED"


def test_35b_cp5_pending_progress_never_reports_100_or_approved_on_isolated_fixture(synthetic_env):
    """Guarantee CP5=PENDING displays 4/5 (80%), never 100% and never APPROVED."""
    from src.pipeline_orchestrator import PipelineOrchestrator

    cfg = synthetic_env["config"]
    orch = PipelineOrchestrator(cfg)
    r1 = orch.run(generate_charts=False)
    ver = r1["data_version"]
    orch.hitl.approve("CP1", "Tester", "OK", r1["run_id"], ver)
    r2 = orch.run(generate_charts=False)
    orch.hitl.approve("CP2", "Tester", "OK", r2["run_id"], ver)
    r3 = orch.run(generate_charts=False)
    orch.hitl.approve("CP3", "Tester", "OK", r3["run_id"], ver)
    r4 = orch.run(generate_charts=False)
    orch.hitl.approve("CP4", "Tester", "OK", r4["run_id"], ver)
    r5 = orch.run(generate_charts=False)

    assert r5["pipeline_status"] == "STOPPED_AT_CP5"
    snap = load_dashboard_snapshot(cfg)
    assert snap["hitl_states"]["CP5"]["status"] == "PENDING"
    assert snap["progress"]["approved_checkpoints"] == 4
    assert snap["progress"]["percent"] == 80
    assert snap["progress"]["percent"] < 100
    assert snap["report_release_state"] == "DRAFT – NOT APPROVED"


def test_36_ui_multi_file_upload_validates_valid_empty_invalid_without_touching_raw(synthetic_env, tmp_path: Path):
    cfg = synthetic_env["config"]
    data_dir = synthetic_env["data_dir"]
    before_hashes = {fn: compute_sha256(data_dir / fn) for fn in synthetic_env["csv_files"]}

    valid_csv = (",".join(CANONICAL_TRANSACTION_COLUMNS) + "\nR1,2025-07-01,U001,P001,C001,STORE,1,20000,12000,0.0,COMPLETED,5\n").encode("utf-8-sig")
    empty_csv = b""
    bad_schema_csv = b"col_x,col_y\n1,2\n"

    staging = tmp_path / "isolated_uploads"
    results = inspect_uploaded_csv_files(
        [
            ("valid_batch.csv", valid_csv),
            ("empty_file.csv", empty_csv),
            ("wrong_schema.csv", bad_schema_csv),
        ],
        config=cfg,
        staging_dir=staging,
    )
    by_name = {r["filename"]: r for r in results}
    assert by_name["valid_batch.csv"]["status"] == "VALID"
    assert by_name["valid_batch.csv"]["rows"] == 1
    assert by_name["empty_file.csv"]["status"] == "INVALID"
    assert "rỗng" in by_name["empty_file.csv"]["errors"].lower()
    assert by_name["wrong_schema.csv"]["status"] == "INVALID"
    assert "schema_mapping" in by_name["wrong_schema.csv"]["errors"]

    # Raw/reference source files MUST remain completely unmodified
    after_hashes = {fn: compute_sha256(data_dir / fn) for fn in synthetic_env["csv_files"]}
    assert before_hashes == after_hashes


def test_37_ui_hitl_submit_approve_and_reject_on_isolated_fixture(synthetic_env):
    cfg = synthetic_env["config"]
    d1 = submit_hitl_decision(cfg, "CP1", "APPROVE", "UI_Reviewer", "CP1 valid", "R-UI-1", "hash_v1")
    assert d1["status"] == "APPROVED"

    # Rejecting without reason must fail
    with pytest.raises(HITLCheckpointError):
        submit_hitl_decision(cfg, "CP2", "REJECT", "UI_Reviewer", "", "R-UI-1", "hash_v1")

    d2 = submit_hitl_decision(cfg, "CP2", "REJECT", "UI_Reviewer", "Need quarantine check", "R-UI-1", "hash_v1")
    assert d2["status"] == "REJECTED"

    snap = load_dashboard_snapshot(cfg)
    assert snap["hitl_states"]["CP1"]["status"] == "APPROVED"
    assert snap["hitl_states"]["CP2"]["status"] == "REJECTED"
    assert snap["hitl_states"]["CP5"]["status"] == "PENDING"
    assert len(snap["hitl_history"]) >= 2


def test_38_ui_report_docx_and_markdown_export_matches_release_state():
    cfg = PipelineConfig.load()
    snap = load_dashboard_snapshot(cfg)
    md = snap["reports"]["final_report"]
    assert md is not None
    if snap["report_release_state"] == "RELEASED":
        assert "RELEASED" in md
    else:
        assert "DRAFT – NOT APPROVED" in md

    if DOCX_AVAILABLE:
        docx_bytes = export_markdown_to_docx_bytes(md)
        assert docx_bytes is not None
        assert docx_bytes[:2] == b"PK"  # valid OpenXML .docx archive
        assert len(docx_bytes) > 5000


def test_39_streamlit_apptest_renders_all_11_pages_without_exception_and_preserves_hitl_state():
    """Render all 11 redesigned SaaS sidebar button pages via Streamlit AppTest with zero exceptions."""
    cfg = PipelineConfig.load()
    before_states = load_dashboard_snapshot(cfg)["hitl_states"]

    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=25)
    at.run()
    assert not at.exception

    # Must NOT use default Streamlit radio button for main sidebar menu
    assert len(at.sidebar.radio) == 0
    nav_buttons = [b for b in at.sidebar.button if b.key and b.key.startswith("nav_")]
    assert len(nav_buttons) == 11

    nav_keys = [b.key for b in nav_buttons]
    for key in nav_keys:
        btn = next(b for b in at.sidebar.button if b.key == key)
        btn.click().run()
        assert not at.exception, f"Exception on page button '{key}': {at.exception}"

    # Verify rendering all 11 pages did NOT mutate any recorded HITL state!
    after_states = load_dashboard_snapshot(cfg)["hitl_states"]
    assert after_states == before_states


def test_40_sidebar_collapse_expand_and_lucide_labels_no_emoji():
    """Verify Bonsai-style SaaS sidebar has exact 11 emoji-free Lucide nav items and working collapse/expand toggle."""
    from src.ui_sidebar import SIDEBAR_NAV_GROUPS

    cfg = PipelineConfig.load()
    before_states = load_dashboard_snapshot(cfg)["hitl_states"]

    expected_groups = [
        "TỔNG QUAN",
        "DỮ LIỆU & CHẤT LƯỢNG",
        "PHÂN TÍCH & CHỈ SỐ KINH DOANH",
        "QUẢN TRỊ & BÁO CÁO",
    ]
    assert [g for g, _ in SIDEBAR_NAV_GROUPS] == expected_groups

    expected_labels = [
        "Tổng quan",
        "Tiếp nhận dữ liệu",
        "Khảo sát dữ liệu",
        "Làm sạch dữ liệu",
        "Tích hợp dữ liệu",
        "Phân tích khám phá dữ liệu",
        "Bảng điều khiển chỉ số KPI",
        "Phân tích chẩn đoán",
        "Phê duyệt của con người",
        "Báo cáo",
        "Lịch sử chạy hệ thống",
    ]

    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=25)
    at.run()
    assert not at.exception
    assert at.session_state["sidebar_collapsed"] is False

    # Confirm exact 11 labels with ZERO emojis (all chars must be Latin/Vietnamese letters, spaces, or ASCII)
    nav_buttons = [b for b in at.sidebar.button if b.key and b.key.startswith("nav_")]
    assert [b.label for b in nav_buttons] == expected_labels
    for lbl in expected_labels:
        assert all(ord(ch) < 0x2000 for ch in lbl), f"Unexpected symbol/emoji in sidebar label: {lbl!r}"

    # Collapse sidebar into icon-only mode via top-right toggle button
    toggle_btn = next(b for b in at.sidebar.button if b.key == "sidebar_toggle")
    toggle_btn.click().run()
    assert not at.exception
    assert at.session_state["sidebar_collapsed"] is True

    # In collapsed mode, all 11 buttons remain clickable with tooltips and navigate cleanly
    collapsed_nav_buttons = [b for b in at.sidebar.button if b.key and b.key.startswith("nav_")]
    assert len(collapsed_nav_buttons) == 11
    for b, lbl in zip(collapsed_nav_buttons, expected_labels):
        assert b.help == lbl

    kpi_btn = next(b for b in at.sidebar.button if b.key == "nav_kpi")
    kpi_btn.click().run()
    assert not at.exception
    assert at.session_state["active_page"] == "kpi"
    assert at.session_state["sidebar_collapsed"] is True

    # Expand sidebar back to full mode
    expand_btn = next(b for b in at.sidebar.button if b.key == "sidebar_toggle")
    expand_btn.click().run()
    assert not at.exception
    assert at.session_state["sidebar_collapsed"] is False
    assert at.session_state["active_page"] == "kpi"

    # Verify HITL state was never mutated
    after_states = load_dashboard_snapshot(cfg)["hitl_states"]
    assert after_states == before_states


def test_41_soft_blue_lavender_design_system_tokens_and_zero_legacy_green():
    """Verify centralized Soft Blue & Lavender Design Tokens, Inter font, and zero legacy green accents."""
    from src.ui_theme import DESIGN_TOKENS, get_global_css

    expected_tokens = {
        "bg_main": "#EEF1F7",
        "bg_secondary": "#F5F6FA",
        "bg_card": "#FFFFFF",
        "bg_chart": "#F8F9FC",
        "primary": "#5962A6",
        "secondary_indigo": "#7078B8",
        "lavender": "#8585C7",
        "soft_lavender": "#B8B5E3",
        "pale_lavender": "#E5E4F5",
        "text_primary": "#26334B",
        "text_secondary": "#8490A5",
        "text_muted": "#A0A9B9",
        "border": "#DCE1EB",
        "divider": "#E7EAF1",
        "success": "#2D9B78",
        "warning": "#D69B45",
        "error": "#D96C78",
        "info": "#6677B9",
    }
    for key, hex_val in expected_tokens.items():
        assert DESIGN_TOKENS[key].upper() == hex_val

    css = get_global_css()
    assert "Inter" in css
    assert "vietnamese" in css

    # Ensure zero legacy green primary theme colors remain in any UI file
    root = Path(__file__).resolve().parent.parent
    ui_files = [
        root / "app.py",
        root / "src" / "ui_theme.py",
        root / "src" / "ui_sidebar.py",
        root / "src" / "ui_charts.py",
        root / ".streamlit" / "config.toml",
    ]
    legacy_greens = ("#15803D", "#166534", "#EAF7EE", "#F5F8F6", "#DCFCE7")
    for p in ui_files:
        text = p.read_text(encoding="utf-8").upper()
        for bad in legacy_greens:
            assert bad not in text, f"Legacy green token {bad} found in {p.name}"


def test_42_cp1_to_cp4_approved_preserved_without_mutation():
    """Requirement 1: CP1–CP4 APPROVED states on production workspace remain intact and unmodified."""
    cfg = PipelineConfig.load()
    before = load_dashboard_snapshot(cfg)
    for cp in ("CP1", "CP2", "CP3", "CP4"):
        assert before["hitl_states"][cp]["status"] == "APPROVED"

    after = load_dashboard_snapshot(cfg)
    for cp in ("CP1", "CP2", "CP3", "CP4"):
        assert after["hitl_states"][cp] == before["hitl_states"][cp]


def test_43_cp5_pending_never_shows_released_even_if_state_inconsistent(synthetic_env):
    """Requirement 2: CP5 PENDING (or unverified state without history approval) MUST NEVER display RELEASED."""
    import json
    from src.pipeline_orchestrator import PipelineOrchestrator

    cfg = synthetic_env["config"]
    orch = PipelineOrchestrator(cfg)
    r1 = orch.run(generate_charts=False)
    ver = r1["data_version"]
    orch.hitl.approve("CP1", "Tester", "OK", r1["run_id"], ver)
    r2 = orch.run(generate_charts=False)
    orch.hitl.approve("CP2", "Tester", "OK", r2["run_id"], ver)
    r3 = orch.run(generate_charts=False)
    orch.hitl.approve("CP3", "Tester", "OK", r3["run_id"], ver)
    r4 = orch.run(generate_charts=False)
    orch.hitl.approve("CP4", "Tester", "OK", r4["run_id"], ver)
    r5 = orch.run(generate_charts=False)
    assert r5["pipeline_status"] == "STOPPED_AT_CP5"

    snap_pending = load_dashboard_snapshot(cfg)
    assert snap_pending["hitl_states"]["CP5"]["status"] == "PENDING"
    assert snap_pending["report_release_state"] == "DRAFT – NOT APPROVED"
    assert snap_pending["report_release_state"] != "RELEASED"

    # Simulate an inconsistent hitl_state.json claiming CP5=APPROVED WITHOUT any APPROVED record in hitl_history.jsonl
    state_file = cfg.logs_dir / "hitl_state.json"
    tampered = json.loads(state_file.read_text(encoding="utf-8"))
    tampered["CP5"]["status"] = "APPROVED"
    tampered["CP5"]["approver"] = "FakeState"
    state_file.write_text(json.dumps(tampered, ensure_ascii=False, indent=2), encoding="utf-8")

    snap_inconsistent = load_dashboard_snapshot(cfg)
    assert snap_inconsistent["governance"]["cp5_audit"]["consistent"] is False
    assert snap_inconsistent["hitl_states"]["CP5"]["status"] == "PENDING"
    assert snap_inconsistent["report_release_state"] != "RELEASED"


def test_44_cp5_released_only_with_valid_history_approval_and_official_report(synthetic_env):
    """Requirement 3: CP5 is RELEASED strictly when validly APPROVED in history AND official non-draft report exists."""
    from src.pipeline_orchestrator import PipelineOrchestrator

    cfg = synthetic_env["config"]
    orch = PipelineOrchestrator(cfg)
    r1 = orch.run(generate_charts=False)
    ver = r1["data_version"]
    orch.hitl.approve("CP1", "Reviewer", "OK", r1["run_id"], ver)
    r2 = orch.run(generate_charts=False)
    orch.hitl.approve("CP2", "Reviewer", "OK", r2["run_id"], ver)
    r3 = orch.run(generate_charts=False)
    orch.hitl.approve("CP3", "Reviewer", "OK", r3["run_id"], ver)
    r4 = orch.run(generate_charts=False)
    orch.hitl.approve("CP4", "Reviewer", "OK", r4["run_id"], ver)
    r5 = orch.run(generate_charts=False)

    # Approve CP5 in isolated fixture BEFORE official report is released -> status MUST be APPROVED, NOT RELEASED
    orch.hitl.approve("CP5", "Reviewer", "CP5 approved in test fixture", r5["run_id"], ver)
    snap_approved_draft = load_dashboard_snapshot(cfg)
    assert snap_approved_draft["hitl_states"]["CP5"]["status"] == "APPROVED"
    assert snap_approved_draft["governance"]["has_official_report"] is False
    assert snap_approved_draft["report_release_state"] == "APPROVED"

    # Now release official report via orchestrator -> status becomes RELEASED
    r6 = orch.run(generate_charts=False)
    assert r6["pipeline_status"] == "RELEASED"
    snap_released = load_dashboard_snapshot(cfg)
    assert snap_released["governance"]["cp5_validly_approved"] is True
    assert snap_released["governance"]["has_official_report"] is True
    assert snap_released["report_release_state"] == "RELEASED"


def test_45_completed_approved_checkpoints_hide_approve_and_reject_buttons():
    """Requirement 4: APPROVED checkpoints must lock and hide APPROVE/REJECT buttons on Human Approval page."""
    cfg = PipelineConfig.load()
    snap = load_dashboard_snapshot(cfg)
    approved_cps = [cp for cp in ("CP1", "CP2", "CP3", "CP4", "CP5") if snap["hitl_states"][cp]["status"] == "APPROVED"]
    assert len(approved_cps) >= 4  # At least CP1-CP4 are APPROVED

    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=25)
    at.run()
    next(b for b in at.sidebar.button if b.key == "nav_approval").click().run()
    assert not at.exception

    main_btn_keys = {b.key for b in at.main.button if b.key}
    for cp in approved_cps:
        assert f"btn_approve_{cp}" not in main_btn_keys, f"APPROVE button should be hidden for APPROVED {cp}"
        assert f"btn_reject_{cp}" not in main_btn_keys, f"REJECT button should be hidden for APPROVED {cp}"


def test_46_double_click_approve_and_reject_never_duplicate_history(synthetic_env):
    """Requirement 5: Double-clicking APPROVE or REJECT writes strictly one history entry (idempotent)."""
    from src.hitl_controller import HITLController

    cfg = synthetic_env["config"]
    hitl = HITLController(cfg.logs_dir)

    d1 = hitl.approve("CP1", "Reviewer", "CP1 OK", "RUN-DBL-1", "hash_v1")
    count_after_first = len(hitl.get_history())
    # Simulate accidental double-click / duplicate submission
    d2 = hitl.approve("CP1", "Reviewer", "CP1 OK duplicate", "RUN-DBL-1", "hash_v1")
    count_after_second = len(hitl.get_history())

    assert count_after_second == count_after_first
    assert d2["timestamp"] == d1["timestamp"]
    assert d2["reason"] == d1["reason"]

    # Double-click on identical REJECT also must not duplicate history
    r1 = hitl.reject("CP2", "Reviewer", "Needs cleaning fix", "RUN-DBL-1", "hash_v1")
    cnt_r1 = len(hitl.get_history())
    r2 = hitl.reject("CP2", "Reviewer", "Needs cleaning fix", "RUN-DBL-1", "hash_v1")
    cnt_r2 = len(hitl.get_history())
    assert cnt_r2 == cnt_r1
    assert r2["timestamp"] == r1["timestamp"]


def test_47_existing_hitl_history_never_modified_by_ui_rendering():
    """Requirement 6: Existing hitl_history.jsonl, hitl_state.json, hitl_audit.log are byte-identical after UI render."""
    cfg = PipelineConfig.load()
    tracked_files = [
        cfg.logs_dir / "hitl_history.jsonl",
        cfg.logs_dir / "hitl_state.json",
        cfg.logs_dir / "hitl_audit.log",
    ]
    before_hashes = {p.name: compute_sha256(p) for p in tracked_files if p.exists()}

    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=25)
    at.run()
    next(b for b in at.sidebar.button if b.key == "nav_approval").click().run()
    assert not at.exception

    # Exercise history filter selectboxes on Human Approval page
    cp_filter = next(s for s in at.main.selectbox if s.key == "hist_filter_cp")
    cp_filter.select("CP5").run()
    assert not at.exception

    after_hashes = {p.name: compute_sha256(p) for p in tracked_files if p.exists()}
    assert after_hashes == before_hashes


def test_48_no_raw_html_rendered_as_indented_code_block_on_approval_page():
    """Requirement 7: Zero indented-code-block raw HTML leaks (<div class="ff-step">) & strictly one Header status badge."""
    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=25)
    at.run()
    next(b for b in at.sidebar.button if b.key == "nav_approval").click().run()
    assert not at.exception

    # Check every markdown element rendered in main area:
    # No HTML block may contain lines with 4+ leading spaces before an HTML tag (which CommonMark turns into <pre><code>!)
    header_blocks = []
    for md in at.main.markdown:
        val = md.value or ""
        if "<div class=\"ff-topbar\">" in val:
            header_blocks.append(val)
        if "<div class=\"ff-step" in val or "<div class=\"ff-approval-head" in val or "<div class=\"ff-topbar" in val:
            for line in val.splitlines():
                assert not line.startswith("    "), f"Indented HTML line could leak as raw code block: {line!r}"
            assert "\n\n" not in val, "Blank line inside HTML block could break CommonMark HTML parsing"

    # Header must exist and contain strictly ONE .ff-badge (never duplicate RELEASED RELEASED)
    assert len(header_blocks) == 1
    assert header_blocks[0].count('class="ff-badge ') == 1


def test_49_header_cards_and_history_share_single_canonical_status_source():
    """Requirement 8: Header, Pipeline Stepper, Checkpoint Cards, and History derive from one verified source."""
    cfg = PipelineConfig.load()
    snap = load_dashboard_snapshot(cfg)
    latest = snap["latest_run"]

    # Run ID and Run Updated timestamp MUST come from the exact same selected run
    assert snap["run_id"] == latest["run_id"]
    if latest.get("stages"):
        assert snap["run_updated_at"] == latest["stages"][-1]["end_time"]

    # Single canonical report badge MUST be one of the 4 allowed values
    assert snap["report_release_state"] in {
        "DRAFT – NOT APPROVED",
        "PENDING APPROVAL",
        "APPROVED",
        "RELEASED",
    }

    # Governance effective states and snapshot hitl_states are identical
    assert snap["hitl_states"] == snap["governance"]["effective_states"]
    assert snap["cp5_approved"] == snap["governance"]["cp5_validly_approved"]


def test_50_sidebar_typography_no_clipping_and_proper_spacing():
    """Verify Sidebar CSS enforces Inter font, 290-310px width, safe Vietnamese line-height, and zero text clipping."""
    import re
    from src.ui_sidebar import _build_sidebar_css

    css_exp = _build_sidebar_css(collapsed=False)
    css_col = _build_sidebar_css(collapsed=True)

    # Expanded width must be within 290-310px, collapsed rail 78px
    assert "width: 306px !important;" in css_exp
    assert "width: 78px !important;" in css_col

    # Unified Inter font with Arial, sans-serif fallback & Vietnamese subset
    assert "Inter" in css_exp and "subset=vietnamese" in css_exp
    assert "'Inter', Arial, sans-serif" in css_exp

    # Group headings: line-height >= 1.5, min-height set, overflow visible (no clipping/ellipsis)
    grp_block = re.search(r"\.ff-sb-group-title\s*\{([^}]+)\}", css_exp)
    assert grp_block is not None
    grp_css = grp_block.group(1)
    assert "line-height: 1.55" in grp_css
    assert "min-height: 22px" in grp_css
    assert "overflow: visible" in grp_css
    assert "text-overflow: ellipsis" not in grp_css

    # Brand title & subtitle: no ellipsis truncation or overflow:hidden clipping
    for cls_name in (r"\.ff-sb-title", r"\.ff-sb-sub"):
        m = re.search(cls_name + r"\s*\{([^}]+)\}", css_exp)
        assert m is not None
        blk = m.group(1)
        assert "overflow: visible" in blk
        assert "text-overflow: ellipsis" not in blk

    # Menu item buttons: height 44-48px (min-height 45px) and p inherits color + overflow visible
    assert "min-height: 45px !important;" in css_exp
    assert "color: inherit !important;" in css_exp


def test_60_vietnamese_localization_consistency_and_glossary_coverage():
    """Verify full Vietnamese localization glossary, 11 menu names, 9 KPI Dashboard cards, and zero legacy English titles."""
    from src.localization_vi import (
        CHART_TITLES_VI,
        KPI_LABELS_VI,
        MENU_LABELS_VI,
        translate_status_vi,
    )
    from src.ui_service import CHART_METADATA

    cfg = PipelineConfig.load()
    before_states = load_dashboard_snapshot(cfg)["hitl_states"]

    # 1. Verify exact 11 standardized menu names
    expected_menu_vi = {
        "overview": "Tổng quan",
        "ingestion": "Tiếp nhận dữ liệu",
        "profiling": "Khảo sát dữ liệu",
        "cleaning": "Làm sạch dữ liệu",
        "integration": "Tích hợp dữ liệu",
        "eda": "Phân tích khám phá dữ liệu",
        "kpi": "Bảng điều khiển chỉ số KPI",
        "diagnostic": "Phân tích chẩn đoán",
        "approval": "Phê duyệt của con người",
        "reports": "Báo cáo",
        "history": "Lịch sử chạy hệ thống",
    }
    assert MENU_LABELS_VI == expected_menu_vi

    # 2. Verify standardized governance status translations
    assert translate_status_vi("PENDING") == "Đang chờ phê duyệt"
    assert translate_status_vi("APPROVED") == "Đã phê duyệt"
    assert translate_status_vi("REJECTED") == "Bị từ chối"
    assert translate_status_vi("RELEASED") == "Đã phát hành"
    assert translate_status_vi("DRAFT") == "Báo cáo dự thảo"

    # 3. Verify all 9 required KPI Dashboard labels exist in glossary and render on KPI page
    required_9_kpis = [
        "Doanh thu thực tế",
        "Doanh thu mục tiêu",
        "Tỷ lệ hoàn thành mục tiêu doanh thu",
        "Giá vốn hàng bán",
        "Lợi nhuận gộp",
        "Biên lợi nhuận gộp",
        "Giá trị giao dịch trung bình",
        "Tỷ lệ giao dịch có hàng cận hạn",
        "Chênh lệch doanh thu so với mục tiêu",
    ]
    for lbl in required_9_kpis:
        assert lbl in KPI_LABELS_VI.values(), f"Missing required KPI label in glossary: {lbl}"

    # 4. Verify all standardized chart titles exist in CHART_TITLES_VI and no legacy English in CHART_METADATA
    required_charts = [
        "Xu hướng doanh thu theo tháng",
        "Doanh thu thực tế và mục tiêu theo tháng",
        "Doanh thu theo khu vực",
        "Doanh thu theo nhóm hàng",
        "Lợi nhuận gộp theo tháng",
        "Biên lợi nhuận gộp theo kênh bán",
        "Biến động lợi nhuận gộp theo kênh bán",
        "Biến động lợi nhuận gộp theo khu vực",
        "Biến động lợi nhuận gộp theo nhóm hàng",
        "So sánh biên lợi nhuận gộp giữa hàng cận hạn và hàng tiêu chuẩn",
        "Mối tương quan giữa tỷ lệ giảm giá và biên lợi nhuận gộp",
        "Phân bố giao dịch",
        "Số lượng sản phẩm theo nhóm hàng",
    ]
    for ct in required_charts:
        assert ct in CHART_TITLES_VI.values(), f"Missing required chart title: {ct}"

    forbidden_meta = ("Gross Profit", "Actual Revenue", "Target Achievement", "Near-Expiry Sales")
    for fname, meta in CHART_METADATA.items():
        for bad in forbidden_meta:
            assert bad not in meta["title"], f"Unlocalized English '{bad}' in CHART_METADATA[{fname}]"

    # 5. Render KPI Dashboard via AppTest and verify all 9 KPI names appear in rendered markdown
    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=25)
    at.run()
    assert not at.exception
    kpi_btn = next(b for b in at.sidebar.button if b.key == "nav_kpi")
    kpi_btn.click().run()
    assert not at.exception

    rendered_md = "\n".join(m.value for m in at.markdown)
    for kpi_lbl in required_9_kpis:
        assert kpi_lbl in rendered_md, f"KPI label '{kpi_lbl}' not rendered on KPI Dashboard"

    # 6. Confirm zero mutation of Production HITL state
    assert load_dashboard_snapshot(cfg)["hitl_states"] == before_states
