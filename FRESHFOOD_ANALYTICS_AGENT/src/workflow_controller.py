"""Real-Data Interactive 12-Step Workflow Controller for FRESHFOOD_ANALYTICS_AGENT.

Integrates step-by-step deterministic execution directly into the main 11-page UI
(not a separate mock/demo page):
1. Data Ingestion (DE07 direct read-only OR multi-file upload with add/remove)
2. CONTINUE -> Data Profiling -> CP1 (PENDING)
3. CP1 APPROVED -> CONTINUE -> Data Cleaning -> CP2 (PENDING)
4. CP2 APPROVED -> CONTINUE -> Data Integration & EDA -> CP3 (PENDING)
5. CP3 APPROVED -> CONTINUE -> KPI Calculation & Diagnostic -> CP4 (PENDING)
6. CP4 APPROVED -> CONTINUE -> Report Draft (DRAFT – NOT APPROVED) -> CP5 (PENDING)
7. CP5 APPROVED -> CONTINUE -> Official Release (RELEASED)

Guarantees:
- Zero mock data or hardcoded figures; every metric, table, chart, and report is
  computed deterministically in Python from the user's real input files.
- Strict backend checkpoint enforcement (never relies on frontend button locks alone).
- Blocks URL or UI navigation to locked downstream stages.
- Never auto-approves any checkpoint and never skips a checkpoint.
- Preserves raw source files (read-only) and isolates interactive runs under
  ``workflow_runs/<RUN_ID>/`` with refresh-safe session persistence.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .config import CANONICAL_TRANSACTION_COLUMNS, PipelineConfig, STATUS_RELEASED, STATUS_VERIFIED
from .data_preparation import (
    compute_sha256,
    load_schema_mapping,
    run_cleaning,
    run_integration,
    run_profiling,
    verify_manifest_and_files,
)
from .diagnostic_analysis import run_diagnostic_analysis
from .eda_analysis import run_eda_analysis
from .hitl_controller import CHECKPOINT_DESCRIPTIONS, CHECKPOINT_ORDER, HITLCheckpointError, HITLController
from .kpi_engine import run_kpi_engine
from .localization_vi import CHECKPOINT_NAMES_VI, translate_status_vi
from .logging_config import setup_loggers
from .pipeline_orchestrator import PipelineOrchestrator
from .report_generator import generate_final_report
from .ui_service import load_dashboard_snapshot


WORKFLOW_12_STEPS: List[Dict[str, str]] = [
    {"id": "INGESTION", "label": "1. Tiếp nhận dữ liệu", "page": "ingestion", "checkpoint": ""},
    {"id": "PROFILING", "label": "2. Khảo sát dữ liệu", "page": "profiling", "checkpoint": "CP1"},
    {"id": "CP1", "label": "3. CP1 (Profiling)", "page": "profiling", "checkpoint": "CP1"},
    {"id": "CLEANING", "label": "4. Làm sạch dữ liệu", "page": "cleaning", "checkpoint": "CP2"},
    {"id": "CP2", "label": "5. CP2 (Cleaning)", "page": "cleaning", "checkpoint": "CP2"},
    {"id": "INTEGRATION_EDA", "label": "6. Tích hợp & EDA", "page": "eda", "checkpoint": "CP3"},
    {"id": "CP3", "label": "7. CP3 (EDA)", "page": "eda", "checkpoint": "CP3"},
    {"id": "KPI_DIAG", "label": "8. KPI & Chẩn đoán", "page": "diagnostic", "checkpoint": "CP4"},
    {"id": "CP4", "label": "9. CP4 (KPI & Chẩn đoán)", "page": "diagnostic", "checkpoint": "CP4"},
    {"id": "REPORT_DRAFT", "label": "10. Tạo báo cáo", "page": "reports", "checkpoint": "CP5"},
    {"id": "CP5", "label": "11. CP5 (Báo cáo)", "page": "reports", "checkpoint": "CP5"},
    {"id": "RELEASED", "label": "12. Phát hành (RELEASED)", "page": "reports", "checkpoint": "CP5"},
]

REQUIRED_DATA_FILES: Tuple[str, ...] = (
    "source_A.csv",
    "source_B.csv",
    "units.csv",
    "items.csv",
    "parties.csv",
    "events.csv",
    "targets.csv",
    "context.csv",
)

PAGE_REQUIRED_UPSTREAM_CPS: Dict[str, List[str]] = {
    "overview": [],
    "ingestion": [],
    "profiling": [],
    "cleaning": ["CP1"],
    "integration": ["CP1", "CP2"],
    "eda": ["CP1", "CP2"],
    "kpi": ["CP1", "CP2", "CP3"],
    "diagnostic": ["CP1", "CP2", "CP3"],
    "approval": [],
    "reports": ["CP1", "CP2", "CP3", "CP4"],
    "history": [],
}

CP_SUGGESTED_PAGE: Dict[str, str] = {
    "CP1": "profiling",
    "CP2": "cleaning",
    "CP3": "eda",
    "CP4": "diagnostic",
    "CP5": "reports",
}


class WorkflowGateError(HITLCheckpointError):
    """Raised when a backend stage gate or lock rule refuses an action or page access."""


def generate_workflow_run_id() -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return f"RUN-{ts}-{uuid.uuid4().hex[:6].upper()}"


def _inspect_single_file_bytes(
    filename: str,
    payload: bytes,
    schema_map: Dict[str, Dict[str, str]],
) -> Dict[str, Any]:
    """Deterministically inspect an uploaded file (CSV or JSON) for format, bytes, rows, columns, and readability."""
    safe_name = Path(filename).name
    ext = Path(safe_name).suffix.lower().lstrip(".") or "unknown"
    size_bytes = len(payload)
    sha = hashlib.sha256(payload).hexdigest()
    errors: List[str] = []
    columns: List[str] = []
    row_count = 0
    schema_match = "UNKNOWN"

    known_ref_schemas = {
        "units.csv": {"store_id", "unit_name", "region"},
        "items.csv": {"product_id", "item_name", "category", "standard_price", "sla_days"},
        "parties.csv": {"customer_id", "segment"},
        "events.csv": {"event_id", "record_id", "event_type", "event_date", "event_score"},
        "targets.csv": {"month", "store_id", "revenue_target"},
        "context.csv": {"month", "store_id", "promo_index", "operating_days"},
    }
    canonical_set = set(CANONICAL_TRANSACTION_COLUMNS)
    src_b_set = set(schema_map.get("source_B.csv", {}).keys())

    if size_bytes == 0:
        errors.append("Tệp rỗng (0 byte).")
    elif ext == "json":
        try:
            parsed = json.loads(payload.decode("utf-8-sig"))
            if isinstance(parsed, dict):
                columns = list(parsed.keys())
                row_count = len(parsed)
                schema_match = "JSON_CONFIG"
            else:
                errors.append("Tệp JSON phải là đối tượng key-value hợp lệ.")
        except Exception as exc:
            errors.append(f"Không đọc được JSON UTF-8: {exc}")
    elif ext == "csv":
        try:
            text = payload.decode("utf-8-sig")
        except UnicodeDecodeError:
            errors.append("Không giải mã được UTF-8 / UTF-8-BOM.")
            text = ""
        if text:
            try:
                reader = csv.reader(io.StringIO(text))
                columns = next(reader, [])
                if not columns or all(c.strip() == "" for c in columns):
                    errors.append("Thiếu dòng tiêu đề cột hợp lệ.")
                else:
                    row_count = sum(1 for _ in reader)
                    if row_count == 0:
                        errors.append("Tệp CSV chỉ có dòng tiêu đề, không có bản ghi dữ liệu.")
                    col_set = set(columns)
                    if canonical_set.issubset(col_set):
                        schema_match = "CANONICAL_SALES_12_COLS"
                    elif src_b_set and src_b_set.issubset(col_set):
                        schema_match = "SOURCE_B_MAPPED_12_COLS"
                    elif safe_name in known_ref_schemas and known_ref_schemas[safe_name].issubset(col_set):
                        schema_match = f"REFERENCE_TABLE ({safe_name})"
                    elif safe_name == "replay_batch.csv":
                        schema_match = "REPLAY_BATCH_ISOLATED"
                    else:
                        schema_match = "UNRECOGNIZED_SCHEMA"
                        errors.append(
                            "Cấu trúc cột không khớp schema_mapping.json (12 cột giao dịch) hoặc danh mục chuẩn."
                        )
            except csv.Error as exc:
                errors.append(f"Lỗi cú pháp CSV: {exc}")
    else:
        errors.append(f"Định dạng '.{ext}' chưa được hỗ trợ (chấp nhận .csv, .json).")

    return {
        "filename": safe_name,
        "format": ext.upper(),
        "bytes": size_bytes,
        "rows": row_count,
        "columns": len(columns),
        "column_names": columns,
        "sha256": sha,
        "schema_match": schema_match,
        "status": "VALID" if not errors else "INVALID",
        "errors": "; ".join(errors),
    }


def _count_csv_rows_and_cols(path: Path) -> Tuple[int, List[str]]:
    if path.suffix.lower() != ".csv":
        return 0, []
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader, [])
        rows = sum(1 for _ in reader)
    return rows, header


def check_snapshot_page_access(
    snap: Dict[str, Any],
    page_id: str,
    ingestion_verified: bool = True,
    processing_stage: Optional[str] = None,
) -> Dict[str, Any]:
    """Canonical backend stage-access evaluator for any workspace snapshot (Interactive Run or Production)."""
    if page_id in {"overview", "ingestion", "approval", "history"}:
        return {
            "allowed": True,
            "page_id": page_id,
            "blocking_checkpoint": None,
            "blocking_status": None,
            "reason": "",
            "suggested_page": page_id,
        }

    if processing_stage:
        return {
            "allowed": False,
            "page_id": page_id,
            "blocking_checkpoint": None,
            "blocking_status": "PROCESSING",
            "reason": f"Hệ thống đang xử lý bước '{processing_stage}' (PROCESSING); tạm khóa chuyển bước.",
            "suggested_page": "overview",
        }

    if page_id == "profiling":
        if not ingestion_verified and snap.get("profiling") is None:
            return {
                "allowed": False,
                "page_id": page_id,
                "blocking_checkpoint": None,
                "blocking_status": "PENDING",
                "reason": "Chưa hoàn tất bước Tiếp nhận dữ liệu (Data Ingestion). Vui lòng nạp/tải tệp và nhấn CONTINUE.",
                "suggested_page": "ingestion",
            }
        return {
            "allowed": True,
            "page_id": page_id,
            "blocking_checkpoint": None,
            "blocking_status": None,
            "reason": "",
            "suggested_page": page_id,
        }

    required_cps = PAGE_REQUIRED_UPSTREAM_CPS.get(page_id, [])
    states = snap.get("hitl_states") or {}
    for cp in required_cps:
        cp_state = states.get(cp, {})
        st_val = str(cp_state.get("status", "PENDING")).upper()
        if st_val != "APPROVED":
            cp_name = CHECKPOINT_NAMES_VI.get(cp, CHECKPOINT_DESCRIPTIONS.get(cp, cp))
            return {
                "allowed": False,
                "page_id": page_id,
                "blocking_checkpoint": cp,
                "blocking_status": st_val,
                "reason": (
                    f"Giai đoạn này đang bị khóa vì Điểm kiểm duyệt {cp} ({cp_name}) "
                    f"đang ở trạng thái '{translate_status_vi(st_val)}' ({st_val}). "
                    f"Bắt buộc phê duyệt {cp} trước khi tiếp tục."
                ),
                "suggested_page": CP_SUGGESTED_PAGE.get(cp, "approval"),
            }

    return {
        "allowed": True,
        "page_id": page_id,
        "blocking_checkpoint": None,
        "blocking_status": None,
        "reason": "",
        "suggested_page": page_id,
    }


class WorkflowController:
    """Backend state machine governing interactive real-data 12-step runs on the main UI."""

    def __init__(
        self,
        prod_config: PipelineConfig,
        runs_root: Optional[Path] = None,
    ) -> None:
        self.prod_config = prod_config
        env_runs_dir = os.environ.get("FRESHFOOD_WORKFLOW_RUNS_DIR")
        self.runs_root = (
            Path(runs_root).resolve()
            if runs_root
            else (Path(env_runs_dir).resolve() if env_runs_dir else (prod_config.project_root / "workflow_runs").resolve())
        )
        self.runs_root.mkdir(parents=True, exist_ok=True)
        self.active_session_file = self.runs_root / "active_session.json"

    def _run_dir(self, run_id: str) -> Path:
        safe = Path(run_id).name
        if not safe or not safe.startswith("RUN-"):
            raise WorkflowGateError(f"Invalid workflow run_id '{run_id}'.")
        return (self.runs_root / safe).resolve()

    def _state_path(self, run_id: str) -> Path:
        return self._run_dir(run_id) / "workflow_state.json"

    def _read_state(self, run_id: str) -> Dict[str, Any]:
        p = self._state_path(run_id)
        if not p.exists():
            raise WorkflowGateError(f"Phiên quy trình '{run_id}' không tồn tại.")
        return json.loads(p.read_text(encoding="utf-8"))

    def _write_state(self, run_id: str, state: Dict[str, Any]) -> None:
        p = self._state_path(run_id)
        p.parent.mkdir(parents=True, exist_ok=True)
        state["updated_at"] = datetime.now(timezone.utc).isoformat()
        p.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    def get_active_run_id(self) -> Optional[str]:
        """Return persisted active interactive workflow run_id (survives browser refresh), or None for Production Archive."""
        if not self.active_session_file.exists():
            return None
        try:
            payload = json.loads(self.active_session_file.read_text(encoding="utf-8"))
            rid = payload.get("active_run_id")
            if rid and self._state_path(rid).exists():
                return str(rid)
        except Exception:
            return None
        return None

    def set_active_run_id(self, run_id: Optional[str]) -> None:
        """Persist selected interactive workflow run_id (or None to view Official Production Archive)."""
        if run_id is None:
            if self.active_session_file.exists():
                self.active_session_file.unlink()
            return
        self._read_state(run_id)  # validate exists
        self.active_session_file.write_text(
            json.dumps(
                {
                    "active_run_id": run_id,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )

    def list_runs(self) -> List[Dict[str, Any]]:
        """List all interactive workflow runs newest-first."""
        out: List[Dict[str, Any]] = []
        if not self.runs_root.exists():
            return out
        for sub in sorted(self.runs_root.iterdir(), reverse=True):
            sp = sub / "workflow_state.json"
            if sub.is_dir() and sp.exists():
                try:
                    out.append(json.loads(sp.read_text(encoding="utf-8")))
                except Exception:
                    continue
        return out

    def get_run_config(self, run_id: str) -> PipelineConfig:
        """Build an isolated PipelineConfig for this workflow run (never mutates Production outputs/logs)."""
        state = self._read_state(run_id)
        run_dir = self._run_dir(run_id)
        data_dir = Path(state["data_dir"]).resolve()
        cfg = PipelineConfig.load(
            data_dir=data_dir,
            project_root=self.prod_config.project_root,
            output_root=run_dir,
        )
        if cfg.logs_dir == self.prod_config.logs_dir or cfg.processed_dir == self.prod_config.processed_dir:
            raise WorkflowGateError("Isolation violation: workflow run overlaps Production directory.")
        cfg.ensure_output_dirs()
        return cfg

    # -------------------------------------------------------------------------
    # STEP 1: DATA INGESTION (DE07 DIRECT OR MULTI-FILE UPLOAD WITH ADD/REMOVE)
    # -------------------------------------------------------------------------
    def create_run_from_de07(self, de07_dir: Optional[Path] = None, activate: bool = True) -> Dict[str, Any]:
        """Step 1A: Ingest & verify real DE07 dataset read-only (NEVER auto-runs Profiling!)."""
        target_data_dir = Path(de07_dir).resolve() if de07_dir else self.prod_config.data_dir.resolve()
        run_id = generate_workflow_run_id()
        run_dir = self._run_dir(run_id)
        run_dir.mkdir(parents=True, exist_ok=True)

        temp_cfg = PipelineConfig.load(
            data_dir=target_data_dir,
            project_root=self.prod_config.project_root,
            output_root=run_dir,
        )
        temp_cfg.ensure_output_dirs()
        loggers = setup_loggers(temp_cfg.logs_dir)

        # Strictly verify manifest.json SHA-256, bytes, rows on real DE07 (exclude replay_batch.csv from 2025)
        manifest_rep = verify_manifest_and_files(temp_cfg, dq_logger=loggers["data_quality"], include_replay=False)
        data_version = manifest_rep["data_version"]

        staged_files: List[Dict[str, Any]] = []
        for fmeta in manifest_rep["files"]:
            fname = fmeta["file"]
            fpath = target_data_dir / fname
            rows, cols = _count_csv_rows_and_cols(fpath)
            staged_files.append(
                {
                    "filename": fname,
                    "format": fpath.suffix.lstrip(".").upper(),
                    "bytes": fmeta["actual_bytes"],
                    "rows": rows,
                    "columns": len(cols),
                    "column_names": cols,
                    "sha256": fmeta["actual_sha256"],
                    "schema_match": "MANIFEST_VERIFIED",
                    "status": "VALID" if fmeta["sha256_match"] else "INVALID",
                    "errors": "",
                }
            )
        # Also note schema_mapping.json & manifest.json presence for complete inventory
        for meta_fn in ("schema_mapping.json", "manifest.json", "DATA_DICTIONARY (1).md"):
            mp = target_data_dir / meta_fn
            if mp.exists():
                staged_files.append(
                    {
                        "filename": meta_fn,
                        "format": mp.suffix.lstrip(".").upper(),
                        "bytes": mp.stat().st_size,
                        "rows": 0,
                        "columns": 0,
                        "column_names": [],
                        "sha256": compute_sha256(mp),
                        "schema_match": "METADATA_GOVERNANCE",
                        "status": "VALID",
                        "errors": "",
                    }
                )

        # Initialize clean HITLController (CP1..CP5 = PENDING, NEVER auto-approved)
        HITLController(temp_cfg.logs_dir, hitl_logger=loggers["hitl"])

        now = datetime.now(timezone.utc).isoformat()
        state: Dict[str, Any] = {
            "run_id": run_id,
            "source_mode": "DE07_DIRECT",
            "data_dir": str(target_data_dir),
            "data_version": data_version,
            "created_at": now,
            "updated_at": now,
            "ingestion_verified": True,
            "processing_stage": None,
            "staged_files": staged_files,
            "manifest_verification": manifest_rep,
            "missing_required_files": [],
            "replay_isolated_note": "replay_batch.csv được cô lập hoàn toàn khỏi dữ liệu lịch sử năm 2025.",
            "stages_completed": {"INGESTION": True},
        }
        self._write_state(run_id, state)
        if activate:
            self.set_active_run_id(run_id)
        return {
            "run_id": run_id,
            "state": state,
            "snapshot": self.load_run_snapshot(run_id),
        }

    def create_upload_run(self, activate: bool = True) -> Dict[str, Any]:
        """Step 1B: Initialize a fresh interactive upload workspace where user can add/remove real files."""
        run_id = generate_workflow_run_id()
        run_dir = self._run_dir(run_id)
        staged_dir = run_dir / "staged_inputs"
        staged_dir.mkdir(parents=True, exist_ok=True)

        # Copy canonical schema_mapping.json as baseline (user may override by uploading their own)
        src_schema = self.prod_config.data_dir / "schema_mapping.json"
        if src_schema.exists():
            shutil.copy2(src_schema, staged_dir / "schema_mapping.json")

        cfg = PipelineConfig.load(
            data_dir=staged_dir,
            project_root=self.prod_config.project_root,
            output_root=run_dir,
        )
        cfg.ensure_output_dirs()
        loggers = setup_loggers(cfg.logs_dir)
        HITLController(cfg.logs_dir, hitl_logger=loggers["hitl"])

        now = datetime.now(timezone.utc).isoformat()
        state: Dict[str, Any] = {
            "run_id": run_id,
            "source_mode": "UPLOADED_FILES",
            "data_dir": str(staged_dir),
            "data_version": "",
            "created_at": now,
            "updated_at": now,
            "ingestion_verified": False,
            "processing_stage": None,
            "staged_files": [],
            "manifest_verification": None,
            "missing_required_files": list(REQUIRED_DATA_FILES),
            "replay_isolated_note": "replay_batch.csv (nếu tải lên) được cô lập hoàn toàn khỏi lịch sử năm 2025.",
            "stages_completed": {},
        }
        self._write_state(run_id, state)
        if activate:
            self.set_active_run_id(run_id)
        return {"run_id": run_id, "state": state, "snapshot": self.load_run_snapshot(run_id)}

    def _rebuild_upload_manifest_and_state(self, run_id: str, state: Dict[str, Any]) -> Dict[str, Any]:
        """Recompute real manifest.json, SHA-256 data_version, and missing-file check for uploaded files."""
        staged_dir = Path(state["data_dir"])
        valid_csv_entries = [
            f for f in state["staged_files"] if f["status"] == "VALID" and f["filename"].lower().endswith(".csv")
        ]
        present_names = {f["filename"] for f in valid_csv_entries}
        missing = [req for req in REQUIRED_DATA_FILES if req not in present_names]
        state["missing_required_files"] = missing

        # Build deterministic manifest.json over all valid uploaded CSVs
        manifest_files: Dict[str, Any] = {}
        hash_parts: List[str] = []
        for f in sorted(valid_csv_entries, key=lambda x: x["filename"]):
            manifest_files[f["filename"]] = {
                "sha256": f["sha256"],
                "bytes": f["bytes"],
                "rows": f["rows"],
            }
            if f["filename"] != "replay_batch.csv":
                hash_parts.append(f"{f['filename']}:{f['sha256']}")

        if manifest_files:
            manifest_obj = {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "source": "USER_UPLOADED_FILES",
                "files": manifest_files,
            }
            (staged_dir / "manifest.json").write_text(
                json.dumps(manifest_obj, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            new_ver = hashlib.sha256("|".join(hash_parts).encode("utf-8")).hexdigest()
        else:
            new_ver = ""

        old_ver = state.get("data_version", "")
        state["data_version"] = new_ver
        state["ingestion_verified"] = (len(missing) == 0) and (len(valid_csv_entries) > 0)
        if state["ingestion_verified"]:
            state["stages_completed"]["INGESTION"] = True
        else:
            state["stages_completed"].pop("INGESTION", None)

        # If input files changed after previous stages ran -> mark downstream checkpoints STALE!
        if old_ver and new_ver and old_ver != new_ver:
            cfg = self.get_run_config(run_id)
            loggers = setup_loggers(cfg.logs_dir)
            hitl = HITLController(cfg.logs_dir, hitl_logger=loggers["hitl"])
            hitl.invalidate_on_data_change(new_ver, run_id=run_id)

        self._write_state(run_id, state)
        return state

    def add_uploaded_files(
        self,
        run_id: str,
        uploaded_items: Sequence[Tuple[str, bytes]],
    ) -> Dict[str, Any]:
        """Add/replace real uploaded files into this run's staged_inputs (NEVER auto-runs Profiling!)."""
        state = self._read_state(run_id)
        if state.get("processing_stage"):
            raise WorkflowGateError("Không thể thay đổi tệp khi hệ thống đang xử lý (PROCESSING).")
        if state.get("source_mode") != "UPLOADED_FILES":
            raise WorkflowGateError("Phiên hiện tại đang đọc trực tiếp DE07; hãy tạo phiên Tải tệp mới để thêm/xóa tệp.")

        staged_dir = Path(state["data_dir"])
        staged_dir.mkdir(parents=True, exist_ok=True)
        try:
            schema_map = load_schema_mapping(self.prod_config)
        except Exception:
            schema_map = {}

        by_name = {f["filename"]: f for f in state.get("staged_files", [])}
        inspected_batch: List[Dict[str, Any]] = []
        for raw_name, payload in uploaded_items:
            meta = _inspect_single_file_bytes(raw_name, payload, schema_map)
            inspected_batch.append(meta)
            by_name[meta["filename"]] = meta
            if meta["status"] == "VALID":
                (staged_dir / meta["filename"]).write_bytes(payload)

        state["staged_files"] = sorted(by_name.values(), key=lambda x: x["filename"])
        state = self._rebuild_upload_manifest_and_state(run_id, state)
        return {
            "run_id": run_id,
            "uploaded_results": inspected_batch,
            "state": state,
            "snapshot": self.load_run_snapshot(run_id),
        }

    def remove_staged_file(self, run_id: str, filename: str) -> Dict[str, Any]:
        """Remove a staged uploaded file before processing."""
        state = self._read_state(run_id)
        if state.get("processing_stage"):
            raise WorkflowGateError("Không thể xóa tệp khi hệ thống đang xử lý (PROCESSING).")
        if state.get("source_mode") != "UPLOADED_FILES":
            raise WorkflowGateError("Không thể xóa tệp trong chế độ đọc trực tiếp DE07.")

        safe_name = Path(filename).name
        staged_dir = Path(state["data_dir"])
        fp = staged_dir / safe_name
        if fp.exists() and safe_name != "schema_mapping.json":
            fp.unlink()
        state["staged_files"] = [f for f in state.get("staged_files", []) if f["filename"] != safe_name]
        state = self._rebuild_upload_manifest_and_state(run_id, state)
        return {"run_id": run_id, "state": state, "snapshot": self.load_run_snapshot(run_id)}

    def sync_data_version(self, run_id: str) -> Dict[str, Any]:
        """Re-verify source manifest SHA-256; if source data changed, mark affected checkpoints STALE."""
        state = self._read_state(run_id)
        cfg = self.get_run_config(run_id)
        loggers = setup_loggers(cfg.logs_dir)
        mrep = verify_manifest_and_files(cfg, dq_logger=loggers["data_quality"], include_replay=False)
        new_ver = mrep["data_version"]
        old_ver = state.get("data_version", "")
        invalidated: List[str] = []
        if old_ver and new_ver != old_ver:
            hitl = HITLController(cfg.logs_dir, hitl_logger=loggers["hitl"])
            invalidated = hitl.invalidate_on_data_change(new_ver, run_id=run_id)
            state["data_version"] = new_ver
            state["manifest_verification"] = mrep
            self._write_state(run_id, state)
        return {
            "data_version": new_ver,
            "changed": bool(old_ver and new_ver != old_ver),
            "invalidated_checkpoints": invalidated,
        }

    # -------------------------------------------------------------------------
    # BACKEND STAGE ACCESS & LOCK EVALUATION
    # -------------------------------------------------------------------------
    def check_stage_access(self, run_id: str, page_id: str) -> Dict[str, Any]:
        """Backend-enforced stage lock check (prevents URL bypass or direct UI jump to locked stages)."""
        state = self._read_state(run_id)
        snap = self.load_run_snapshot(run_id)
        return check_snapshot_page_access(
            snap=snap,
            page_id=page_id,
            ingestion_verified=bool(state.get("ingestion_verified", False)),
            processing_stage=state.get("processing_stage"),
        )

    def _begin_processing(self, run_id: str, stage_name: str) -> Dict[str, Any]:
        state = self._read_state(run_id)
        if state.get("processing_stage"):
            raise WorkflowGateError(
                f"Quy trình đang xử lý bước '{state['processing_stage']}' (PROCESSING); không cho phép chuyển bước song song."
            )
        state["processing_stage"] = stage_name
        self._write_state(run_id, state)
        return state

    def _end_processing(self, run_id: str, completed_stage: Optional[str] = None, data_version: Optional[str] = None) -> Dict[str, Any]:
        state = self._read_state(run_id)
        state["processing_stage"] = None
        if completed_stage:
            state.setdefault("stages_completed", {})[completed_stage] = True
        if data_version:
            state["data_version"] = data_version
        self._write_state(run_id, state)
        return state

    def _record_run_summary(
        self,
        cfg: PipelineConfig,
        run_id: str,
        data_version: str,
        pipeline_status: str,
        current_cp: str,
        cp_status: str,
        stage_name: str,
        hitl: HITLController,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        summary = {
            "run_id": run_id,
            "data_version": data_version,
            "pipeline_status": pipeline_status,
            "current_checkpoint": current_cp,
            "checkpoint_status": cp_status,
            "stages": [{"stage": stage_name, "status": "COMPLETED", "start_time": now, "end_time": now, "duration_ms": 0}],
            "hitl_states": hitl.get_all_states(),
        }
        with open(cfg.logs_dir / "pipeline_runs.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps(summary, ensure_ascii=False) + "\n")
        (cfg.logs_dir / "latest_run_state.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    # -------------------------------------------------------------------------
    # EXPLICIT STEP-BY-STEP CONTINUE EXECUTORS (BACKEND-LOCKED)
    # -------------------------------------------------------------------------
    def continue_to_profiling(self, run_id: str) -> Dict[str, Any]:
        """CONTINUE from Data Ingestion -> Data Profiling -> pauses at CP1 (PENDING)."""
        state = self._read_state(run_id)
        if not state.get("ingestion_verified"):
            missing = state.get("missing_required_files") or []
            raise WorkflowGateError(
                "Chưa thể tiếp tục sang Khảo sát dữ liệu vì bước Tiếp nhận dữ liệu chưa hoàn tất"
                + (f" (còn thiếu: {', '.join(missing)})." if missing else ".")
            )
        self._begin_processing(run_id, "PROFILING")
        try:
            cfg = self.get_run_config(run_id)
            loggers = setup_loggers(cfg.logs_dir)
            hitl = HITLController(cfg.logs_dir, hitl_logger=loggers["hitl"])
            mrep = verify_manifest_and_files(cfg, dq_logger=loggers["data_quality"], include_replay=False)
            data_version = mrep["data_version"]
            hitl.invalidate_on_data_change(data_version, run_id=run_id)

            prof = run_profiling(cfg, run_id=run_id, dq_logger=loggers["data_quality"])
            cp1 = hitl.mark_pending("CP1", run_id=run_id, data_version=data_version)
            self._record_run_summary(cfg, run_id, data_version, "STOPPED_AT_CP1", "CP1", cp1["status"], "DATA_PROFILING", hitl)
            self._end_processing(run_id, completed_stage="PROFILING", data_version=data_version)
            return {"run_id": run_id, "profiling": prof, "checkpoint_state": cp1, "snapshot": self.load_run_snapshot(run_id)}
        except Exception:
            self._end_processing(run_id)
            raise

    def continue_to_cleaning(self, run_id: str) -> Dict[str, Any]:
        """CONTINUE from CP1 (APPROVED) -> Data Cleaning -> pauses at CP2 (PENDING)."""
        cfg = self.get_run_config(run_id)
        loggers = setup_loggers(cfg.logs_dir)
        hitl = HITLController(cfg.logs_dir, hitl_logger=loggers["hitl"])
        sync = self.sync_data_version(run_id)
        data_version = sync["data_version"]
        hitl.require_approved("CP1", data_version)

        self._begin_processing(run_id, "CLEANING")
        try:
            recon = run_cleaning(cfg, run_id=run_id, dq_logger=loggers["data_quality"])
            cp2 = hitl.mark_pending("CP2", run_id=run_id, data_version=data_version)
            self._record_run_summary(cfg, run_id, data_version, "STOPPED_AT_CP2", "CP2", cp2["status"], "DATA_CLEANING", hitl)
            self._end_processing(run_id, completed_stage="CLEANING", data_version=data_version)
            return {"run_id": run_id, "reconciliation": recon, "checkpoint_state": cp2, "snapshot": self.load_run_snapshot(run_id)}
        except Exception:
            self._end_processing(run_id)
            raise

    def continue_to_integration_eda(self, run_id: str, generate_charts: bool = True) -> Dict[str, Any]:
        """CONTINUE from CP2 (APPROVED) -> Data Integration & EDA -> pauses at CP3 (PENDING)."""
        cfg = self.get_run_config(run_id)
        loggers = setup_loggers(cfg.logs_dir)
        hitl = HITLController(cfg.logs_dir, hitl_logger=loggers["hitl"])
        sync = self.sync_data_version(run_id)
        data_version = sync["data_version"]
        hitl.require_approved("CP1", data_version)
        hitl.require_approved("CP2", data_version)

        self._begin_processing(run_id, "INTEGRATION_EDA")
        try:
            integ = run_integration(cfg, run_id=run_id, dq_logger=loggers["data_quality"])
            eda = run_eda_analysis(cfg, run_id=run_id, dq_logger=loggers["data_quality"], generate_charts=generate_charts)
            cp3 = hitl.mark_pending("CP3", run_id=run_id, data_version=data_version)
            self._record_run_summary(cfg, run_id, data_version, "STOPPED_AT_CP3", "CP3", cp3["status"], "INTEGRATION_AND_EDA", hitl)
            self._end_processing(run_id, completed_stage="INTEGRATION_EDA", data_version=data_version)
            return {
                "run_id": run_id,
                "integration": integ,
                "eda": eda,
                "checkpoint_state": cp3,
                "snapshot": self.load_run_snapshot(run_id),
            }
        except Exception:
            self._end_processing(run_id)
            raise

    def continue_to_kpi_diagnostic(self, run_id: str) -> Dict[str, Any]:
        """CONTINUE from CP3 (APPROVED) -> KPI Engine & Diagnostic -> pauses at CP4 (PENDING)."""
        cfg = self.get_run_config(run_id)
        loggers = setup_loggers(cfg.logs_dir)
        hitl = HITLController(cfg.logs_dir, hitl_logger=loggers["hitl"])
        sync = self.sync_data_version(run_id)
        data_version = sync["data_version"]
        for cp in ("CP1", "CP2", "CP3"):
            hitl.require_approved(cp, data_version)

        self._begin_processing(run_id, "KPI_DIAGNOSTIC")
        try:
            kpi_res = run_kpi_engine(cfg, run_id=run_id, dq_logger=loggers["data_quality"])
            diag_res = run_diagnostic_analysis(cfg, run_id=run_id, dq_logger=loggers["data_quality"])
            cp4 = hitl.mark_pending("CP4", run_id=run_id, data_version=data_version)
            self._record_run_summary(cfg, run_id, data_version, "STOPPED_AT_CP4", "CP4", cp4["status"], "KPI_AND_DIAGNOSTIC", hitl)
            self._end_processing(run_id, completed_stage="KPI_DIAGNOSTIC", data_version=data_version)
            return {
                "run_id": run_id,
                "kpi": kpi_res,
                "diagnostic": diag_res,
                "checkpoint_state": cp4,
                "snapshot": self.load_run_snapshot(run_id),
            }
        except Exception:
            self._end_processing(run_id)
            raise

    def continue_to_report_draft(self, run_id: str) -> Dict[str, Any]:
        """CONTINUE from CP4 (APPROVED) -> Report Generation (DRAFT – NOT APPROVED) -> pauses at CP5 (PENDING).

        Guarantees:
        - Strictly verifies CP1–CP4 are APPROVED for current data_version and approved KPI/Diagnostic files exist.
        - Never recomputes KPIs if input data_version is unchanged; preserves exact run_id and data_version.
        - Records transition timestamp in workflow_state.json['stage_transitions'] (refresh-safe).
        - Never auto-approves CP4 or CP5.
        """
        cfg = self.get_run_config(run_id)
        loggers = setup_loggers(cfg.logs_dir)
        hitl = HITLController(cfg.logs_dir, hitl_logger=loggers["hitl"])
        sync = self.sync_data_version(run_id)
        data_version = sync["data_version"]
        for cp in ("CP1", "CP2", "CP3", "CP4"):
            hitl.require_approved(cp, data_version)

        # Ensure approved KPI and Diagnostic artifacts exist (never fabricate or recompute KPI here)
        required_kpi_diag = [
            cfg.processed_dir / "kpi_summary.csv",
            cfg.processed_dir / "diagnostic_gp_decomposition.json",
        ]
        missing = [p.name for p in required_kpi_diag if not p.exists()]
        if missing:
            raise WorkflowGateError(
                f"Không thể tạo báo cáo vì thiếu tệp KPI/Chẩn đoán đã phê duyệt: {', '.join(missing)}."
            )

        transitioned_at = datetime.now(timezone.utc).isoformat()
        self._begin_processing(run_id, "REPORT_DRAFT")
        try:
            draft_res = generate_final_report(
                cfg, run_id=run_id, data_version=data_version, hitl=hitl, official_release=False
            )
            cp5 = hitl.mark_pending("CP5", run_id=run_id, data_version=data_version)
            self._record_run_summary(cfg, run_id, data_version, "STOPPED_AT_CP5", "CP5", cp5["status"], "REPORT_DRAFT", hitl)
            st = self._end_processing(run_id, completed_stage="REPORT_DRAFT", data_version=data_version)
            st.setdefault("stage_transitions", []).append(
                {
                    "from_stage": "KPI_DASHBOARD_CP4",
                    "to_stage": "REPORT_GENERATION",
                    "transitioned_at": transitioned_at,
                    "run_id": run_id,
                    "data_version": data_version,
                }
            )
            self._write_state(run_id, st)
            return {
                "run_id": run_id,
                "data_version": data_version,
                "transitioned_at": transitioned_at,
                "draft": draft_res,
                "checkpoint_state": cp5,
                "snapshot": self.load_run_snapshot(run_id),
            }
        except Exception:
            self._end_processing(run_id)
            raise

    def continue_to_release(self, run_id: str) -> Dict[str, Any]:
        """CONTINUE from CP5 (APPROVED) -> Official Report Release (RELEASED)."""
        cfg = self.get_run_config(run_id)
        loggers = setup_loggers(cfg.logs_dir)
        hitl = HITLController(cfg.logs_dir, hitl_logger=loggers["hitl"])
        sync = self.sync_data_version(run_id)
        data_version = sync["data_version"]
        for cp in CHECKPOINT_ORDER:
            hitl.require_approved(cp, data_version)

        self._begin_processing(run_id, "OFFICIAL_RELEASE")
        try:
            official_res = generate_final_report(
                cfg, run_id=run_id, data_version=data_version, hitl=hitl, official_release=True
            )
            self._record_run_summary(cfg, run_id, data_version, STATUS_RELEASED, "CP5", "APPROVED", "OFFICIAL_REPORT", hitl)
            self._end_processing(run_id, completed_stage="RELEASED", data_version=data_version)
            return {
                "run_id": run_id,
                "official_report": official_res,
                "snapshot": self.load_run_snapshot(run_id),
            }
        except Exception:
            self._end_processing(run_id)
            raise

    # -------------------------------------------------------------------------
    # HITL APPROVE / REJECT / RERUN (NEVER AUTO-APPROVES OR AUTO-JUMPS!)
    # -------------------------------------------------------------------------
    def approve_checkpoint(
        self,
        run_id: str,
        checkpoint_id: str,
        approver: str,
        reason: str,
    ) -> Dict[str, Any]:
        """Record explicit human APPROVED decision after verifying stage outputs exist."""
        state = self._read_state(run_id)
        if state.get("processing_stage"):
            raise WorkflowGateError("Đang trong quá trình xử lý (PROCESSING); chưa thể phê duyệt.")
        cfg = self.get_run_config(run_id)
        loggers = setup_loggers(cfg.logs_dir)
        hitl = HITLController(cfg.logs_dir, hitl_logger=loggers["hitl"])
        sync = self.sync_data_version(run_id)
        data_version = sync["data_version"]

        required_files = {
            "CP1": [cfg.processed_dir / "profiling_report.json", cfg.reports_dir / "profiling_report.md"],
            "CP2": [cfg.processed_dir / "clean.csv", cfg.processed_dir / "reconciliation_audit.json", cfg.reports_dir / "data_validation_report.md"],
            "CP3": [cfg.processed_dir / "integrated.parquet", cfg.processed_dir / "eda_stats.json", cfg.reports_dir / "eda_report.md"],
            "CP4": [cfg.processed_dir / "kpi_summary.csv", cfg.processed_dir / "diagnostic_gp_decomposition.json", cfg.reports_dir / "diagnostic_summary.md"],
            "CP5": [cfg.reports_dir / "freshfood_analytics_report.md"],
        }
        missing = [p.name for p in required_files.get(checkpoint_id, []) if not p.exists()]
        if missing:
            raise WorkflowGateError(
                f"Không thể phê duyệt {checkpoint_id} vì giai đoạn xử lý chưa chạy xong (thiếu: {', '.join(missing)})."
            )

        dec = hitl.approve(
            checkpoint_id=checkpoint_id,
            approver=approver,
            reason=reason or f"Phê duyệt {checkpoint_id} cho phiên {run_id}.",
            run_id=run_id,
            data_version=data_version,
        )
        self._write_state(run_id, state)
        return dec

    def reject_checkpoint(
        self,
        run_id: str,
        checkpoint_id: str,
        approver: str,
        reason: str,
    ) -> Dict[str, Any]:
        """Record explicit human REJECTED decision (mandatory reason), marking affected downstream CPs STALE."""
        state = self._read_state(run_id)
        if state.get("processing_stage"):
            raise WorkflowGateError("Đang trong quá trình xử lý (PROCESSING); vui lòng chờ hoàn tất.")
        cfg = self.get_run_config(run_id)
        loggers = setup_loggers(cfg.logs_dir)
        hitl = HITLController(cfg.logs_dir, hitl_logger=loggers["hitl"])
        orch = PipelineOrchestrator(cfg)
        affected_ds = orch._existing_downstream_checkpoints(checkpoint_id)

        dec = hitl.reject(
            checkpoint_id=checkpoint_id,
            approver=approver,
            reason=reason,
            run_id=run_id,
            data_version=state.get("data_version", ""),
            affected_downstream=affected_ds,
        )
        self._write_state(run_id, state)
        return dec

    def rerun_stage(self, run_id: str, checkpoint_id: str, generate_charts: bool = True) -> Dict[str, Any]:
        """Re-execute a REJECTED or STALE stage to produce a new result version (v2+) requiring fresh human APPROVE."""
        self._begin_processing(run_id, f"RERUN_{checkpoint_id}")
        try:
            cfg = self.get_run_config(run_id)
            orch = PipelineOrchestrator(cfg)
            res = orch.rerun_rejected_stage(
                checkpoint_id=checkpoint_id,
                generate_charts=generate_charts,
                run_id_override=run_id,
            )
            self._end_processing(run_id, data_version=res.get("data_version"))
            return {"run_id": run_id, "orchestrator_result": res, "snapshot": self.load_run_snapshot(run_id)}
        except Exception:
            self._end_processing(run_id)
            raise

    def load_run_snapshot(self, run_id: str) -> Dict[str, Any]:
        """Load complete verified dashboard snapshot for this interactive workflow run."""
        state = self._read_state(run_id)
        cfg = self.get_run_config(run_id)
        snap = load_dashboard_snapshot(cfg)
        snap["run_id"] = run_id
        snap["data_version"] = state.get("data_version") or snap.get("data_version") or ""
        snap["workflow_state"] = state
        snap["is_interactive_workflow"] = True
        return snap
