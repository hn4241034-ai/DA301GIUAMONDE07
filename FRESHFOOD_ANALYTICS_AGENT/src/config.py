"""Flexible configuration and canonical business rule definitions for FRESHFOOD_ANALYTICS_AGENT.

No personal user paths are hard-coded. Data directories can be configured via:
1. Explicit argument to ``PipelineConfig.load(data_dir=...)``
2. Environment variable ``FRESHFOOD_DATA_DIR``
3. ``config/pipeline_config.json`` (relative to project root)

If a configured file path does not exist, explicit ``DataPathError`` is raised
with configuration instructions—never silently switching to another file.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_FILE = PROJECT_ROOT / "config" / "pipeline_config.json"

CANONICAL_TRANSACTION_COLUMNS: List[str] = [
    "record_id",
    "record_date",
    "store_id",
    "product_id",
    "customer_id",
    "channel",
    "quantity",
    "unit_price",
    "unit_cost",
    "discount_rate",
    "status",
    "shelf_days_remaining",
]

VALID_CHANNELS = frozenset({"STORE", "APP", "PHONE"})
VALID_STATUSES = frozenset({"COMPLETED", "CANCELLED", "RETURNED"})
VALID_REGIONS = frozenset({"BAC", "TRUNG", "NAM"})
VALID_CATEGORIES = frozenset({"VEGETABLE", "FRUIT", "MEAT", "DAIRY"})
VALID_SEGMENTS = frozenset({"NEW", "REGULAR", "PRIORITY"})
VALID_EVENT_TYPES = frozenset({"QUALITY_REPORT"})

# Distinct lifecycle statuses (never interchangeable)
STATUS_VERIFIED = "VERIFIED"      # File integrity & SHA-256 verified
STATUS_VALIDATED = "VALIDATED"    # Data quality & reconciliation validated
STATUS_APPROVED = "APPROVED"      # Human checkpoint approved
STATUS_RELEASED = "RELEASED"      # Official report released after CP5=APPROVED


class DataPathError(FileNotFoundError):
    """Raised when a configured data directory or required source file is missing."""


@dataclass(frozen=True)
class PipelineConfig:
    """Immutable runtime configuration for FRESHFOOD_ANALYTICS_AGENT."""

    project_root: Path
    data_dir: Path
    processed_dir: Path
    reports_dir: Path
    charts_dir: Path
    logs_dir: Path
    dictionary_filename: str = "DATA_DICTIONARY (1).md"
    manifest_filename: str = "manifest.json"
    schema_mapping_filename: str = "schema_mapping.json"
    raw_transaction_files: List[str] = field(
        default_factory=lambda: ["source_A.csv", "source_B.csv"]
    )
    replay_batch_file: str = "replay_batch.csv"
    reference_files: Dict[str, str] = field(
        default_factory=lambda: {
            "units": "units.csv",
            "items": "items.csv",
            "parties": "parties.csv",
            "events": "events.csv",
            "targets": "targets.csv",
            "context": "context.csv",
        }
    )
    historical_year: int = 2025
    historical_start_date: str = "2025-01-01"
    historical_end_date: str = "2025-12-31"
    near_expiry_days_threshold: int = 3
    std_ddof: int = 1
    q3_months: List[str] = field(
        default_factory=lambda: ["2025-07", "2025-08", "2025-09"]
    )
    q4_months: List[str] = field(
        default_factory=lambda: ["2025-10", "2025-11", "2025-12"]
    )

    @classmethod
    def load(
        cls,
        config_path: Optional[Path] = None,
        data_dir: Optional[Path] = None,
        project_root: Optional[Path] = None,
        output_root: Optional[Path] = None,
    ) -> "PipelineConfig":
        """Load configuration from JSON, environment variable, or explicit override."""
        root = Path(project_root).resolve() if project_root else PROJECT_ROOT
        cfg_file = Path(config_path) if config_path else (root / "config" / "pipeline_config.json")

        raw_cfg: Dict = {}
        if cfg_file.exists():
            with open(cfg_file, "r", encoding="utf-8") as fh:
                raw_cfg = json.load(fh)

        env_data_dir = os.environ.get("FRESHFOOD_DATA_DIR")
        if data_dir is not None:
            resolved_data_dir = Path(data_dir).resolve()
        elif env_data_dir:
            resolved_data_dir = Path(env_data_dir).resolve()
        else:
            cfg_data_dir = raw_cfg.get("data_dir", "..")
            p = Path(cfg_data_dir)
            resolved_data_dir = p.resolve() if p.is_absolute() else (root / p).resolve()

        out_base = Path(output_root).resolve() if output_root else root
        out_dirs = raw_cfg.get("output_dirs", {})
        processed_dir = (out_base / out_dirs.get("processed", "data/processed")).resolve()
        reports_dir = (out_base / out_dirs.get("reports", "reports")).resolve()
        charts_dir = (out_base / out_dirs.get("charts", "reports/charts")).resolve()
        logs_dir = (out_base / out_dirs.get("logs", "logs")).resolve()

        analysis = raw_cfg.get("analysis_params", {})
        return cls(
            project_root=root,
            data_dir=resolved_data_dir,
            processed_dir=processed_dir,
            reports_dir=reports_dir,
            charts_dir=charts_dir,
            logs_dir=logs_dir,
            dictionary_filename=raw_cfg.get("dictionary_filename", "DATA_DICTIONARY (1).md"),
            manifest_filename=raw_cfg.get("manifest_filename", "manifest.json"),
            schema_mapping_filename=raw_cfg.get("schema_mapping_filename", "schema_mapping.json"),
            raw_transaction_files=list(raw_cfg.get("raw_transaction_files", ["source_A.csv", "source_B.csv"])),
            replay_batch_file=raw_cfg.get("replay_batch_file", "replay_batch.csv"),
            reference_files=dict(
                raw_cfg.get(
                    "reference_files",
                    {
                        "units": "units.csv",
                        "items": "items.csv",
                        "parties": "parties.csv",
                        "events": "events.csv",
                        "targets": "targets.csv",
                        "context": "context.csv",
                    },
                )
            ),
            historical_year=int(analysis.get("historical_year", 2025)),
            historical_start_date=str(analysis.get("historical_start_date", "2025-01-01")),
            historical_end_date=str(analysis.get("historical_end_date", "2025-12-31")),
            near_expiry_days_threshold=int(analysis.get("near_expiry_days_threshold", 3)),
            std_ddof=int(analysis.get("std_ddof", 1)),
            q3_months=list(analysis.get("q3_months", ["2025-07", "2025-08", "2025-09"])),
            q4_months=list(analysis.get("q4_months", ["2025-10", "2025-11", "2025-12"])),
        )

    def resolve_source_file(self, filename: str, must_exist: bool = True) -> Path:
        """Resolve a configured source file without silently switching to another file."""
        if not self.data_dir.exists() or not self.data_dir.is_dir():
            raise DataPathError(
                f"Configured data directory does not exist: '{self.data_dir}'. "
                "Please set FRESHFOOD_DATA_DIR or update 'data_dir' in config/pipeline_config.json."
            )
        target = self.data_dir / filename
        if must_exist and not target.exists():
            raise DataPathError(
                f"Required source file not found: '{target}'. "
                "Verify the file name and update 'data_dir' or file settings in "
                "config/pipeline_config.json (or set FRESHFOOD_DATA_DIR). "
                "The pipeline will not silently switch to another file."
            )
        return target

    def ensure_output_dirs(self) -> None:
        """Create output directories (processed, reports, charts, logs) if needed."""
        for directory in (self.processed_dir, self.reports_dir, self.charts_dir, self.logs_dir):
            directory.mkdir(parents=True, exist_ok=True)
