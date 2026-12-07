"""Isolated Demo Mode Controller for FRESHFOOD_ANALYTICS_AGENT.

Executes the REAL end-to-end pipeline (``PipelineOrchestrator`` + ``HITLController``)
against read-only source CSVs inside a dedicated sandbox folder
``demo_runs/<DEMO_RUN_ID>/`` so Production data, Production KPI outputs, and
Production HITL history (``logs/hitl_state.json``, ``logs/hitl_history.jsonl``,
``logs/hitl_audit.log``, ``logs/latest_run_state.json``) are NEVER modified.

Workflow demonstrated end-to-end:
Data Ingestion -> Data Profiling -> CP1 -> Data Cleaning -> CP2 ->
Data Integration & EDA -> CP3 -> KPI & Diagnostic -> CP4 ->
Draft Report -> CP5 -> Released Report
"""

from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import PipelineConfig
from .hitl_controller import CHECKPOINT_DESCRIPTIONS, CHECKPOINT_ORDER, HITLCheckpointError, HITLController
from .logging_config import setup_loggers
from .pipeline_orchestrator import PipelineCancelledError, PipelineOrchestrator
from .ui_service import load_dashboard_snapshot

DEMO_STAGE_FLOW: List[Dict[str, str]] = [
    {"id": "INGESTION", "label": "Data Ingestion", "checkpoint": "CP1"},
    {"id": "PROFILING", "label": "Data Profiling", "checkpoint": "CP1"},
    {"id": "CP1", "label": "CP1 Approval", "checkpoint": "CP1"},
    {"id": "CLEANING", "label": "Data Cleaning", "checkpoint": "CP2"},
    {"id": "CP2", "label": "CP2 Approval", "checkpoint": "CP2"},
    {"id": "INTEGRATION_EDA", "label": "Integration & EDA", "checkpoint": "CP3"},
    {"id": "CP3", "label": "CP3 Approval", "checkpoint": "CP3"},
    {"id": "KPI_DIAG", "label": "KPI & Diagnostic", "checkpoint": "CP4"},
    {"id": "CP4", "label": "CP4 Approval", "checkpoint": "CP4"},
    {"id": "DRAFT_REPORT", "label": "Draft Report", "checkpoint": "CP5"},
    {"id": "CP5", "label": "CP5 Approval", "checkpoint": "CP5"},
    {"id": "RELEASED_REPORT", "label": "Released Report", "checkpoint": "CP5"},
]


def generate_demo_run_id() -> str:
    """Generate a unique Demo Run ID clearly prefixed with DEMO-."""
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"DEMO-{ts}-{uuid.uuid4().hex[:6].upper()}"


class DemoModeError(RuntimeError):
    """Raised on invalid Demo Mode operations or isolation violations."""


class DemoCancelledError(DemoModeError):
    """Raised when a Demo Run was cancelled/exited so no further writes are allowed."""


_CANCEL_LOCK = threading.Lock()
_CANCEL_EVENTS: Dict[str, threading.Event] = {}


def _get_cancel_event(demo_dir: Path) -> threading.Event:
    key = str(demo_dir.resolve())
    with _CANCEL_LOCK:
        ev = _CANCEL_EVENTS.get(key)
        if ev is None:
            ev = threading.Event()
            _CANCEL_EVENTS[key] = ev
        return ev


class DemoController:
    """Manages strictly isolated Demo Runs under ``<project_root>/demo_runs/``."""

    def __init__(
        self,
        prod_config: PipelineConfig,
        demo_root: Optional[Path] = None,
    ) -> None:
        self.prod_config = prod_config
        self.demo_root = (Path(demo_root) if demo_root else (prod_config.project_root / "demo_runs")).resolve()
        self.demo_root.mkdir(parents=True, exist_ok=True)

    def _demo_dir(self, demo_run_id: str) -> Path:
        safe_id = Path(demo_run_id).name
        if not safe_id or not safe_id.startswith("DEMO-"):
            raise DemoModeError(f"Invalid demo_run_id '{demo_run_id}'. Must start with 'DEMO-'.")
        return (self.demo_root / safe_id).resolve()

    def _meta_path(self, demo_run_id: str) -> Path:
        return self._demo_dir(demo_run_id) / "demo_meta.json"

    def _cancel_marker_path(self, demo_run_id: str) -> Path:
        return self._demo_dir(demo_run_id) / ".cancelled"

    def _history_index_path(self) -> Path:
        return self.demo_root / "demo_history_index.jsonl"

    def is_demo_cancelled(self, demo_run_id: str) -> bool:
        """Return True if this Demo Run has been cancelled or ended (in-memory event or disk marker)."""
        demo_dir = self._demo_dir(demo_run_id)
        if _get_cancel_event(demo_dir).is_set():
            return True
        if self._cancel_marker_path(demo_run_id).exists():
            return True
        meta_p = self._meta_path(demo_run_id)
        if meta_p.exists():
            try:
                if json.loads(meta_p.read_text(encoding="utf-8")).get("status") == "ENDED":
                    return True
            except Exception:
                return False
        return False

    def _assert_active(self, demo_run_id: str) -> Dict[str, Any]:
        meta = self._read_meta(demo_run_id)
        if meta.get("status") == "ENDED" or self.is_demo_cancelled(demo_run_id):
            raise DemoCancelledError(
                f"Phiên Demo '{demo_run_id}' đã kết thúc hoặc bị hủy. Không cho phép tiếp tục ghi dữ liệu."
            )
        return meta

    def _append_demo_history_index(self, entry: Dict[str, Any]) -> None:
        """Append Demo lifecycle record to isolated demo_runs/demo_history_index.jsonl (never touches Production)."""
        self.demo_root.mkdir(parents=True, exist_ok=True)
        with open(self._history_index_path(), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def request_cancel_demo_run(self, demo_run_id: str, reason: str = "USER_EXIT_DEMO") -> None:
        """Signal immediate cancellation (both in-memory threading.Event and disk marker) for any active Demo task."""
        demo_dir = self._demo_dir(demo_run_id)
        _get_cancel_event(demo_dir).set()
        if demo_dir.exists():
            marker = self._cancel_marker_path(demo_run_id)
            marker.write_text(
                json.dumps(
                    {
                        "demo_run_id": demo_run_id,
                        "cancelled_at": datetime.now(timezone.utc).isoformat(),
                        "reason": reason,
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

    def _read_meta(self, demo_run_id: str) -> Dict[str, Any]:
        p = self._meta_path(demo_run_id)
        if not p.exists():
            raise DemoModeError(f"Demo Run '{demo_run_id}' does not exist.")
        return json.loads(p.read_text(encoding="utf-8"))

    def _write_meta(self, demo_run_id: str, meta: Dict[str, Any]) -> None:
        p = self._meta_path(demo_run_id)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    def get_demo_config(self, demo_run_id: str) -> PipelineConfig:
        """Build an isolated PipelineConfig for a Demo Run, verified separate from Production."""
        demo_dir = self._demo_dir(demo_run_id)
        demo_cfg = PipelineConfig.load(
            data_dir=self.prod_config.data_dir,
            project_root=self.prod_config.project_root,
            output_root=demo_dir,
        )
        # Strict defense-in-depth isolation guards (NEVER touch Production outputs/logs)
        if demo_cfg.logs_dir == self.prod_config.logs_dir:
            raise DemoModeError("Isolation violation: Demo logs_dir matches Production logs_dir.")
        if demo_cfg.processed_dir == self.prod_config.processed_dir:
            raise DemoModeError("Isolation violation: Demo processed_dir matches Production processed_dir.")
        if demo_cfg.reports_dir == self.prod_config.reports_dir:
            raise DemoModeError("Isolation violation: Demo reports_dir matches Production reports_dir.")
        return demo_cfg

    def start_demo_run(self, generate_charts: bool = False) -> Dict[str, Any]:
        """Create a brand-new isolated Demo Run, run Ingestion + Profiling, and stop at CP1 (PENDING)."""
        demo_run_id = generate_demo_run_id()
        demo_cfg = self.get_demo_config(demo_run_id)
        demo_cfg.ensure_output_dirs()

        orch = PipelineOrchestrator(demo_cfg)
        result = orch.run(generate_charts=generate_charts, run_id_override=demo_run_id)

        now = datetime.now(timezone.utc).isoformat()
        meta: Dict[str, Any] = {
            "run_type": "DEMO",
            "demo_run_id": demo_run_id,
            "created_at": now,
            "updated_at": now,
            "status": "ACTIVE",
            "data_version": result.get("data_version", ""),
            "latest_stage_run_id": demo_run_id,
            "pipeline_status": result.get("pipeline_status", "STOPPED_AT_CP1"),
            "current_checkpoint": result.get("current_checkpoint", "CP1"),
            "checkpoint_status": result.get("checkpoint_status", "PENDING"),
            "sandbox_dir": str(self._demo_dir(demo_run_id)),
            "stage_executions": [
                {
                    "timestamp": now,
                    "stage_run_id": demo_run_id,
                    "pipeline_status": result.get("pipeline_status", ""),
                    "current_checkpoint": result.get("current_checkpoint", ""),
                    "checkpoint_status": result.get("checkpoint_status", ""),
                    "stages_executed": [s.get("stage") for s in result.get("stages", [])],
                }
            ],
        }
        self._write_meta(demo_run_id, meta)
        return {
            "demo_run_id": demo_run_id,
            "run_type": "DEMO",
            "meta": meta,
            "orchestrator_result": result,
            "snapshot": self.load_demo_snapshot(demo_run_id),
        }

    def run_next_stage(self, demo_run_id: str, generate_charts: bool = False) -> Dict[str, Any]:
        """Resume an active Demo Run using the EXACT SAME Demo Run ID (never mints a new Run ID)."""
        meta = self._assert_active(demo_run_id)

        demo_cfg = self.get_demo_config(demo_run_id)
        orch = PipelineOrchestrator(demo_cfg)
        try:
            result = orch.run(
                generate_charts=generate_charts,
                run_id_override=demo_run_id,
                cancel_check=lambda: self.is_demo_cancelled(demo_run_id),
            )
        except PipelineCancelledError as exc:
            raise DemoCancelledError(str(exc)) from exc

        # Re-check cancellation before committing demo_meta.json updates
        if self.is_demo_cancelled(demo_run_id):
            raise DemoCancelledError(
                f"Phiên Demo '{demo_run_id}' đã bị hủy trong quá trình xử lý; đã dừng ghi dữ liệu."
            )

        now = datetime.now(timezone.utc).isoformat()
        meta["updated_at"] = now
        meta["data_version"] = result.get("data_version", meta.get("data_version", ""))
        meta["latest_stage_run_id"] = demo_run_id
        meta["pipeline_status"] = result.get("pipeline_status", "")
        meta["current_checkpoint"] = result.get("current_checkpoint", "")
        meta["checkpoint_status"] = result.get("checkpoint_status", "")
        if result.get("pipeline_status") == "RELEASED":
            meta["status"] = "COMPLETED"
        meta.setdefault("stage_executions", []).append(
            {
                "timestamp": now,
                "stage_run_id": demo_run_id,
                "pipeline_status": result.get("pipeline_status", ""),
                "current_checkpoint": result.get("current_checkpoint", ""),
                "checkpoint_status": result.get("checkpoint_status", ""),
                "stages_executed": [s.get("stage") for s in result.get("stages", [])],
            }
        )
        self._write_meta(demo_run_id, meta)
        return {
            "demo_run_id": demo_run_id,
            "run_type": "DEMO",
            "meta": meta,
            "orchestrator_result": result,
            "snapshot": self.load_demo_snapshot(demo_run_id),
        }

    def approve_checkpoint(
        self,
        demo_run_id: str,
        checkpoint_id: str,
        approver: str,
        reason: str,
    ) -> Dict[str, Any]:
        """Record an explicit human APPROVED decision inside the isolated Demo Run (strict sequential gating)."""
        meta = self._assert_active(demo_run_id)

        demo_cfg = self.get_demo_config(demo_run_id)
        loggers = setup_loggers(demo_cfg.logs_dir)
        hitl = HITLController(demo_cfg.logs_dir, hitl_logger=loggers["hitl"])

        data_version = meta.get("data_version", "")
        if not data_version:
            raise HITLCheckpointError("Thiếu data_version cho Demo Run.")

        # Enforce that ALL required artifacts of the stage preceding this checkpoint have completed cleanly
        required_artifacts: Dict[str, List[Path]] = {
            "CP1": [
                demo_cfg.processed_dir / "profiling_report.json",
                demo_cfg.reports_dir / "profiling_report.md",
            ],
            "CP2": [
                demo_cfg.processed_dir / "clean.csv",
                demo_cfg.processed_dir / "quarantine.csv",
                demo_cfg.processed_dir / "duplicates.csv",
                demo_cfg.processed_dir / "reconciliation_audit.json",
                demo_cfg.reports_dir / "data_validation_report.md",
            ],
            "CP3": [
                demo_cfg.processed_dir / "integrated.parquet",
                demo_cfg.processed_dir / "eda_stats.json",
                demo_cfg.reports_dir / "eda_report.md",
            ],
            "CP4": [
                demo_cfg.processed_dir / "kpi_summary.csv",
                demo_cfg.processed_dir / "diagnostic_gp_decomposition.json",
                demo_cfg.reports_dir / "diagnostic_summary.md",
            ],
            "CP5": [
                demo_cfg.reports_dir / "freshfood_analytics_report.md",
            ],
        }
        missing = [p.name for p in required_artifacts.get(checkpoint_id, []) if not p.exists()]
        if missing:
            raise HITLCheckpointError(
                f"Không thể phê duyệt {checkpoint_id} vì giai đoạn xử lý tương ứng chưa hoàn tất "
                f"(thiếu: {', '.join(missing)}). Hãy tiếp tục chạy giai đoạn này trước."
            )

        if checkpoint_id == "CP2":
            audit = json.loads((demo_cfg.processed_dir / "reconciliation_audit.json").read_text(encoding="utf-8"))
            if not audit.get("reconciliation_passed") or not audit.get("partition_disjoint_passed"):
                raise HITLCheckpointError(
                    "Không thể phê duyệt CP2 vì kiểm tra đối soát Data Cleaning chưa đạt."
                )

        dec = hitl.approve(
            checkpoint_id=checkpoint_id,
            approver=approver,
            reason=reason or f"Phê duyệt {checkpoint_id} trong Demo Mode ({demo_run_id}).",
            run_id=demo_run_id,
            data_version=data_version,
        )
        # Synchronize demo_meta.json with canonical HITL state immediately
        meta["updated_at"] = datetime.now(timezone.utc).isoformat()
        meta["current_checkpoint"] = checkpoint_id
        meta["checkpoint_status"] = "APPROVED"
        meta["pipeline_status"] = f"READY_AFTER_{checkpoint_id}"
        self._write_meta(demo_run_id, meta)
        return dec

    def approve_and_advance(
        self,
        demo_run_id: str,
        checkpoint_id: str,
        approver: str,
        reason: str,
        generate_charts: bool = False,
    ) -> Dict[str, Any]:
        """Approve a checkpoint explicitly and immediately execute the unlocked next stage.

        Reuses the exact same ``demo_run_id`` and halts cleanly at the next checkpoint
        (which remains ``PENDING`` — never auto-approved).
        """
        dec = self.approve_checkpoint(demo_run_id, checkpoint_id, approver, reason)
        next_res = self.run_next_stage(demo_run_id, generate_charts=generate_charts)
        return {
            "decision": dec,
            "next_stage": next_res,
        }

    def reject_checkpoint(
        self,
        demo_run_id: str,
        checkpoint_id: str,
        approver: str,
        reason: str,
    ) -> Dict[str, Any]:
        """Record an explicit human REJECTED decision inside the isolated Demo Run and halt downstream flow."""
        meta = self._assert_active(demo_run_id)

        demo_cfg = self.get_demo_config(demo_run_id)
        loggers = setup_loggers(demo_cfg.logs_dir)
        hitl = HITLController(demo_cfg.logs_dir, hitl_logger=loggers["hitl"])

        # Detect any downstream checkpoints that already have outputs on disk so they become STALE
        orch = PipelineOrchestrator(demo_cfg)
        affected_ds = orch._existing_downstream_checkpoints(checkpoint_id)

        dec = hitl.reject(
            checkpoint_id=checkpoint_id,
            approver=approver,
            reason=reason,
            run_id=demo_run_id,
            data_version=meta.get("data_version", ""),
            affected_downstream=affected_ds,
        )
        meta["status"] = "ACTIVE"
        meta["updated_at"] = datetime.now(timezone.utc).isoformat()
        meta["pipeline_status"] = f"STOPPED_AT_{checkpoint_id}"
        meta["current_checkpoint"] = checkpoint_id
        meta["checkpoint_status"] = "REJECTED"
        self._write_meta(demo_run_id, meta)
        return dec

    def rerun_rejected_stage(
        self,
        demo_run_id: str,
        checkpoint_id: str,
        generate_charts: bool = False,
    ) -> Dict[str, Any]:
        """Re-run a REJECTED or STALE stage inside the isolated Demo Run to create a new result version.

        Requires fresh human review and APPROVE afterwards (never auto-approves).
        """
        meta = self._assert_active(demo_run_id)

        demo_cfg = self.get_demo_config(demo_run_id)
        orch = PipelineOrchestrator(demo_cfg)
        try:
            result = orch.rerun_rejected_stage(
                checkpoint_id=checkpoint_id,
                generate_charts=generate_charts,
                run_id_override=demo_run_id,
                cancel_check=lambda: self.is_demo_cancelled(demo_run_id),
            )
        except PipelineCancelledError as exc:
            raise DemoCancelledError(str(exc)) from exc

        if self.is_demo_cancelled(demo_run_id):
            raise DemoCancelledError(
                f"Phiên Demo '{demo_run_id}' đã bị hủy trong quá trình chạy lại; đã dừng ghi dữ liệu."
            )

        now = datetime.now(timezone.utc).isoformat()
        meta["status"] = "ACTIVE"
        meta["updated_at"] = now
        meta["data_version"] = result.get("data_version", meta.get("data_version", ""))
        meta["latest_stage_run_id"] = demo_run_id
        meta["pipeline_status"] = result.get("pipeline_status", f"STOPPED_AT_{checkpoint_id}")
        meta["current_checkpoint"] = checkpoint_id
        meta["checkpoint_status"] = result.get("checkpoint_status", "PENDING")
        meta.setdefault("stage_executions", []).append(
            {
                "timestamp": now,
                "stage_run_id": demo_run_id,
                "rerun_checkpoint": checkpoint_id,
                "stage_version": result.get("stage_version"),
                "stale_downstream": result.get("stale_downstream", []),
                "pipeline_status": result.get("pipeline_status", ""),
                "current_checkpoint": checkpoint_id,
                "checkpoint_status": result.get("checkpoint_status", "PENDING"),
                "stages_executed": [s.get("stage") for s in result.get("stages", [])],
            }
        )
        self._write_meta(demo_run_id, meta)
        return {
            "demo_run_id": demo_run_id,
            "run_type": "DEMO",
            "meta": meta,
            "orchestrator_result": result,
            "snapshot": self.load_demo_snapshot(demo_run_id),
        }

    def end_demo_run(self, demo_run_id: str, exit_reason: str = "USER_ENDED") -> Dict[str, Any]:
        """Cancel any active work and mark a Demo Run as ENDED while preserving its isolated audit folder."""
        self.request_cancel_demo_run(demo_run_id, reason=exit_reason)
        meta = self._read_meta(demo_run_id)
        now = datetime.now(timezone.utc).isoformat()
        meta["status"] = "ENDED"
        meta["ended_at"] = meta.get("ended_at") or now
        meta["exit_reason"] = exit_reason
        meta["updated_at"] = now
        self._write_meta(demo_run_id, meta)
        self._append_demo_history_index(
            {
                "event": "DEMO_ENDED",
                "demo_run_id": demo_run_id,
                "ended_at": now,
                "exit_reason": exit_reason,
                "pipeline_status": meta.get("pipeline_status", ""),
                "data_version": meta.get("data_version", ""),
                "sandbox_dir": meta.get("sandbox_dir", ""),
            }
        )
        return meta

    def exit_demo_run(self, demo_run_id: Optional[str]) -> Dict[str, Any]:
        """Execute Steps 1–2 of Demo Exit: cancel active tasks, mark Demo ENDED, preserve isolated Demo logs."""
        ended_meta: Optional[Dict[str, Any]] = None
        if demo_run_id:
            meta_p = self._meta_path(demo_run_id)
            if meta_p.exists():
                ended_meta = self.end_demo_run(demo_run_id, exit_reason="USER_EXIT_DEMO")
            else:
                self.request_cancel_demo_run(demo_run_id, reason="USER_EXIT_DEMO")
        return {
            "exited": True,
            "ended_demo_run_id": demo_run_id,
            "ended_meta": ended_meta,
            "environment": "PRODUCTION",
            "message": "Đã thoát Demo. Hệ thống đã trở về môi trường Production.",
        }

    def list_demo_runs(self) -> List[Dict[str, Any]]:
        """List all isolated Demo Runs newest-first."""
        runs: List[Dict[str, Any]] = []
        if not self.demo_root.exists():
            return runs
        for sub in sorted(self.demo_root.iterdir(), reverse=True):
            meta_p = sub / "demo_meta.json"
            if sub.is_dir() and meta_p.exists():
                try:
                    runs.append(json.loads(meta_p.read_text(encoding="utf-8")))
                except Exception:
                    continue
        return runs

    def load_demo_snapshot(self, demo_run_id: str) -> Dict[str, Any]:
        """Load the full verified dashboard snapshot strictly from this Demo Run's isolated directory.

        Canonical checkpoint state always comes from the Demo Run's own HITLController
        (never Production and never stale static report text).
        """
        meta = self._read_meta(demo_run_id)
        demo_cfg = self.get_demo_config(demo_run_id)
        snap = load_dashboard_snapshot(demo_cfg)
        snap["run_type"] = "DEMO"
        snap["demo_run_id"] = demo_run_id
        # Synchronize live meta view with canonical HITL state without mutating history
        synced_meta = dict(meta)
        next_cp = self._determine_next_actionable_checkpoint(demo_cfg, snap)
        if next_cp is None:
            synced_meta["current_checkpoint"] = "CP5"
            synced_meta["checkpoint_status"] = snap["hitl_states"]["CP5"]["status"]
        else:
            synced_meta["current_checkpoint"] = next_cp
            synced_meta["checkpoint_status"] = snap["hitl_states"][next_cp]["status"]
        synced_meta["pipeline_status"] = snap["progress"]["pipeline_status"]
        snap["demo_meta"] = synced_meta
        # Display Demo Run ID prominently as the Run ID in Demo Mode headers
        snap["stage_run_id"] = snap.get("run_id", "")
        snap["run_id"] = demo_run_id
        snap["demo_next_checkpoint"] = next_cp
        return snap

    def _determine_next_actionable_checkpoint(
        self,
        demo_cfg: PipelineConfig,
        snap: Dict[str, Any],
    ) -> Optional[str]:
        """Return the first checkpoint that is not yet APPROVED (CP1..CP5), or None if all 5 APPROVED."""
        states = snap["hitl_states"]
        for cp in CHECKPOINT_ORDER:
            if states.get(cp, {}).get("status") != "APPROVED":
                return cp
        return None
