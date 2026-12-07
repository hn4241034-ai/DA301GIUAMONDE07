"""Mandatory 7-test verification suite for Demo Exit & Production Interface Restoration.

Verifies complete isolation between PRODUCTION and DEMO environments:
- Test 1: Production -> Demo CP1 -> Exit Demo -> Production unchanged.
- Test 2: Demo through CP5 -> Exit Demo -> Dashboard shows Production data.
- Test 3: Demo with REJECT -> Exit Demo -> Production HITL history intact.
- Test 4: Exit Demo mid-processing -> No background/async Demo task keeps writing after exit.
- Test 5: Exit Demo -> Re-enter Demo -> Starts fresh without old Demo state.
- Test 6: Browser reload after Exit Demo -> Stays strictly in Production.
- Test 7: All 11 Production pages show zero Demo data after Exit Demo.
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any, Dict, List

import pytest
from streamlit.testing.v1 import AppTest

from src.config import PipelineConfig
from src.data_preparation import compute_sha256
from src.demo_controller import DemoCancelledError, DemoController
from src.hitl_controller import CHECKPOINT_ORDER, HITLController
from src.ui_demo import (
    ENV_DEMO,
    ENV_PRODUCTION,
    EXIT_CONFIRM_MESSAGE,
    EXIT_SUCCESS_MESSAGE,
    enter_demo_mode,
    exit_demo_mode,
)
from src.ui_service import load_dashboard_snapshot


def _prod_tracked_hashes(prod_cfg: PipelineConfig) -> Dict[str, str]:
    tracked = [
        prod_cfg.logs_dir / "hitl_state.json",
        prod_cfg.logs_dir / "hitl_history.jsonl",
        prod_cfg.logs_dir / "hitl_audit.log",
        prod_cfg.logs_dir / "latest_run_state.json",
        prod_cfg.processed_dir / "clean.csv",
        prod_cfg.processed_dir / "kpi_summary.csv",
        prod_cfg.reports_dir / "freshfood_analytics_report.md",
    ]
    return {p.name: compute_sha256(p) for p in tracked if p.exists()}


def test_70_test1_exit_demo_after_cp1_restores_production_unchanged(synthetic_env, tmp_path: Path):
    """Test 1: Open Production -> Start Demo -> Execute & Approve CP1 -> Exit Demo -> Production unchanged."""
    prod_cfg = PipelineConfig.load()
    before_hashes = _prod_tracked_hashes(prod_cfg)
    before_prod_snap = load_dashboard_snapshot(prod_cfg)

    ctrl = DemoController(synthetic_env["config"], demo_root=tmp_path / "demo_runs_t1")
    session: Dict[str, Any] = {"active_page": "kpi", "app_environment": ENV_PRODUCTION}

    # Enter Demo Mode
    enter_demo_mode(session, current_page="kpi")
    assert session["app_environment"] == ENV_DEMO
    assert session["demo_mode_active"] is True

    # Run Demo Ingestion + Profiling -> CP1 -> Approve CP1 in Demo
    started = ctrl.start_demo_run(generate_charts=False)
    demo_id = started["demo_run_id"]
    session["active_demo_run_id"] = demo_id
    session["demo_filter_state"] = {"category": "FRUIT"}
    session["demo_kpi_cache"] = {"total_revenue": "123"}
    ctrl.approve_checkpoint(demo_id, "CP1", "DemoPresenter", "CP1 Demo OK")

    # Exit Demo -> full 4-step restore
    exit_res = exit_demo_mode(ctrl, session)
    assert exit_res["exited"] is True
    assert exit_res["ended_demo_run_id"] == demo_id
    assert exit_res["environment"] == ENV_PRODUCTION
    assert exit_res["message"] == EXIT_SUCCESS_MESSAGE

    # UI session strictly restored to Production and all Demo keys purged
    assert session["app_environment"] == ENV_PRODUCTION
    assert session["demo_mode_active"] is False
    assert session["active_demo_run_id"] is None
    assert session["active_page"] == "kpi"
    assert "demo_filter_state" not in session
    assert "demo_kpi_cache" not in session
    assert session["post_demo_exit_notice"] == EXIT_SUCCESS_MESSAGE

    # Demo Run marked ENDED and preserved separately in demo_runs/ (NOT deleted!)
    demo_meta = json.loads((tmp_path / "demo_runs_t1" / demo_id / "demo_meta.json").read_text(encoding="utf-8"))
    assert demo_meta["status"] == "ENDED"
    assert (tmp_path / "demo_runs_t1" / demo_id / "logs" / "hitl_history.jsonl").exists()
    assert (tmp_path / "demo_runs_t1" / "demo_history_index.jsonl").exists()

    # Production 100% byte-identical and unchanged
    assert _prod_tracked_hashes(prod_cfg) == before_hashes
    after_prod_snap = load_dashboard_snapshot(prod_cfg)
    assert after_prod_snap["run_id"] == before_prod_snap["run_id"]
    assert after_prod_snap["hitl_states"] == before_prod_snap["hitl_states"]


def test_71_test2_exit_demo_after_cp5_restores_production_dashboard_data(synthetic_env, tmp_path: Path):
    """Test 2: Execute Demo all the way to CP5 RELEASED -> Exit Demo -> Dashboard shows Production data."""
    prod_cfg = PipelineConfig.load()
    before_hashes = _prod_tracked_hashes(prod_cfg)
    prod_snap_before = load_dashboard_snapshot(prod_cfg)

    ctrl = DemoController(synthetic_env["config"], demo_root=tmp_path / "demo_runs_t2")
    session: Dict[str, Any] = {"active_page": "overview", "app_environment": ENV_PRODUCTION}
    enter_demo_mode(session, current_page="overview")

    # Complete full CP1 -> CP5 -> RELEASED in isolated synthetic Demo
    res = ctrl.start_demo_run(generate_charts=False)
    demo_id = res["demo_run_id"]
    session["active_demo_run_id"] = demo_id
    for cp in CHECKPOINT_ORDER:
        ctrl.approve_checkpoint(demo_id, cp, "DemoReviewer", f"Demo {cp} OK")
        res = ctrl.run_next_stage(demo_id, generate_charts=False)
    assert res["orchestrator_result"]["pipeline_status"] == "RELEASED"
    demo_rev = res["snapshot"]["kpi_map"]["total_revenue"]["value"]
    prod_rev = prod_snap_before["kpi_map"]["total_revenue"]["value"]
    assert demo_rev != prod_rev  # Confirm synthetic Demo KPIs are distinct from Production KPIs

    # Exit Demo -> Production snapshot reloaded directly from Production source
    exit_demo_mode(ctrl, session)
    assert session["app_environment"] == ENV_PRODUCTION
    assert session["active_demo_run_id"] is None

    reloaded_prod = load_dashboard_snapshot(prod_cfg)
    assert reloaded_prod["run_id"] == prod_snap_before["run_id"]
    assert reloaded_prod["run_id"] != demo_id
    assert reloaded_prod["kpi_map"]["total_revenue"]["value"] == prod_rev
    assert reloaded_prod["reconciliation"]["clean_rows"] == prod_snap_before["reconciliation"]["clean_rows"]
    assert _prod_tracked_hashes(prod_cfg) == before_hashes


def test_72_test3_exit_demo_with_reject_preserves_production_hitl_history(synthetic_env, tmp_path: Path):
    """Test 3: Execute Demo with REJECT -> Exit Demo -> Production HITL history remains completely intact."""
    prod_cfg = PipelineConfig.load()
    before_hashes = _prod_tracked_hashes(prod_cfg)
    before_prod_hist = HITLController(prod_cfg.logs_dir).get_history()

    ctrl = DemoController(synthetic_env["config"], demo_root=tmp_path / "demo_runs_t3")
    session: Dict[str, Any] = {"active_page": "approval", "app_environment": ENV_PRODUCTION}
    enter_demo_mode(session, current_page="approval")

    started = ctrl.start_demo_run(generate_charts=False)
    demo_id = started["demo_run_id"]
    session["active_demo_run_id"] = demo_id
    ctrl.approve_checkpoint(demo_id, "CP1", "DemoReviewer", "CP1 OK")
    ctrl.run_next_stage(demo_id, generate_charts=False)
    ctrl.reject_checkpoint(demo_id, "CP2", "DemoReviewer", "Từ chối CP2 trong Demo để kiểm thử")

    exit_demo_mode(ctrl, session)

    # Demo REJECT history preserved in isolated demo_runs/ folder
    demo_hist = HITLController(ctrl.get_demo_config(demo_id).logs_dir).get_history()
    assert any(h["checkpoint_id"] == "CP2" and h["status"] == "REJECTED" for h in demo_hist)

    # Production HITL history and states 100% untouched (zero Demo REJECT records leaked)
    after_prod_hist = HITLController(prod_cfg.logs_dir).get_history()
    assert after_prod_hist == before_prod_hist
    assert not any(h.get("run_id") == demo_id for h in after_prod_hist)
    assert _prod_tracked_hashes(prod_cfg) == before_hashes


def test_73_test4_exit_demo_during_active_processing_stops_demo_writes_immediately(synthetic_env, tmp_path: Path, monkeypatch):
    """Test 4: Exit Demo while processing -> Running/async Demo task aborts and writes ZERO further data."""
    prod_cfg = PipelineConfig.load()
    before_hashes = _prod_tracked_hashes(prod_cfg)

    ctrl = DemoController(synthetic_env["config"], demo_root=tmp_path / "demo_runs_t4")
    session: Dict[str, Any] = {"active_page": "overview", "app_environment": ENV_PRODUCTION}
    enter_demo_mode(session, current_page="overview")

    started = ctrl.start_demo_run(generate_charts=False)
    demo_id = started["demo_run_id"]
    session["active_demo_run_id"] = demo_id
    ctrl.approve_checkpoint(demo_id, "CP1", "DemoReviewer", "CP1 OK")

    # Synchronize a background thread executing run_next_stage (CP2 Cleaning) so Exit fires mid-flight
    entered_stage = threading.Event()
    allow_resume = threading.Event()
    worker_errors: List[Exception] = []

    import src.pipeline_orchestrator as po_mod

    orig_verify = po_mod.verify_manifest_and_files

    def _paused_verify(*args, **kwargs):
        out = orig_verify(*args, **kwargs)
        entered_stage.set()
        allow_resume.wait(timeout=5.0)
        return out

    monkeypatch.setattr(po_mod, "verify_manifest_and_files", _paused_verify)

    def _bg_worker() -> None:
        try:
            ctrl.run_next_stage(demo_id, generate_charts=False)
        except Exception as exc:
            worker_errors.append(exc)

    t = threading.Thread(target=_bg_worker, daemon=True)
    t.start()
    assert entered_stage.wait(timeout=5.0), "Background Demo task did not enter stage in time"

    # User confirms Exit Demo WHILE background worker is mid-flight!
    exit_res = exit_demo_mode(ctrl, session)
    assert exit_res["environment"] == ENV_PRODUCTION
    assert ctrl.is_demo_cancelled(demo_id) is True

    # Release worker -> MUST abort immediately with DemoCancelledError and NEVER write clean.csv!
    allow_resume.set()
    t.join(timeout=5.0)
    assert not t.is_alive()
    assert len(worker_errors) == 1
    assert isinstance(worker_errors[0], DemoCancelledError)

    demo_cfg = ctrl.get_demo_config(demo_id)
    assert not (demo_cfg.processed_dir / "clean.csv").exists()
    assert (demo_cfg.processed_dir.parent.parent / ".cancelled").exists()

    # Any further attempt to mutate or run this exited Demo Run MUST be blocked
    with pytest.raises(DemoCancelledError):
        ctrl.run_next_stage(demo_id, generate_charts=False)
    with pytest.raises(DemoCancelledError):
        ctrl.approve_checkpoint(demo_id, "CP2", "LateActor", "Should be blocked")

    assert _prod_tracked_hashes(prod_cfg) == before_hashes


def test_74_test5_reenter_demo_after_exit_starts_fresh_without_old_demo_state(synthetic_env, tmp_path: Path):
    """Test 5: Exit Demo -> Re-enter Demo -> Creates brand-new Demo Run, never reuses ended Demo state."""
    ctrl = DemoController(synthetic_env["config"], demo_root=tmp_path / "demo_runs_t5")
    session: Dict[str, Any] = {"active_page": "overview", "app_environment": ENV_PRODUCTION}

    # First Demo session: start + approve CP1 + set temporary Demo UI state
    enter_demo_mode(session)
    run1 = ctrl.start_demo_run(generate_charts=False)
    id1 = run1["demo_run_id"]
    session["active_demo_run_id"] = id1
    session[f"demo_reason_{id1}_CP1"] = "Old Demo Note"
    session["demo_chart_cache"] = {"cached": True}
    ctrl.approve_checkpoint(id1, "CP1", "Presenter1", "Approved in Run 1")

    # Exit Demo
    exit_demo_mode(ctrl, session)
    assert session["app_environment"] == ENV_PRODUCTION
    assert session["active_demo_run_id"] is None
    assert f"demo_reason_{id1}_CP1" not in session
    assert "demo_chart_cache" not in session

    # Re-enter Demo -> MUST start completely clean with active_demo_run_id=None
    enter_demo_mode(session)
    assert session["app_environment"] == ENV_DEMO
    assert session["active_demo_run_id"] is None

    # Starting Demo creates a brand-new Run ID with fresh CP1=PENDING (NOT inheriting Run 1's CP1=APPROVED!)
    run2 = ctrl.start_demo_run(generate_charts=False)
    id2 = run2["demo_run_id"]
    assert id2 != id1
    assert run2["snapshot"]["hitl_states"]["CP1"]["status"] == "PENDING"
    assert run2["snapshot"]["reconciliation"] is None

    # Previous ended Demo Run #1 remains preserved separately in demo_runs/
    listed = {r["demo_run_id"]: r["status"] for r in ctrl.list_demo_runs()}
    assert listed[id1] == "ENDED"
    assert listed[id2] == "ACTIVE"


def test_75_test6_browser_reload_after_exit_demo_stays_in_production():
    """Test 6: Confirmation dialog ('Tiếp tục Demo' / 'Thoát Demo') + browser reload after exit stays in Production."""
    prod_cfg = PipelineConfig.load()
    prod_snap = load_dashboard_snapshot(prod_cfg)
    app_path = Path(__file__).resolve().parent.parent / "app.py"

    # 1. Open Production -> enter Demo -> open Exit dialog -> test "Tiếp tục Demo" -> then confirm "Thoát Demo"
    at = AppTest.from_file(str(app_path), default_timeout=25)
    at.run()
    assert not at.exception
    assert at.session_state["app_environment"] == ENV_PRODUCTION

    next(b for b in at.main.button if b.key == "overview_start_demo_btn").click().run()
    assert not at.exception
    assert at.session_state["app_environment"] == ENV_DEMO

    # Click "Thoát Demo" -> Confirmation dialog appears with exact required copy
    next(b for b in at.main.button if b.key == "demo_exit_btn").click().run()
    assert not at.exception
    dialog_md = "\n".join(m.value or "" for m in at.main.markdown)
    assert EXIT_CONFIRM_MESSAGE in dialog_md

    # Click "Tiếp tục Demo" -> stays in Demo Mode
    next(b for b in at.main.button if b.key == "demo_exit_cancel_btn").click().run()
    assert not at.exception
    assert at.session_state["app_environment"] == ENV_DEMO
    assert at.session_state["demo_mode_active"] is True

    # Click "Thoát Demo" -> Confirm "Thoát Demo" -> Returns to Production with exact notice
    next(b for b in at.main.button if b.key == "demo_exit_btn").click().run()
    next(b for b in at.main.button if b.key == "demo_exit_confirm_btn").click().run()
    assert not at.exception
    assert at.session_state["app_environment"] == ENV_PRODUCTION
    assert at.session_state["demo_mode_active"] is False
    assert at.session_state["active_demo_run_id"] is None
    after_exit_md = "\n".join(m.value or "" for m in at.main.markdown)
    assert EXIT_SUCCESS_MESSAGE in after_exit_md

    # 2. Simulate full browser reload (F5 / brand-new session) -> MUST start strictly in PRODUCTION
    at_reloaded = AppTest.from_file(str(app_path), default_timeout=25)
    at_reloaded.run()
    assert not at_reloaded.exception
    assert at_reloaded.session_state["app_environment"] == ENV_PRODUCTION
    assert at_reloaded.session_state["demo_mode_active"] is False
    reloaded_md = "\n".join(m.value or "" for m in at_reloaded.main.markdown)
    assert "PHIÊN CHẠY CHÍNH THỨC" in reloaded_md
    assert prod_snap["run_id"] in reloaded_md
    assert "CHẾ ĐỘ TRÌNH DIỄN · DEMO MODE" not in reloaded_md


def test_76_test7_all_11_production_pages_contain_zero_demo_data_after_exit():
    """Test 7: After exiting Demo, EVERY ONE of the 11 Production pages shows only Production data (zero Demo leakage)."""
    prod_cfg = PipelineConfig.load()
    before_hashes = _prod_tracked_hashes(prod_cfg)
    prod_snap = load_dashboard_snapshot(prod_cfg)
    app_path = Path(__file__).resolve().parent.parent / "app.py"

    at = AppTest.from_file(str(app_path), default_timeout=25)
    at.run()
    assert not at.exception

    # Enter Demo Mode, then confirm Exit Demo
    next(b for b in at.main.button if b.key == "overview_start_demo_btn").click().run()
    assert at.session_state["app_environment"] == ENV_DEMO
    next(b for b in at.main.button if b.key == "demo_exit_btn").click().run()
    next(b for b in at.main.button if b.key == "demo_exit_confirm_btn").click().run()
    assert not at.exception
    assert at.session_state["app_environment"] == ENV_PRODUCTION

    # Visit ALL 11 Production pages and verify zero Demo UI/data leakage on every single page
    expected_nav_keys = [
        "nav_overview",
        "nav_ingestion",
        "nav_profiling",
        "nav_cleaning",
        "nav_integration",
        "nav_eda",
        "nav_kpi",
        "nav_diagnostic",
        "nav_approval",
        "nav_reports",
        "nav_history",
    ]
    for nav_key in expected_nav_keys:
        btn = next(b for b in at.sidebar.button if b.key == nav_key)
        btn.click().run()
        assert not at.exception, f"Exception on '{nav_key}': {at.exception}"
        assert at.session_state["app_environment"] == ENV_PRODUCTION
        assert at.session_state["demo_mode_active"] is False
        assert at.session_state.get("active_demo_run_id") is None

        page_md = "\n".join(m.value or "" for m in at.main.markdown)
        assert "PHIÊN CHẠY CHÍNH THỨC" in page_md, f"Missing Production header pill on {nav_key}"
        assert prod_snap["run_id"] in page_md, f"Production Run ID missing on {nav_key}"
        assert "CHẾ ĐỘ TRÌNH DIỄN · DEMO MODE" not in page_md, f"Demo Mode ribbon leaked onto {nav_key}"
        assert "DEMO-202" not in page_md, f"Demo Run ID leaked onto {nav_key}"

    assert _prod_tracked_hashes(prod_cfg) == before_hashes
