"""Pytest suite for HITL Controller (CP1-CP5) and Pipeline Orchestrator gating."""

from __future__ import annotations

import pytest

from src.hitl_controller import HITLCheckpointError, HITLController
from src.pipeline_orchestrator import PipelineOrchestrator
from tests.conftest import rebuild_manifest


def test_18_hitl_pending_blocks_progression(synthetic_env):
    cfg = synthetic_env["config"]
    hitl = HITLController(cfg.logs_dir)
    assert hitl.get_state("CP1")["status"] == "PENDING"
    assert hitl.is_approved("CP1", "ver1") is False
    with pytest.raises(HITLCheckpointError, match="PENDING"):
        hitl.require_approved("CP1", "ver1")


def test_19_hitl_rejected_records_reason_and_rewinds(synthetic_env):
    cfg = synthetic_env["config"]
    hitl = HITLController(cfg.logs_dir)
    hitl.approve("CP1", approver="QA_Lead", reason="Profiling OK", run_id="R1", data_version="ver1")
    # Rejecting CP2 requires non-empty reason and resets downstream CP3..CP5 to PENDING
    with pytest.raises(HITLCheckpointError, match="Rejection reason"):
        hitl.reject("CP2", approver="QA_Lead", reason="", run_id="R1", data_version="ver1")

    dec = hitl.reject("CP2", approver="QA_Lead", reason="Quarantine threshold needs review", run_id="R1", data_version="ver1")
    assert dec["status"] == "REJECTED"
    assert dec["rewind_stage"] == "DATA_CLEANING"
    assert hitl.get_state("CP2")["status"] == "REJECTED"
    assert hitl.get_state("CP3")["status"] == "PENDING"


def test_20_hitl_approved_in_isolated_fixture_unlocks_full_pipeline(synthetic_env):
    """Simulate full human approval flow CP1->CP5 strictly inside tmp_path fixture."""
    cfg = synthetic_env["config"]
    orch = PipelineOrchestrator(cfg)

    # Step 1: Runs Ingestion + Profiling and MUST stop at CP1 (PENDING)
    r1 = orch.run(generate_charts=False)
    assert r1["pipeline_status"] == "STOPPED_AT_CP1"
    assert r1["checkpoint_status"] == "PENDING"
    assert not (cfg.processed_dir / "clean.csv").exists()
    ver = r1["data_version"]

    # Approve CP1 -> runs Cleaning & Validation and MUST stop at CP2
    orch.hitl.approve("CP1", approver="FixtureReviewer", reason="CP1 OK", run_id=r1["run_id"], data_version=ver)
    r2 = orch.run(generate_charts=False)
    assert r2["pipeline_status"] == "STOPPED_AT_CP2"
    assert (cfg.processed_dir / "clean.csv").exists()
    assert not (cfg.processed_dir / "integrated.parquet").exists()

    # Approve CP2 -> runs Integration & EDA and MUST stop at CP3
    orch.hitl.approve("CP2", approver="FixtureReviewer", reason="CP2 OK", run_id=r2["run_id"], data_version=ver)
    r3 = orch.run(generate_charts=False)
    assert r3["pipeline_status"] == "STOPPED_AT_CP3"
    assert (cfg.processed_dir / "integrated.parquet").exists()
    assert not (cfg.processed_dir / "kpi_summary.csv").exists()

    # Approve CP3 -> runs KPI & Diagnostic and MUST stop at CP4
    orch.hitl.approve("CP3", approver="FixtureReviewer", reason="CP3 OK", run_id=r3["run_id"], data_version=ver)
    r4 = orch.run(generate_charts=False)
    assert r4["pipeline_status"] == "STOPPED_AT_CP4"
    assert (cfg.processed_dir / "kpi_summary.csv").exists()
    assert (cfg.processed_dir / "diagnostic_gp_decomposition.json").exists()
    assert not (cfg.reports_dir / "freshfood_analytics_report.md").exists()

    # Approve CP4 -> generates DRAFT report labeled 'DRAFT – NOT APPROVED' and MUST stop at CP5
    orch.hitl.approve("CP4", approver="FixtureReviewer", reason="CP4 OK", run_id=r4["run_id"], data_version=ver)
    r5 = orch.run(generate_charts=False)
    assert r5["pipeline_status"] == "STOPPED_AT_CP5"
    draft_text = (cfg.reports_dir / "freshfood_analytics_report.md").read_text(encoding="utf-8")
    assert "DRAFT – NOT APPROVED" in draft_text

    # Approve CP5 -> releases official report marked RELEASED
    orch.hitl.approve("CP5", approver="FixtureReviewer", reason="CP5 Official Release", run_id=r5["run_id"], data_version=ver)
    r6 = orch.run(generate_charts=False)
    assert r6["pipeline_status"] == "RELEASED"
    official_text = (cfg.reports_dir / "freshfood_analytics_report.md").read_text(encoding="utf-8")
    assert "RELEASED" in official_text
    assert "DRAFT – NOT APPROVED" not in official_text


def test_24_pipeline_stops_at_each_unapproved_checkpoint_and_invalidates_on_hash_change(synthetic_env):
    cfg = synthetic_env["config"]
    orch = PipelineOrchestrator(cfg)

    # First run stops at CP1
    r1 = orch.run(generate_charts=False)
    assert r1["pipeline_status"] == "STOPPED_AT_CP1"
    ver1 = r1["data_version"]

    # Re-running without approving CP1 STILL stops at CP1 (never bypasses!)
    r1_again = orch.run(generate_charts=False)
    assert r1_again["pipeline_status"] == "STOPPED_AT_CP1"
    assert not (cfg.processed_dir / "clean.csv").exists()

    # Approve CP1 for ver1
    orch.hitl.approve("CP1", approver="Reviewer", reason="OK", run_id=r1["run_id"], data_version=ver1)

    # Modify source_A.csv + rebuild manifest (simulating source data version change!)
    sa_path = synthetic_env["data_dir"] / "source_A.csv"
    with open(sa_path, "a", encoding="utf-8-sig", newline="") as fh:
        fh.write("R999,2025-07-25,U001,P001,C001,STORE,1,20000,12000,0.0,COMPLETED,5\n")
    rebuild_manifest(synthetic_env["data_dir"], synthetic_env["csv_files"])

    # Next run MUST invalidate stale CP1 approval and stop at CP1 again!
    r_changed = orch.run(generate_charts=False)
    assert r_changed["pipeline_status"] == "STOPPED_AT_CP1"
    assert "CP1" in r_changed["outputs_summary"].get("invalidated_checkpoints", [])
    assert orch.hitl.get_state("CP1")["status"] == "PENDING"


def test_34_executive_draft_report_has_15_sections_banner_and_independent_charts(synthetic_env):
    cfg = synthetic_env["config"]
    orch = PipelineOrchestrator(cfg)
    r1 = orch.run(generate_charts=False)
    ver = r1["data_version"]

    for cp, rid in [("CP1", r1["run_id"])]:
        orch.hitl.approve(cp, approver="Tester", reason="OK", run_id=rid, data_version=ver)
    r2 = orch.run(generate_charts=False)
    orch.hitl.approve("CP2", approver="Tester", reason="OK", run_id=r2["run_id"], data_version=ver)
    r3 = orch.run(generate_charts=False)
    orch.hitl.approve("CP3", approver="Tester", reason="OK", run_id=r3["run_id"], data_version=ver)
    r4 = orch.run(generate_charts=False)
    orch.hitl.approve("CP4", approver="Tester", reason="OK", run_id=r4["run_id"], data_version=ver)
    r5 = orch.run(generate_charts=False)

    assert r5["pipeline_status"] == "STOPPED_AT_CP5"
    assert r5["checkpoint_status"] == "PENDING"
    text = (cfg.reports_dir / "freshfood_analytics_report.md").read_text(encoding="utf-8")
    assert "DRAFT – NOT APPROVED" in text
    for sec_idx in range(1, 16):
        assert f"## {sec_idx}." in text
    assert "Evidence" in text and "Inference" in text and "Recommendation" in text
    # Verify independent charts were generated cleanly
    assert (cfg.charts_dir / "diag_gp_delta_by_channel.png").exists()
    assert (cfg.charts_dir / "diag_gp_delta_by_region.png").exists()
    assert (cfg.charts_dir / "diag_gp_delta_by_category.png").exists()
    assert (cfg.charts_dir / "diag_near_expiry_margin_q3_q4.png").exists()

