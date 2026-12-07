"""End-to-end Pipeline Orchestrator with strict 5-checkpoint HITL governance.

Ordered workflow:
Data Ingestion -> Data Profiling -> CP1 -> Data Cleaning -> Data Validation -> CP2
-> Data Integration -> EDA -> CP3 -> KPI Engine -> Diagnostic Analysis -> CP4
-> Report Draft -> CP5 -> Official Report

Guarantees:
- Unique ``run_id`` per execution.
- Step-level start/end timestamps, duration, and status tracking.
- Automatic hash-change invalidation of stale HITL approvals.
- HARD STOP at the first checkpoint that is not ``APPROVED`` (never bypasses PENDING).
- Safe snapshot preservation before overwriting previous processed outputs.
"""

from __future__ import annotations

import argparse
import json
import shutil
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .config import PipelineConfig, STATUS_RELEASED, STATUS_VERIFIED
from .data_preparation import (
    run_cleaning,
    run_integration,
    run_profiling,
    verify_manifest_and_files,
)
from .diagnostic_analysis import run_diagnostic_analysis
from .eda_analysis import run_eda_analysis
from .hitl_controller import CHECKPOINT_DESCRIPTIONS, CHECKPOINT_ORDER, HITLCheckpointError, HITLController
from .kpi_engine import run_kpi_engine
from .logging_config import setup_loggers
from .report_generator import generate_final_report


def generate_run_id() -> str:
    """Create a unique, human-readable Run ID."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"RUN-{ts}-{uuid.uuid4().hex[:6].upper()}"


class PipelineCancelledError(RuntimeError):
    """Raised when an active pipeline run (e.g. Demo Mode) is cancelled before completion."""


class PipelineOrchestrator:
    """Coordinates all stages of FRESHFOOD_ANALYTICS_AGENT with strict HITL gating."""

    def __init__(self, config: PipelineConfig) -> None:
        self.config = config
        self.config.ensure_output_dirs()
        self.loggers = setup_loggers(self.config.logs_dir)
        self.hitl = HITLController(self.config.logs_dir, hitl_logger=self.loggers["hitl"])

    def _archive_previous_processed(self, run_tag: str) -> Optional[str]:
        """Archive existing processed files into a versioned backup folder before overwriting."""
        existing_files = [p for p in self.config.processed_dir.iterdir() if p.is_file()]
        if not existing_files:
            return None
        backup_dir = self.config.processed_dir / "history" / f"backup_before_{run_tag}"
        backup_dir.mkdir(parents=True, exist_ok=True)
        for src in existing_files:
            shutil.copy2(src, backup_dir / src.name)
        self.loggers["pipeline"].info("Archived %d existing processed artifact(s) to %s", len(existing_files), backup_dir)
        return str(backup_dir)

    def _archive_previous_reports(self, run_tag: str) -> Optional[str]:
        """Archive existing markdown reports into a versioned backup folder before stage rerun."""
        existing_reports = [p for p in self.config.reports_dir.iterdir() if p.is_file()]
        if not existing_reports:
            return None
        backup_dir = self.config.reports_dir / "history" / f"backup_before_{run_tag}"
        backup_dir.mkdir(parents=True, exist_ok=True)
        for src in existing_reports:
            shutil.copy2(src, backup_dir / src.name)
        self.loggers["pipeline"].info("Archived %d existing report(s) to %s", len(existing_reports), backup_dir)
        return str(backup_dir)

    def _existing_downstream_checkpoints(self, from_checkpoint: str) -> List[str]:
        """Identify downstream checkpoints that already have output artifacts on disk."""
        idx = CHECKPOINT_ORDER.index(from_checkpoint)
        artifact_markers = {
            "CP1": [self.config.processed_dir / "profiling_report.json", self.config.reports_dir / "profiling_report.md"],
            "CP2": [self.config.processed_dir / "clean.csv", self.config.reports_dir / "data_validation_report.md"],
            "CP3": [self.config.processed_dir / "integrated.parquet", self.config.processed_dir / "eda_stats.json"],
            "CP4": [self.config.processed_dir / "kpi_summary.csv", self.config.processed_dir / "diagnostic_gp_decomposition.json"],
            "CP5": [self.config.reports_dir / "freshfood_analytics_report.md"],
        }
        affected: List[str] = []
        for cp in CHECKPOINT_ORDER[idx + 1 :]:
            if any(p.exists() for p in artifact_markers.get(cp, [])):
                affected.append(cp)
        return affected

    def _execute_stage(
        self,
        stage_name: str,
        fn: Callable[[], Any],
        stage_records: List[Dict[str, Any]],
    ) -> Any:
        """Run a stage with timing, structured logging, and error capture."""
        t0 = time.perf_counter()
        ts_start = datetime.now(timezone.utc).isoformat()
        self.loggers["pipeline"].info("STAGE_START | stage=%s", stage_name)
        try:
            result = fn()
            duration_ms = int((time.perf_counter() - t0) * 1000)
            ts_end = datetime.now(timezone.utc).isoformat()
            stage_records.append(
                {
                    "stage": stage_name,
                    "status": "COMPLETED",
                    "start_time": ts_start,
                    "end_time": ts_end,
                    "duration_ms": duration_ms,
                    "error": None,
                }
            )
            self.loggers["pipeline"].info("STAGE_END | stage=%s | status=COMPLETED | duration_ms=%d", stage_name, duration_ms)
            return result
        except Exception as exc:
            duration_ms = int((time.perf_counter() - t0) * 1000)
            ts_end = datetime.now(timezone.utc).isoformat()
            stage_records.append(
                {
                    "stage": stage_name,
                    "status": "FAILED",
                    "start_time": ts_start,
                    "end_time": ts_end,
                    "duration_ms": duration_ms,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
            self.loggers["pipeline"].error(
                "STAGE_FAILED | stage=%s | duration_ms=%d | error=%s: %s",
                stage_name,
                duration_ms,
                type(exc).__name__,
                exc,
            )
            raise

    def _persist_run_summary(self, summary: Dict[str, Any]) -> None:
        runs_log = self.config.logs_dir / "pipeline_runs.jsonl"
        with open(runs_log, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(summary, ensure_ascii=False) + "\n")
        latest_path = self.config.logs_dir / "latest_run_state.json"
        with open(latest_path, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, ensure_ascii=False, indent=2)

    def _pause_at_checkpoint(
        self,
        checkpoint_id: str,
        run_id: str,
        data_version: str,
        stage_records: List[Dict[str, Any]],
        outputs: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Mark checkpoint PENDING (if not REJECTED) and halt execution cleanly."""
        cur_state = self.hitl.get_state(checkpoint_id)
        if cur_state["status"] != "REJECTED":
            cur_state = self.hitl.mark_pending(checkpoint_id, run_id=run_id, data_version=data_version)

        summary = {
            "run_id": run_id,
            "data_version": data_version,
            "pipeline_status": f"STOPPED_AT_{checkpoint_id}",
            "current_checkpoint": checkpoint_id,
            "checkpoint_status": cur_state["status"],
            "checkpoint_description": CHECKPOINT_DESCRIPTIONS[checkpoint_id],
            "checkpoint_reason": cur_state.get("reason", ""),
            "stages": stage_records,
            "outputs_summary": outputs,
            "hitl_states": self.hitl.get_all_states(),
        }
        self._persist_run_summary(summary)
        self.loggers["pipeline"].info(
            "PIPELINE_PAUSED | run_id=%s | checkpoint=%s | status=%s",
            run_id,
            checkpoint_id,
            cur_state["status"],
        )
        return summary

    def _check_cancelled(self, cancel_check: Optional[Callable[[], bool]], stage_name: str) -> None:
        """Abort cleanly if an external cancellation signal (e.g. Exit Demo) fired."""
        if cancel_check is not None and cancel_check():
            self.loggers["pipeline"].warning("PIPELINE_CANCELLED | stage=%s", stage_name)
            raise PipelineCancelledError(
                f"Phiên xử lý đã bị hủy trước/trong bước '{stage_name}'; dừng ghi dữ liệu ngay lập tức."
            )

    def run(
        self,
        generate_charts: bool = True,
        run_id_override: Optional[str] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> Dict[str, Any]:
        """Run pipeline from Stage 1 up to the first checkpoint not yet APPROVED.

        When ``run_id_override`` is provided (e.g. resuming an active Demo Run),
        reuses that exact Run ID instead of minting a new one and never re-runs
        completed stages whose checkpoints are already APPROVED.
        When ``cancel_check`` returns True, halts immediately without persisting further writes.
        """
        run_id = run_id_override or generate_run_id()
        stage_records: List[Dict[str, Any]] = []
        outputs: Dict[str, Any] = {}
        self.loggers["pipeline"].info("PIPELINE_START | run_id=%s | data_dir=%s", run_id, self.config.data_dir)

        try:
            self._check_cancelled(cancel_check, "DATA_INGESTION")
            # Stage 1: Data Ingestion & Manifest SHA-256 Verification
            manifest_report = self._execute_stage(
                "DATA_INGESTION",
                lambda: verify_manifest_and_files(self.config, dq_logger=self.loggers["data_quality"], include_replay=False),
                stage_records,
            )
            data_version = manifest_report["data_version"]
            outputs["integrity_status"] = STATUS_VERIFIED
            outputs["data_version"] = data_version
            self._check_cancelled(cancel_check, "AFTER_DATA_INGESTION")

            # Invalidate stale approvals if source data hash changed
            invalidated = self.hitl.invalidate_on_data_change(data_version, run_id=run_id)
            if invalidated:
                outputs["invalidated_checkpoints"] = invalidated

            # Stage 2: Data Profiling (halt immediately if CP1 is REJECTED; rerun if PENDING/STALE or missing)
            if self.hitl.get_state("CP1")["status"] == "REJECTED":
                return self._pause_at_checkpoint("CP1", run_id, data_version, stage_records, outputs)
            profiling_json = self.config.processed_dir / "profiling_report.json"
            if not self.hitl.is_approved("CP1", data_version) or not profiling_json.exists():
                self._check_cancelled(cancel_check, "DATA_PROFILING")
                self._archive_previous_processed(run_id)
                profiling = self._execute_stage(
                    "DATA_PROFILING",
                    lambda: run_profiling(self.config, run_id=run_id, dq_logger=self.loggers["data_quality"]),
                    stage_records,
                )
                outputs["profiling_summary"] = profiling["historical_2025_summary"]
                self._check_cancelled(cancel_check, "AFTER_DATA_PROFILING")

            # Gate CP1: MUST be APPROVED before official Data Cleaning
            if not self.hitl.is_approved("CP1", data_version):
                return self._pause_at_checkpoint("CP1", run_id, data_version, stage_records, outputs)

            # Stage 3 & 4: Data Cleaning & Data Validation (Reconciliation)
            if self.hitl.get_state("CP2")["status"] == "REJECTED":
                return self._pause_at_checkpoint("CP2", run_id, data_version, stage_records, outputs)
            clean_csv = self.config.processed_dir / "clean.csv"
            if not self.hitl.is_approved("CP2", data_version) or not clean_csv.exists():
                self._check_cancelled(cancel_check, "DATA_CLEANING_AND_VALIDATION")
                recon = self._execute_stage(
                    "DATA_CLEANING_AND_VALIDATION",
                    lambda: run_cleaning(self.config, run_id=run_id, dq_logger=self.loggers["data_quality"]),
                    stage_records,
                )
                outputs["reconciliation_summary"] = recon
                self._check_cancelled(cancel_check, "AFTER_DATA_CLEANING")

            # Gate CP2: MUST be APPROVED before Integration & EDA
            if not self.hitl.is_approved("CP2", data_version):
                return self._pause_at_checkpoint("CP2", run_id, data_version, stage_records, outputs)

            # Stage 5 & 6: Data Integration & EDA
            if self.hitl.get_state("CP3")["status"] == "REJECTED":
                return self._pause_at_checkpoint("CP3", run_id, data_version, stage_records, outputs)
            integrated_pq = self.config.processed_dir / "integrated.parquet"
            if not self.hitl.is_approved("CP3", data_version) or not integrated_pq.exists():
                self._check_cancelled(cancel_check, "DATA_INTEGRATION")
                integ = self._execute_stage(
                    "DATA_INTEGRATION",
                    lambda: run_integration(self.config, run_id=run_id, dq_logger=self.loggers["data_quality"]),
                    stage_records,
                )
                outputs["integration_summary"] = integ
                self._check_cancelled(cancel_check, "EDA")

                # Stage 6: EDA
                eda = self._execute_stage(
                    "EDA",
                    lambda: run_eda_analysis(
                        self.config,
                        run_id=run_id,
                        dq_logger=self.loggers["data_quality"],
                        generate_charts=generate_charts,
                    ),
                    stage_records,
                )
                outputs["eda_completed_rows"] = eda["completed_rows_total"]
                self._check_cancelled(cancel_check, "AFTER_EDA")

            # Gate CP3: MUST be APPROVED before KPI Engine & Diagnostic Analysis
            if not self.hitl.is_approved("CP3", data_version):
                return self._pause_at_checkpoint("CP3", run_id, data_version, stage_records, outputs)

            # Stage 7: KPI Engine & Stage 8: Diagnostic Analysis
            if self.hitl.get_state("CP4")["status"] == "REJECTED":
                return self._pause_at_checkpoint("CP4", run_id, data_version, stage_records, outputs)
            kpi_csv = self.config.processed_dir / "kpi_summary.csv"
            diag_json = self.config.processed_dir / "diagnostic_gp_decomposition.json"
            if not self.hitl.is_approved("CP4", data_version) or not kpi_csv.exists() or not diag_json.exists():
                self._check_cancelled(cancel_check, "KPI_ENGINE")
                kpi_res = self._execute_stage(
                    "KPI_ENGINE",
                    lambda: run_kpi_engine(self.config, run_id=run_id, dq_logger=self.loggers["data_quality"]),
                    stage_records,
                )
                outputs["kpi_reconciliation"] = kpi_res["reconciliation"]
                self._check_cancelled(cancel_check, "DIAGNOSTIC_ANALYSIS")

                diag_res = self._execute_stage(
                    "DIAGNOSTIC_ANALYSIS",
                    lambda: run_diagnostic_analysis(self.config, run_id=run_id, dq_logger=self.loggers["data_quality"]),
                    stage_records,
                )
                outputs["diagnostic_delta_gp"] = diag_res["decomposition"]["total_delta_gross_profit"]
                self._check_cancelled(cancel_check, "AFTER_DIAGNOSTIC")

            # Gate CP4: MUST be APPROVED before Report Draft
            if not self.hitl.is_approved("CP4", data_version):
                return self._pause_at_checkpoint("CP4", run_id, data_version, stage_records, outputs)

            # Stage 9: Report Draft (labeled DRAFT - NOT APPROVED)
            if self.hitl.get_state("CP5")["status"] == "REJECTED":
                return self._pause_at_checkpoint("CP5", run_id, data_version, stage_records, outputs)
            if not self.hitl.is_approved("CP5", data_version):
                self._check_cancelled(cancel_check, "REPORT_DRAFT")
                draft_res = self._execute_stage(
                    "REPORT_DRAFT",
                    lambda: generate_final_report(
                        self.config,
                        run_id=run_id,
                        data_version=data_version,
                        hitl=self.hitl,
                        official_release=False,
                    ),
                    stage_records,
                )
                outputs["report_draft"] = draft_res
                self._check_cancelled(cancel_check, "AFTER_REPORT_DRAFT")
                return self._pause_at_checkpoint("CP5", run_id, data_version, stage_records, outputs)

            # Stage 10: Official Report Release (ONLY after CP5 == APPROVED)
            self._check_cancelled(cancel_check, "OFFICIAL_REPORT")
            official_res = self._execute_stage(
                "OFFICIAL_REPORT",
                lambda: generate_final_report(
                    self.config,
                    run_id=run_id,
                    data_version=data_version,
                    hitl=self.hitl,
                    official_release=True,
                ),
                stage_records,
            )
            outputs["official_report"] = official_res
            self._check_cancelled(cancel_check, "AFTER_OFFICIAL_REPORT")
            summary = {
                "run_id": run_id,
                "data_version": data_version,
                "pipeline_status": STATUS_RELEASED,
                "current_checkpoint": "CP5",
                "checkpoint_status": "APPROVED",
                "stages": stage_records,
                "outputs_summary": outputs,
                "hitl_states": self.hitl.get_all_states(),
            }
            self._persist_run_summary(summary)
            self.loggers["pipeline"].info("PIPELINE_RELEASED | run_id=%s", run_id)
            return summary

        except PipelineCancelledError:
            # Strictly do NOT write further run summaries or mutate outputs once cancelled
            raise
        except Exception as exc:
            fail_summary = {
                "run_id": run_id,
                "pipeline_status": "HALTED_ON_ERROR",
                "error": f"{type(exc).__name__}: {exc}",
                "stages": stage_records,
                "outputs_summary": outputs,
                "hitl_states": self.hitl.get_all_states(),
            }
            self._persist_run_summary(fail_summary)
            raise

    def rerun_rejected_stage(
        self,
        checkpoint_id: str,
        generate_charts: bool = True,
        run_id_override: Optional[str] = None,
        cancel_check: Optional[Callable[[], bool]] = None,
    ) -> Dict[str, Any]:
        """Re-execute a REJECTED or STALE stage to produce a new result version and require fresh human APPROVE.

        Guarantees:
        - Never auto-approves the re-run checkpoint (transitions to PENDING with incremented ``stage_version``).
        - Requires all upstream checkpoints to already be validly APPROVED for current ``data_version``.
        - Archives previous processed outputs and reports before overwriting so old versions are preserved.
        - Marks any affected downstream checkpoints as ``STALE``.
        """
        if checkpoint_id not in CHECKPOINT_ORDER:
            raise HITLCheckpointError(f"Unknown checkpoint_id '{checkpoint_id}'.")

        self._check_cancelled(cancel_check, f"RERUN_{checkpoint_id}")
        run_id = run_id_override or generate_run_id()
        stage_records: List[Dict[str, Any]] = []
        outputs: Dict[str, Any] = {}

        # Stage 1: Verify manifest & compute fresh data_version
        manifest_report = self._execute_stage(
            "DATA_INGESTION",
            lambda: verify_manifest_and_files(self.config, dq_logger=self.loggers["data_quality"], include_replay=False),
            stage_records,
        )
        data_version = manifest_report["data_version"]
        outputs["integrity_status"] = STATUS_VERIFIED
        outputs["data_version"] = data_version

        # Invalidate stale approvals if source data changed
        invalidated = self.hitl.invalidate_on_data_change(data_version, run_id=run_id)
        if invalidated:
            outputs["invalidated_checkpoints"] = invalidated

        cur_state = self.hitl.get_state(checkpoint_id)
        if cur_state["status"] == "APPROVED" and cur_state.get("data_version") == data_version:
            raise HITLCheckpointError(
                f"Checkpoint {checkpoint_id} đã ở trạng thái APPROVED cho phiên bản dữ liệu hiện tại."
            )

        # Verify all preceding checkpoints are validly APPROVED
        idx = CHECKPOINT_ORDER.index(checkpoint_id)
        for prev_cp in CHECKPOINT_ORDER[:idx]:
            self.hitl.require_approved(prev_cp, data_version)

        new_stage_version = int(cur_state.get("stage_version") or 1) + 1
        backup_tag = f"{run_id}_{checkpoint_id}_v{new_stage_version}"
        outputs["backup_processed_dir"] = self._archive_previous_processed(backup_tag)
        outputs["backup_reports_dir"] = self._archive_previous_reports(backup_tag)

        # Execute ONLY the stage corresponding to checkpoint_id
        if checkpoint_id == "CP1":
            prof = self._execute_stage(
                "DATA_PROFILING",
                lambda: run_profiling(self.config, run_id=run_id, dq_logger=self.loggers["data_quality"]),
                stage_records,
            )
            outputs["profiling_summary"] = prof["historical_2025_summary"]
        elif checkpoint_id == "CP2":
            recon = self._execute_stage(
                "DATA_CLEANING_AND_VALIDATION",
                lambda: run_cleaning(self.config, run_id=run_id, dq_logger=self.loggers["data_quality"]),
                stage_records,
            )
            outputs["reconciliation_summary"] = recon
        elif checkpoint_id == "CP3":
            integ = self._execute_stage(
                "DATA_INTEGRATION",
                lambda: run_integration(self.config, run_id=run_id, dq_logger=self.loggers["data_quality"]),
                stage_records,
            )
            outputs["integration_summary"] = integ
            eda = self._execute_stage(
                "EDA",
                lambda: run_eda_analysis(
                    self.config,
                    run_id=run_id,
                    dq_logger=self.loggers["data_quality"],
                    generate_charts=generate_charts,
                ),
                stage_records,
            )
            outputs["eda_completed_rows"] = eda["completed_rows_total"]
        elif checkpoint_id == "CP4":
            kpi_res = self._execute_stage(
                "KPI_ENGINE",
                lambda: run_kpi_engine(self.config, run_id=run_id, dq_logger=self.loggers["data_quality"]),
                stage_records,
            )
            outputs["kpi_reconciliation"] = kpi_res["reconciliation"]
            diag_res = self._execute_stage(
                "DIAGNOSTIC_ANALYSIS",
                lambda: run_diagnostic_analysis(self.config, run_id=run_id, dq_logger=self.loggers["data_quality"]),
                stage_records,
            )
            outputs["diagnostic_delta_gp"] = diag_res["decomposition"]["total_delta_gross_profit"]
        elif checkpoint_id == "CP5":
            draft_res = self._execute_stage(
                "REPORT_DRAFT",
                lambda: generate_final_report(
                    self.config,
                    run_id=run_id,
                    data_version=data_version,
                    hitl=self.hitl,
                    official_release=False,
                ),
                stage_records,
            )
            outputs["report_draft"] = draft_res

        # Transition checkpoint to PENDING with incremented stage_version (NEVER auto-approved!)
        new_cp_state = self.hitl.mark_pending_after_rerun(
            checkpoint_id=checkpoint_id,
            run_id=run_id,
            data_version=data_version,
            stage_version=new_stage_version,
        )

        # Mark all affected downstream checkpoints as STALE so outdated results can never be reused
        affected_ds = self._existing_downstream_checkpoints(checkpoint_id)
        stale_downstream = self.hitl.mark_downstream_stale(
            from_checkpoint=checkpoint_id,
            run_id=run_id,
            data_version=data_version,
            affected_checkpoints=affected_ds,
        )
        outputs["stage_version"] = new_stage_version
        outputs["stale_downstream"] = stale_downstream

        summary = {
            "run_id": run_id,
            "data_version": data_version,
            "pipeline_status": f"STOPPED_AT_{checkpoint_id}",
            "current_checkpoint": checkpoint_id,
            "checkpoint_status": new_cp_state["status"],
            "stage_version": new_stage_version,
            "rerun": True,
            "stale_downstream": stale_downstream,
            "checkpoint_description": CHECKPOINT_DESCRIPTIONS[checkpoint_id],
            "checkpoint_reason": new_cp_state.get("reason", ""),
            "stages": stage_records,
            "outputs_summary": outputs,
            "hitl_states": self.hitl.get_all_states(),
        }
        self._persist_run_summary(summary)
        self.loggers["pipeline"].info(
            "PIPELINE_STAGE_RERUN | run_id=%s | checkpoint=%s | stage_version=v%d | stale_downstream=%s",
            run_id,
            checkpoint_id,
            new_stage_version,
            stale_downstream,
        )
        return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run FRESHFOOD_ANALYTICS_AGENT pipeline up to next HITL checkpoint.")
    parser.add_argument("--data-dir", type=Path, default=None, help="Override configured data directory.")
    parser.add_argument("--no-charts", action="store_true", help="Skip generating matplotlib charts during EDA.")
    args = parser.parse_args()

    cfg = PipelineConfig.load(data_dir=args.data_dir)
    orchestrator = PipelineOrchestrator(cfg)
    result = orchestrator.run(generate_charts=not args.no_charts)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
