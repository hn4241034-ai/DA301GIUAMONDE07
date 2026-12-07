"""Structured logging configuration for FRESHFOOD_ANALYTICS_AGENT.

Maintains three dedicated append-only log files inside ``logs/``:
- ``pipeline_execution.log``: Stage lifecycle, timing, Run IDs, and errors.
- ``data_quality.log``: Manifest/SHA-256 verification, profiling, duplicates, quarantine, reconciliation.
- ``hitl_audit.log``: Human-in-the-loop checkpoint decisions (CP1-CP5).
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict


def _build_file_logger(name: str, log_file: Path, level: int = logging.INFO) -> logging.Logger:
    """Create or reconfigure an isolated file-backed logger."""
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.propagate = False

    resolved = str(log_file.resolve())
    for handler in list(logger.handlers):
        if isinstance(handler, logging.FileHandler) and handler.baseFilename == resolved:
            return logger
        logger.removeHandler(handler)
        handler.close()

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S%z",
    )
    fh = logging.FileHandler(log_file, mode="a", encoding="utf-8")
    fh.setLevel(level)
    fh.setFormatter(formatter)
    logger.addHandler(fh)
    return logger


def setup_loggers(logs_dir: Path) -> Dict[str, logging.Logger]:
    """Initialize pipeline, data quality, and HITL audit loggers under ``logs_dir``."""
    logs_dir.mkdir(parents=True, exist_ok=True)
    tag = str(logs_dir.resolve())
    return {
        "pipeline": _build_file_logger(f"freshfood.pipeline.{tag}", logs_dir / "pipeline_execution.log"),
        "data_quality": _build_file_logger(f"freshfood.dq.{tag}", logs_dir / "data_quality.log"),
        "hitl": _build_file_logger(f"freshfood.hitl.{tag}", logs_dir / "hitl_audit.log"),
    }
