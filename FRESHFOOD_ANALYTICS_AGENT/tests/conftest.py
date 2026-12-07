"""Shared isolated synthetic fixtures for FRESHFOOD_ANALYTICS_AGENT pytest suite.

All fixtures live strictly under ``tmp_path``; original DE07 data and production
HITL state are NEVER modified or touched by tests.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import CANONICAL_TRANSACTION_COLUMNS, PipelineConfig


@pytest.fixture(autouse=True)
def _isolate_workflow_runs_dir(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Ensure pytest runs never collide with a live user's interactive workflow_runs/ session."""
    monkeypatch.setenv("FRESHFOOD_WORKFLOW_RUNS_DIR", str(tmp_path / "_pytest_wf_runs"))


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        h.update(fh.read())
    return h.hexdigest()


def write_utf8_bom_csv(path: Path, fieldnames: List[str], rows: List[Dict[str, Any]]) -> None:
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            writer.writerow(r)


def rebuild_manifest(data_dir: Path, csv_filenames: List[str]) -> Path:
    entries = []
    for fn in sorted(csv_filenames):
        p = data_dir / fn
        with open(p, "r", encoding="utf-8-sig", newline="") as fh:
            reader = csv.reader(fh)
            next(reader, None)
            row_count = sum(1 for _ in reader)
        entries.append(
            {
                "file": fn,
                "rows": row_count,
                "sha256": _sha256(p),
                "bytes": p.stat().st_size,
            }
        )
    mpath = data_dir / "manifest.json"
    mpath.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    return mpath


def build_synthetic_workspace(tmp_path: Path) -> Dict[str, Any]:
    """Create a complete, valid synthetic DE07 dataset + isolated output dirs."""
    data_dir = tmp_path / "synthetic_data"
    out_root = tmp_path / "run_outputs"
    data_dir.mkdir(parents=True, exist_ok=True)
    out_root.mkdir(parents=True, exist_ok=True)

    # Data Dictionary marker file
    (data_dir / "DATA_DICTIONARY (1).md").write_text(
        "# Test Data Dictionary\n"
        "ROUND_HALF_UP\nSUM(r)\nSUM(g)\nshelf_days_remaining <= 3\n",
        encoding="utf-8",
    )

    # schema_mapping.json
    schema_mapping = {
        "source_A.csv": {c: c for c in CANONICAL_TRANSACTION_COLUMNS},
        "source_B.csv": {f"src_{c}": c for c in CANONICAL_TRANSACTION_COLUMNS},
    }
    (data_dir / "schema_mapping.json").write_text(
        json.dumps(schema_mapping, indent=2), encoding="utf-8"
    )

    # Dimension tables
    write_utf8_bom_csv(
        data_dir / "units.csv",
        ["store_id", "unit_name", "region"],
        [
            {"store_id": "U001", "unit_name": "Cửa hàng 01", "region": "BAC"},
            {"store_id": "U002", "unit_name": "Cửa hàng 02", "region": "NAM"},
        ],
    )
    write_utf8_bom_csv(
        data_dir / "items.csv",
        ["product_id", "item_name", "category", "standard_price", "sla_days"],
        [
            {"product_id": "P001", "item_name": "Rau cải", "category": "VEGETABLE", "standard_price": "20000", "sla_days": "2"},
            {"product_id": "P002", "item_name": "Thịt heo", "category": "MEAT", "standard_price": "100000", "sla_days": "3"},
        ],
    )
    write_utf8_bom_csv(
        data_dir / "parties.csv",
        ["customer_id", "segment"],
        [
            {"customer_id": "C001", "segment": "REGULAR"},
            {"customer_id": "C002", "segment": "PRIORITY"},
        ],
    )

    # Targets & Context (Q3 + Q4 months, including 1 store-month with ZERO sales: 2025-08 U002)
    write_utf8_bom_csv(
        data_dir / "targets.csv",
        ["month", "store_id", "revenue_target"],
        [
            {"month": "2025-07", "store_id": "U001", "revenue_target": "500000"},
            {"month": "2025-07", "store_id": "U002", "revenue_target": "300000"},
            {"month": "2025-08", "store_id": "U002", "revenue_target": "200000"},
            {"month": "2025-10", "store_id": "U001", "revenue_target": "500000"},
            {"month": "2025-10", "store_id": "U002", "revenue_target": "300000"},
        ],
    )
    write_utf8_bom_csv(
        data_dir / "context.csv",
        ["month", "store_id", "promo_index", "operating_days"],
        [
            {"month": "2025-07", "store_id": "U001", "promo_index": "4", "operating_days": "31"},
            {"month": "2025-07", "store_id": "U002", "promo_index": "5", "operating_days": "31"},
            {"month": "2025-08", "store_id": "U002", "promo_index": "3", "operating_days": "31"},
            {"month": "2025-10", "store_id": "U001", "promo_index": "6", "operating_days": "31"},
            {"month": "2025-10", "store_id": "U002", "promo_index": "7", "operating_days": "31"},
        ],
    )

    # source_A.csv: clean + normalizable + quarantine rows
    source_a_rows = [
        # Valid Q3 COMPLETED (with comma price and whitespace store_id -> normalizable!)
        {
            "record_id": "R001", "record_date": "2025-07-10", "store_id": " u001 ",
            "product_id": "P001", "customer_id": "C001", "channel": "STORE",
            "quantity": "10", "unit_price": "20,000", "unit_cost": "12000",
            "discount_rate": "0.10", "status": "COMPLETED", "shelf_days_remaining": "2",
        },
        # Valid Q3 COMPLETED (standard shelf days)
        {
            "record_id": "R002", "record_date": "2025-07-15", "store_id": "U002",
            "product_id": "P002", "customer_id": "C002", "channel": "APP",
            "quantity": "3", "unit_price": "100000", "unit_cost": "70000",
            "discount_rate": "0.0", "status": "COMPLETED", "shelf_days_remaining": "8",
        },
        # Valid Q3 RETURNED (must stay in clean.csv, recognized revenue = 0)
        {
            "record_id": "R003", "record_date": "2025-07-20", "store_id": "U001",
            "product_id": "P001", "customer_id": "C001", "channel": "PHONE",
            "quantity": "2", "unit_price": "20000", "unit_cost": "12000",
            "discount_rate": "0.0", "status": "RETURNED", "shelf_days_remaining": "5",
        },
        # Quarantine row with MULTIPLE errors (UNKNOWN product + not_available price + discount 1.2)
        {
            "record_id": "R004", "record_date": "2025-07-22", "store_id": "U001",
            "product_id": "UNKNOWN", "customer_id": "C001", "channel": "STORE",
            "quantity": "2", "unit_price": "not_available", "unit_cost": "12000",
            "discount_rate": "1.2", "status": "COMPLETED", "shelf_days_remaining": "4",
        },
    ]
    write_utf8_bom_csv(data_dir / "source_A.csv", CANONICAL_TRANSACTION_COLUMNS, source_a_rows)

    # source_B.csv: Q4 COMPLETED (with DD/MM/YYYY, lowercase status, exact duplicate, invalid canonical duplicate, invalid rows)
    sb_cols = [f"src_{c}" for c in CANONICAL_TRANSACTION_COLUMNS]
    source_b_rows = [
        # Valid Q4 COMPLETED (DD/MM/YYYY + lowercase status + large outlier quantity preserved!)
        {
            "src_record_id": "R005", "src_record_date": "15/10/2025", "src_store_id": "U001",
            "src_product_id": "P001", "src_customer_id": "C002", "src_channel": "STORE",
            "src_quantity": "25", "src_unit_price": "20000", "src_unit_cost": "12000",
            "src_discount_rate": "0.20", "src_status": "completed", "src_shelf_days_remaining": "1",
        },
        # Exact duplicate of R005 -> goes to duplicates.csv
        {
            "src_record_id": "R005", "src_record_date": "2025-10-15", "src_store_id": "U001",
            "src_product_id": "P001", "src_customer_id": "C002", "src_channel": "STORE",
            "src_quantity": "25", "src_unit_price": "20000", "src_unit_cost": "12000",
            "src_discount_rate": "0.20", "src_status": "COMPLETED", "src_shelf_days_remaining": "1",
        },
        # Valid Q4 COMPLETED for U002
        {
            "src_record_id": "R006", "src_record_date": "2025-10-18", "src_store_id": "U002",
            "src_product_id": "P002", "src_customer_id": "C001", "src_channel": "APP",
            "src_quantity": "4", "src_unit_price": "100000", "src_unit_cost": "65000",
            "src_discount_rate": "0.05", "src_status": "COMPLETED", "src_shelf_days_remaining": "6",
        },
        # Invalid row (empty store_id + bad calendar date + quantity=0) WITH an exact duplicate copy
        {
            "src_record_id": "R007", "src_record_date": "2025-02-30", "src_store_id": "",
            "src_product_id": "P001", "src_customer_id": "C001", "src_channel": "STORE",
            "src_quantity": "0", "src_unit_price": "20000", "src_unit_cost": "12000",
            "src_discount_rate": "0.0", "src_status": "COMPLETED", "src_shelf_days_remaining": "3",
        },
        {
            "src_record_id": "R007", "src_record_date": "2025-02-30", "src_store_id": "",
            "src_product_id": "P001", "src_customer_id": "C001", "src_channel": "STORE",
            "src_quantity": "0", "src_unit_price": "20000", "src_unit_cost": "12000",
            "src_discount_rate": "0.0", "src_status": "COMPLETED", "src_shelf_days_remaining": "3",
        },
    ]
    write_utf8_bom_csv(data_dir / "source_B.csv", sb_cols, source_b_rows)

    # events.csv: multiple events for R001, plus 2 events attached to QUARANTINED R004!
    write_utf8_bom_csv(
        data_dir / "events.csv",
        ["event_id", "record_id", "event_type", "event_date", "event_score"],
        [
            {"event_id": "E1", "record_id": "R001", "event_type": "QUALITY_REPORT", "event_date": "2025-07-11", "event_score": "2"},
            {"event_id": "E2", "record_id": "R001", "event_type": "QUALITY_REPORT", "event_date": "2025-07-12", "event_score": "4"},
            {"event_id": "E3", "record_id": "R004", "event_type": "QUALITY_REPORT", "event_date": "2025-07-23", "event_score": "5"},
            {"event_id": "E4", "record_id": "R005", "event_type": "QUALITY_REPORT", "event_date": "2025-10-16", "event_score": "3"},
        ],
    )

    # replay_batch.csv: 1 new 2026-01 record + 1 existing 2025 record (R001)
    write_utf8_bom_csv(
        data_dir / "replay_batch.csv",
        CANONICAL_TRANSACTION_COLUMNS,
        [
            {
                "record_id": "R_NEW_2026", "record_date": "2026-01-05", "store_id": "U001",
                "product_id": "P001", "customer_id": "C001", "channel": "STORE",
                "quantity": "5", "unit_price": "20000", "unit_cost": "12000",
                "discount_rate": "0.0", "status": "COMPLETED", "shelf_days_remaining": "5",
            },
            {
                "record_id": "R001", "record_date": "2025-07-10", "store_id": "U001",
                "product_id": "P001", "customer_id": "C001", "channel": "STORE",
                "quantity": "10", "unit_price": "20000", "unit_cost": "12000",
                "discount_rate": "0.10", "status": "COMPLETED", "shelf_days_remaining": "2",
            },
        ],
    )

    csv_files = [
        "units.csv", "items.csv", "parties.csv", "targets.csv",
        "context.csv", "events.csv", "source_A.csv", "source_B.csv", "replay_batch.csv",
    ]
    rebuild_manifest(data_dir, csv_files)

    cfg = PipelineConfig.load(data_dir=data_dir, output_root=out_root)
    return {"config": cfg, "data_dir": data_dir, "out_root": out_root, "csv_files": csv_files}


@pytest.fixture()
def synthetic_env(tmp_path: Path) -> Dict[str, Any]:
    return build_synthetic_workspace(tmp_path)
