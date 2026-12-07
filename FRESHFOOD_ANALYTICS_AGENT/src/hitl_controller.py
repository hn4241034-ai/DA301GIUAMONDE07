"""Human-in-the-Loop (HITL) Checkpoint Controller for FRESHFOOD_ANALYTICS_AGENT.

Manages 5 mandatory checkpoints (CP1-CP5) with statuses ``PENDING``, ``APPROVED``,
``REJECTED``. Production pipelines MUST halt at any checkpoint that is not
``APPROVED`` for the current ``data_version`` hash. Auto-approval is strictly
prohibited.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

CHECKPOINT_ORDER: List[str] = ["CP1", "CP2", "CP3", "CP4", "CP5"]

CHECKPOINT_DESCRIPTIONS: Dict[str, str] = {
    "CP1": "Data Profiling và Schema",
    "CP2": "Data Cleaning và Validation",
    "CP3": "EDA Results",
    "CP4": "KPI và Diagnostic Analysis",
    "CP5": "Final Report",
}

CHECKPOINT_REWIND_STAGE: Dict[str, str] = {
    "CP1": "DATA_PROFILING",
    "CP2": "DATA_CLEANING",
    "CP3": "EDA",
    "CP4": "KPI_ENGINE",
    "CP5": "REPORT_DRAFT",
}

VALID_HITL_STATUSES = frozenset({"PENDING", "APPROVED", "REJECTED", "STALE"})


class HITLCheckpointError(Exception):
    """Raised on invalid HITL transition or blocked checkpoint gate."""


@dataclass
class CheckpointDecision:
    """Persistent record of a single HITL checkpoint state or decision."""

    checkpoint_id: str
    status: str
    approver: str
    timestamp: str
    reason: str
    run_id: str
    data_version: str
    rewind_stage: Optional[str] = None
    stage_version: int = 1

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class HITLController:
    """File-backed controller governing CP1-CP5 approvals and hash-based invalidation."""

    def __init__(
        self,
        logs_dir: Path,
        hitl_logger: Optional[logging.Logger] = None,
    ) -> None:
        self.logs_dir = Path(logs_dir)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.state_file = self.logs_dir / "hitl_state.json"
        self.history_file = self.logs_dir / "hitl_history.jsonl"
        self.logger = hitl_logger
        self._state: Dict[str, Dict[str, Any]] = self._load_or_init_state()

    def _default_state(self) -> Dict[str, Dict[str, Any]]:
        now = datetime.now(timezone.utc).isoformat()
        return {
            cp: CheckpointDecision(
                checkpoint_id=cp,
                status="PENDING",
                approver="",
                timestamp=now,
                reason="Initialized as PENDING; awaiting human review.",
                run_id="",
                data_version="",
                rewind_stage=None,
            ).to_dict()
            for cp in CHECKPOINT_ORDER
        }

    def _load_or_init_state(self) -> Dict[str, Dict[str, Any]]:
        if self.state_file.exists():
            with open(self.state_file, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            for cp in CHECKPOINT_ORDER:
                if cp not in data:
                    data[cp] = self._default_state()[cp]
            return data
        state = self._default_state()
        self._save_state(state)
        return state

    def _save_state(self, state: Dict[str, Dict[str, Any]]) -> None:
        with open(self.state_file, "w", encoding="utf-8") as fh:
            json.dump(state, fh, ensure_ascii=False, indent=2)

    def _append_history(self, decision: CheckpointDecision) -> None:
        with open(self.history_file, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(decision.to_dict(), ensure_ascii=False) + "\n")
        if self.logger:
            self.logger.info(
                "checkpoint=%s | status=%s | approver=%s | run_id=%s | data_version=%s | reason=%s",
                decision.checkpoint_id,
                decision.status,
                decision.approver or "SYSTEM",
                decision.run_id,
                decision.data_version[:12] if decision.data_version else "",
                decision.reason,
            )

    def get_state(self, checkpoint_id: str) -> Dict[str, Any]:
        """Return the current persisted state dict for a checkpoint."""
        self._validate_checkpoint_id(checkpoint_id)
        return dict(self._state[checkpoint_id])

    def get_all_states(self) -> Dict[str, Dict[str, Any]]:
        """Return all 5 checkpoint states in order."""
        return {cp: dict(self._state[cp]) for cp in CHECKPOINT_ORDER}

    def get_history(self) -> List[Dict[str, Any]]:
        """Return append-only list of all recorded HITL decisions."""
        if not self.history_file.exists():
            return []
        entries: List[Dict[str, Any]] = []
        with open(self.history_file, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    entries.append(json.loads(line))
        return entries

    def _validate_checkpoint_id(self, checkpoint_id: str) -> None:
        if checkpoint_id not in CHECKPOINT_ORDER:
            raise HITLCheckpointError(
                f"Unknown checkpoint_id '{checkpoint_id}'. Must be one of {CHECKPOINT_ORDER}."
            )

    def invalidate_on_data_change(self, new_data_version: str, run_id: str) -> List[str]:
        """Mark previously APPROVED/REJECTED/executed checkpoints as STALE if source data hash changed."""
        invalidated: List[str] = []
        now = datetime.now(timezone.utc).isoformat()
        for cp in CHECKPOINT_ORDER:
            cur = self._state[cp]
            cur_ver = cur.get("data_version", "")
            if cur["status"] != "PENDING" and cur_ver and cur_ver != new_data_version:
                decision = CheckpointDecision(
                    checkpoint_id=cp,
                    status="STALE",
                    approver="SYSTEM_HASH_GUARD",
                    timestamp=now,
                    reason=(
                        f"Source data hash changed ({cur_ver[:12]} -> {new_data_version[:12]}); "
                        "marked STALE — rerun and re-approval required."
                    ),
                    run_id=run_id,
                    data_version=new_data_version,
                    rewind_stage=CHECKPOINT_REWIND_STAGE[cp],
                    stage_version=int(cur.get("stage_version") or 1),
                )
                self._state[cp] = decision.to_dict()
                self._append_history(decision)
                invalidated.append(cp)
        if invalidated:
            self._save_state(self._state)
        return invalidated

    def mark_downstream_stale(
        self,
        from_checkpoint: str,
        run_id: str,
        data_version: str,
        reason: str = "",
        affected_checkpoints: Optional[List[str]] = None,
    ) -> List[str]:
        """Mark affected downstream checkpoints STALE after an upstream rejection or rerun output change."""
        self._validate_checkpoint_id(from_checkpoint)
        idx = CHECKPOINT_ORDER.index(from_checkpoint)
        forced = set(affected_checkpoints or [])
        now = datetime.now(timezone.utc).isoformat()
        rewind_stage = CHECKPOINT_REWIND_STAGE[from_checkpoint]
        marked: List[str] = []

        for downstream_cp in CHECKPOINT_ORDER[idx + 1 :]:
            cur = self._state[downstream_cp]
            was_reached = (
                cur.get("status") in {"APPROVED", "REJECTED", "STALE"}
                or bool(cur.get("run_id"))
                or bool(cur.get("data_version"))
                or (downstream_cp in forced)
            )
            if not was_reached:
                continue
            if (
                cur.get("status") == "STALE"
                and cur.get("run_id") == run_id
                and cur.get("data_version") == data_version
                and cur.get("rewind_stage") == rewind_stage
            ):
                marked.append(downstream_cp)
                continue
            stale_dec = CheckpointDecision(
                checkpoint_id=downstream_cp,
                status="STALE",
                approver="SYSTEM_STALE_GUARD",
                timestamp=now,
                reason=reason
                or (
                    f"Marked STALE (rerun required) because upstream {from_checkpoint} "
                    "was rejected or produced a new result version."
                ),
                run_id=run_id,
                data_version=data_version,
                rewind_stage=rewind_stage,
                stage_version=int(cur.get("stage_version") or 1),
            )
            self._state[downstream_cp] = stale_dec.to_dict()
            self._append_history(stale_dec)
            marked.append(downstream_cp)

        if marked:
            self._save_state(self._state)
        return marked

    def mark_pending_after_rerun(
        self,
        checkpoint_id: str,
        run_id: str,
        data_version: str,
        stage_version: int,
        reason: str = "",
    ) -> Dict[str, Any]:
        """Transition a REJECTED/STALE checkpoint back to PENDING after its stage is re-executed.

        Produces a new tracked ``stage_version`` and NEVER auto-approves the checkpoint.
        """
        self._validate_checkpoint_id(checkpoint_id)
        decision = CheckpointDecision(
            checkpoint_id=checkpoint_id,
            status="PENDING",
            approver="SYSTEM_RERUN",
            timestamp=datetime.now(timezone.utc).isoformat(),
            reason=reason
            or (
                f"Re-executed stage {CHECKPOINT_REWIND_STAGE[checkpoint_id]} -> result version v{stage_version}; "
                "awaiting fresh human review and APPROVE."
            ),
            run_id=run_id,
            data_version=data_version,
            rewind_stage=None,
            stage_version=stage_version,
        )
        self._state[checkpoint_id] = decision.to_dict()
        self._save_state(self._state)
        self._append_history(decision)
        return decision.to_dict()

    def mark_pending(self, checkpoint_id: str, run_id: str, data_version: str, reason: str = "") -> Dict[str, Any]:
        """Record that a stage has reached a checkpoint and is awaiting human review (PENDING)."""
        self._validate_checkpoint_id(checkpoint_id)
        cur = self._state[checkpoint_id]
        # Do not overwrite an existing valid APPROVED decision for the exact same data_version
        if cur["status"] == "APPROVED" and cur.get("data_version") == data_version:
            return dict(cur)
        # Idempotent guard: do not append duplicate PENDING records for the same run_id & data_version
        if (
            cur["status"] == "PENDING"
            and cur.get("data_version") == data_version
            and cur.get("run_id") == run_id
            and run_id
        ):
            return dict(cur)

        cur_stage_ver = int(cur.get("stage_version") or 1)
        next_stage_ver = cur_stage_ver + 1 if cur["status"] == "STALE" else cur_stage_ver
        decision = CheckpointDecision(
            checkpoint_id=checkpoint_id,
            status="PENDING",
            approver="",
            timestamp=datetime.now(timezone.utc).isoformat(),
            reason=reason or f"Reached {checkpoint_id} ({CHECKPOINT_DESCRIPTIONS[checkpoint_id]}); awaiting human approval.",
            run_id=run_id,
            data_version=data_version,
            rewind_stage=None,
            stage_version=next_stage_ver,
        )
        self._state[checkpoint_id] = decision.to_dict()
        self._save_state(self._state)
        self._append_history(decision)
        return decision.to_dict()

    def approve(
        self,
        checkpoint_id: str,
        approver: str,
        reason: str,
        run_id: str,
        data_version: str,
    ) -> Dict[str, Any]:
        """Record an explicit human APPROVED decision for a checkpoint.

        Requires:
        - Checkpoint is NOT currently REJECTED or STALE (must re-run stage first to produce new result version).
        - All preceding checkpoints are already APPROVED for the same data_version.
        Idempotent against duplicate clicks: if already APPROVED for the same data_version,
        returns the existing record without duplicating history entries.
        """
        self._validate_checkpoint_id(checkpoint_id)
        if not approver or not approver.strip():
            raise HITLCheckpointError("Approver identity is required for APPROVED decision.")
        if not data_version or not data_version.strip():
            raise HITLCheckpointError("data_version hash is required for APPROVED decision.")

        # Idempotent double-click / duplicate-approval guard
        cur = self._state[checkpoint_id]
        if cur["status"] == "APPROVED" and cur.get("data_version") == data_version:
            return dict(cur)

        if cur["status"] == "REJECTED":
            raise HITLCheckpointError(
                f"Cannot approve {checkpoint_id} while status is REJECTED. "
                f"Fix the issue and re-run stage '{CHECKPOINT_REWIND_STAGE[checkpoint_id]}' "
                "to generate a new result version before approving."
            )
        if cur["status"] == "STALE":
            raise HITLCheckpointError(
                f"Cannot approve {checkpoint_id} while status is STALE. "
                f"Re-run stage '{CHECKPOINT_REWIND_STAGE[checkpoint_id]}' on the latest upstream outputs before approving."
            )

        idx = CHECKPOINT_ORDER.index(checkpoint_id)
        for prev_cp in CHECKPOINT_ORDER[:idx]:
            if not self.is_approved(prev_cp, data_version):
                raise HITLCheckpointError(
                    f"Cannot approve {checkpoint_id} before preceding checkpoint {prev_cp} is APPROVED "
                    f"for data_version={data_version[:12]}."
                )

        decision = CheckpointDecision(
            checkpoint_id=checkpoint_id,
            status="APPROVED",
            approver=approver.strip(),
            timestamp=datetime.now(timezone.utc).isoformat(),
            reason=(reason or "Approved by reviewer.").strip(),
            run_id=run_id,
            data_version=data_version,
            rewind_stage=None,
            stage_version=int(cur.get("stage_version") or 1),
        )
        self._state[checkpoint_id] = decision.to_dict()
        self._save_state(self._state)
        self._append_history(decision)
        return decision.to_dict()

    def reject(
        self,
        checkpoint_id: str,
        approver: str,
        reason: str,
        run_id: str,
        data_version: str,
        affected_downstream: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Record an explicit human REJECTED decision, rewinding pipeline & marking affected downstream CPs STALE."""
        self._validate_checkpoint_id(checkpoint_id)
        if not approver or not approver.strip():
            raise HITLCheckpointError("Approver identity is required for REJECTED decision.")
        if not reason or not reason.strip():
            raise HITLCheckpointError("Rejection reason is mandatory when rejecting a checkpoint.")

        # Idempotent double-click guard for identical rejection
        cur = self._state[checkpoint_id]
        if (
            cur["status"] == "REJECTED"
            and cur.get("data_version") == data_version
            and cur.get("reason") == reason.strip()
        ):
            return dict(cur)

        rewind_stage = CHECKPOINT_REWIND_STAGE[checkpoint_id]
        decision = CheckpointDecision(
            checkpoint_id=checkpoint_id,
            status="REJECTED",
            approver=approver.strip(),
            timestamp=datetime.now(timezone.utc).isoformat(),
            reason=reason.strip(),
            run_id=run_id,
            data_version=data_version,
            rewind_stage=rewind_stage,
            stage_version=int(cur.get("stage_version") or 1),
        )
        self._state[checkpoint_id] = decision.to_dict()
        self._append_history(decision)

        # Invalidate downstream checkpoints:
        # - Affected checkpoints (previously APPROVED/REJECTED/STALE or already executed with artifacts) -> STALE
        # - Untouched never-executed checkpoints -> PENDING (SYSTEM_REWIND)
        idx = CHECKPOINT_ORDER.index(checkpoint_id)
        forced_stale = set(affected_downstream or [])
        now = datetime.now(timezone.utc).isoformat()
        for downstream_cp in CHECKPOINT_ORDER[idx + 1 :]:
            ds_cur = self._state[downstream_cp]
            ds_was_affected = (
                ds_cur.get("status") in {"APPROVED", "REJECTED", "STALE"}
                or bool(ds_cur.get("run_id"))
                or bool(ds_cur.get("data_version"))
                or (downstream_cp in forced_stale)
            )
            if ds_was_affected:
                reset_dec = CheckpointDecision(
                    checkpoint_id=downstream_cp,
                    status="STALE",
                    approver="SYSTEM_STALE_GUARD",
                    timestamp=now,
                    reason=(
                        f"Marked STALE (rerun required) because upstream {checkpoint_id} was REJECTED "
                        f"({reason.strip()})."
                    ),
                    run_id=run_id,
                    data_version=data_version,
                    rewind_stage=rewind_stage,
                    stage_version=int(ds_cur.get("stage_version") or 1),
                )
            else:
                reset_dec = CheckpointDecision(
                    checkpoint_id=downstream_cp,
                    status="PENDING",
                    approver="SYSTEM_REWIND",
                    timestamp=now,
                    reason=f"Reset to PENDING because upstream {checkpoint_id} was REJECTED.",
                    run_id=run_id,
                    data_version=data_version,
                    rewind_stage=rewind_stage,
                    stage_version=int(ds_cur.get("stage_version") or 1),
                )
            self._state[downstream_cp] = reset_dec.to_dict()
            self._append_history(reset_dec)

        self._save_state(self._state)
        return decision.to_dict()

    def is_approved(self, checkpoint_id: str, data_version: str) -> bool:
        """Return True strictly if checkpoint is APPROVED and matches current data_version."""
        self._validate_checkpoint_id(checkpoint_id)
        cur = self._state[checkpoint_id]
        return cur["status"] == "APPROVED" and cur.get("data_version") == data_version

    def has_valid_history_approval(self, checkpoint_id: str, data_version: str) -> bool:
        """Verify append-only hitl_history.jsonl contains an active human APPROVED decision for data_version."""
        self._validate_checkpoint_id(checkpoint_id)
        if not data_version:
            return False
        cp_entries = [
            e for e in self.get_history()
            if e.get("checkpoint_id") == checkpoint_id and e.get("data_version") == data_version
        ]
        if not cp_entries:
            return False
        # Walk chronologically; any REJECTED, STALE, or SYSTEM reset invalidates prior approval
        approved = False
        for entry in cp_entries:
            st_val = str(entry.get("status", "")).upper()
            approver = str(entry.get("approver", "")).strip()
            if st_val == "APPROVED" and approver and not approver.upper().startswith("SYSTEM"):
                approved = True
            elif st_val in {"REJECTED", "STALE"} or (
                st_val == "PENDING"
                and approver.upper() in {"SYSTEM_HASH_GUARD", "SYSTEM_REWIND", "SYSTEM_STALE_GUARD", "SYSTEM_RERUN"}
            ):
                approved = False
        return approved

    def require_approved(self, checkpoint_id: str, data_version: str) -> None:
        """Raise HITLCheckpointError if checkpoint is not APPROVED for data_version."""
        if not self.is_approved(checkpoint_id, data_version):
            cur = self._state[checkpoint_id]
            raise HITLCheckpointError(
                f"Checkpoint {checkpoint_id} ({CHECKPOINT_DESCRIPTIONS[checkpoint_id]}) is "
                f"'{cur['status']}' (data_version_match={cur.get('data_version') == data_version}). "
                "Human APPROVED decision is required before proceeding."
            )
