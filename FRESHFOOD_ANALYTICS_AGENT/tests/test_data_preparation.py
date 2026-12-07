"""Pytest suite for Data Preparation, Integrity, Deduplication, Quarantine, Integration & Replay."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from src.config import CANONICAL_TRANSACTION_COLUMNS, DataPathError
from src.data_preparation import (
    DuplicateConflictError,
    HashMismatchError,
    JoinFanoutError,
    SchemaValidationError,
    compute_sha256,
    load_schema_mapping,
    read_csv_with_lineage,
    run_cleaning,
    run_integration,
    run_profiling,
    run_replay_idempotency_test,
    validate_transaction_schemas,
    verify_manifest_and_files,
)
from tests.conftest import rebuild_manifest, write_utf8_bom_csv


def test_01_missing_input_file(synthetic_env):
    cfg = synthetic_env["config"]
    (synthetic_env["data_dir"] / "source_B.csv").unlink()
    with pytest.raises(DataPathError, match="source_B.csv"):
        verify_manifest_and_files(cfg)


def test_02_sha256_mismatch_manifest(synthetic_env):
    cfg = synthetic_env["config"]
    sa_path = synthetic_env["data_dir"] / "source_A.csv"
    sa_path.write_text(sa_path.read_text(encoding="utf-8-sig") + "\n", encoding="utf-8-sig")
    with pytest.raises(HashMismatchError, match="SHA-256 mismatch"):
        verify_manifest_and_files(cfg)


def test_03_invalid_schema_mapping(synthetic_env):
    cfg = synthetic_env["config"]
    (synthetic_env["data_dir"] / "schema_mapping.json").write_text('["not_an_object"]', encoding="utf-8")
    with pytest.raises(SchemaValidationError):
        load_schema_mapping(cfg)


def test_04_missing_required_column(synthetic_env):
    cfg = synthetic_env["config"]
    # Remove shelf_days_remaining column from source_A.csv
    sa_path = synthetic_env["data_dir"] / "source_A.csv"
    cols_minus_one = [c for c in CANONICAL_TRANSACTION_COLUMNS if c != "shelf_days_remaining"]
    write_utf8_bom_csv(sa_path, cols_minus_one, [])
    schema_map = load_schema_mapping(cfg)
    with pytest.raises(SchemaValidationError, match="shelf_days_remaining"):
        validate_transaction_schemas(cfg, schema_map, ["source_A.csv"])


def test_05_missing_values_quarantined_no_imputation(synthetic_env):
    cfg = synthetic_env["config"]
    audit = run_cleaning(cfg, run_id="TEST-05")
    quar = pd.read_csv(cfg.processed_dir / "quarantine.csv", keep_default_na=False)
    # R007 has empty store_id and must be quarantined, NOT imputed
    r007 = quar[quar["record_id"] == "R007"]
    assert len(r007) == 1
    assert "MISSING_STORE_ID" in r007.iloc[0]["reason"]
    # R004 has unit_price='not_available' and must NOT be turned into 0
    r004 = quar[quar["record_id"] == "R004"]
    assert len(r004) == 1
    assert r004.iloc[0]["unit_price"] == "not_available"
    assert audit["reconciliation_passed"] is True


def test_06_exact_duplicate_records(synthetic_env):
    cfg = synthetic_env["config"]
    audit = run_cleaning(cfg, run_id="TEST-06")
    dups = pd.read_csv(cfg.processed_dir / "duplicates.csv", keep_default_na=False)
    clean = pd.read_csv(cfg.processed_dir / "clean.csv", keep_default_na=False)
    # R005 and R007 each have 1 extra duplicate copy -> total 2 duplicate rows
    assert audit["duplicate_rows"] == 2
    assert set(dups["record_id"]) == {"R005", "R007"}
    # Exactly 1 canonical R005 in clean.csv
    assert (clean["record_id"] == "R005").sum() == 1


def test_07_conflicting_record_id_halts(synthetic_env):
    cfg = synthetic_env["config"]
    data_dir = synthetic_env["data_dir"]
    # Append conflicting R001 with different quantity into source_A.csv
    sa_path = data_dir / "source_A.csv"
    with open(sa_path, "a", encoding="utf-8-sig", newline="") as fh:
        fh.write("R001,2025-07-10,U001,P001,C001,STORE,99,20000,12000,0.10,COMPLETED,2\n")
    with pytest.raises(DuplicateConflictError, match="conflicting record_id"):
        run_cleaning(cfg, run_id="TEST-07")
    assert (cfg.processed_dir / "duplicate_conflicts.json").exists()


def test_08_reconciliation_exact_invariant(synthetic_env):
    cfg = synthetic_env["config"]
    audit = run_cleaning(cfg, run_id="TEST-08")
    # 4 rows in source_A + 5 rows in source_B = 9 raw rows
    # Clean: R001, R002, R003, R005, R006 = 5
    # Quarantine: R004, R007 = 2
    # Duplicates: extra R005, extra R007 = 2
    assert audit["raw_rows"] == 9
    assert audit["clean_rows"] == 5
    assert audit["quarantine_rows"] == 2
    assert audit["duplicate_rows"] == 2
    assert audit["raw_rows"] == audit["clean_rows"] + audit["quarantine_rows"] + audit["duplicate_rows"]
    assert audit["reconciliation_passed"] is True


def test_09_foreign_key_validation_and_normalization(synthetic_env):
    cfg = synthetic_env["config"]
    run_cleaning(cfg, run_id="TEST-09")
    clean = pd.read_csv(cfg.processed_dir / "clean.csv", dtype=str, keep_default_na=False)
    quar = pd.read_csv(cfg.processed_dir / "quarantine.csv", dtype=str, keep_default_na=False)
    # R001 had ' u001 ' and '20,000' -> normalized to U001 & 20000 in clean.csv
    r001 = clean[clean["record_id"] == "R001"].iloc[0]
    assert r001["store_id"] == "U001"
    assert r001["unit_price"] == "20000"
    # R005 had '15/10/2025' and 'completed' -> normalized to '2025-10-15' & 'COMPLETED'
    r005 = clean[clean["record_id"] == "R005"].iloc[0]
    assert r005["record_date"] == "2025-10-15"
    assert r005["status"] == "COMPLETED"
    # R004 had product_id='UNKNOWN' -> quarantined
    assert "INVALID_PRODUCT_FK:UNKNOWN" in quar[quar["record_id"] == "R004"].iloc[0]["reason"]


def test_10_join_fanout_detected_on_duplicate_dim_pk(synthetic_env):
    cfg = synthetic_env["config"]
    run_cleaning(cfg, run_id="TEST-10-CLEAN")
    # Inject duplicate store_id into units.csv
    units_path = synthetic_env["data_dir"] / "units.csv"
    with open(units_path, "a", encoding="utf-8-sig", newline="") as fh:
        fh.write("U001,Duplicate Store,BAC\n")
    with pytest.raises(JoinFanoutError, match="Duplicate primary key"):
        run_integration(cfg, run_id="TEST-10-INTEG")


def test_15_missing_units_csv_raises_data_path_error(synthetic_env):
    cfg = synthetic_env["config"]
    (synthetic_env["data_dir"] / "units.csv").unlink()
    with pytest.raises(DataPathError, match="units.csv"):
        run_profiling(cfg, run_id="TEST-15")


def test_16_multi_error_quarantine_counted_once(synthetic_env):
    cfg = synthetic_env["config"]
    audit = run_cleaning(cfg, run_id="TEST-16")
    quar = pd.read_csv(cfg.processed_dir / "quarantine.csv", keep_default_na=False)
    # Both R004 (3 errors) and R007 (3 errors) have multiple errors yet are each counted ONCE
    assert audit["quarantine_rows"] == 2
    assert audit["multi_error_quarantine_rows"] == 2
    r004_reason = quar[quar["record_id"] == "R004"].iloc[0]["reason"]
    assert "INVALID_PRODUCT_FK:UNKNOWN" in r004_reason
    assert "INVALID_UNIT_PRICE:not_available" in r004_reason
    assert "OUT_OF_RANGE_DISCOUNT_RATE:1.2" in r004_reason
    r007_reason = quar[quar["record_id"] == "R007"].iloc[0]["reason"]
    assert "MISSING_STORE_ID" in r007_reason
    assert "INVALID_RECORD_DATE" in r007_reason
    assert "NON_POSITIVE_QUANTITY:0" in r007_reason


def test_17_invalid_canonical_duplicate_goes_to_quarantine_and_extra_to_duplicates(synthetic_env):
    cfg = synthetic_env["config"]
    run_cleaning(cfg, run_id="TEST-17")
    clean = pd.read_csv(cfg.processed_dir / "clean.csv", keep_default_na=False)
    quar = pd.read_csv(cfg.processed_dir / "quarantine.csv", keep_default_na=False)
    dups = pd.read_csv(cfg.processed_dir / "duplicates.csv", keep_default_na=False)
    # R007 had 2 identical invalid copies: canonical -> quarantine.csv, extra -> duplicates.csv, 0 in clean.csv
    assert (clean["record_id"] == "R007").sum() == 0
    assert (quar["record_id"] == "R007").sum() == 1
    assert (dups["record_id"] == "R007").sum() == 1


def test_21_raw_and_reference_files_remain_readonly_unmodified(synthetic_env):
    cfg = synthetic_env["config"]
    data_dir = synthetic_env["data_dir"]
    before_hashes = {fn: compute_sha256(data_dir / fn) for fn in synthetic_env["csv_files"]}
    run_profiling(cfg, run_id="TEST-21-PROF")
    run_cleaning(cfg, run_id="TEST-21-CLEAN")
    run_integration(cfg, run_id="TEST-21-INTEG")
    after_hashes = {fn: compute_sha256(data_dir / fn) for fn in synthetic_env["csv_files"]}
    assert before_hashes == after_hashes


def test_22_replay_batch_excluded_from_2025_and_idempotent(synthetic_env, tmp_path: Path):
    cfg = synthetic_env["config"]
    run_cleaning(cfg, run_id="TEST-22-HIST")
    clean_2025 = pd.read_csv(cfg.processed_dir / "clean.csv", keep_default_na=False)
    assert "R_NEW_2026" not in set(clean_2025["record_id"])
    assert not any(str(d).startswith("2026-") for d in clean_2025["record_date"])

    # Run isolated two-pass replay test
    sandbox = tmp_path / "replay_sandbox"
    rep = run_replay_idempotency_test(cfg, run_id="TEST-22", sandbox_dir=sandbox)
    assert rep["idempotent_passed"] is True
    assert rep["same_valid_record_id_set"] is True
    assert rep["pass1_clean_rows"] == 6  # 5 historical clean + 1 new 2026-01
    assert rep["pass2_clean_rows"] == 6


def test_23_events_pre_aggregated_no_fanout_and_no_quarantine_resurrection(synthetic_env):
    cfg = synthetic_env["config"]
    run_cleaning(cfg, run_id="TEST-23-CLEAN")
    integ_audit = run_integration(cfg, run_id="TEST-23-INTEG")
    integ = pd.read_parquet(cfg.processed_dir / "integrated.parquet")
    assert integ_audit["pre_join_rows"] == integ_audit["post_join_rows"] == 5
    # R001 had 2 events (scores 2 and 4 -> mean 3.0) without duplicating rows
    r001 = integ[integ["record_id"] == "R001"]
    assert len(r001) == 1
    assert int(r001.iloc[0]["event_count"]) == 2
    assert float(r001.iloc[0]["event_score_mean"]) == pytest.approx(3.0)
    # R002 had 0 events -> event_count=0 and event_score_mean is NA (NOT 0!)
    r002 = integ[integ["record_id"] == "R002"].iloc[0]
    assert int(r002["event_count"]) == 0
    assert pd.isna(r002["event_score_mean"])
    # R004 was quarantined despite having event E3 -> MUST NOT be resurrected!
    assert "R004" not in set(integ["record_id"])


def test_27_multiline_csv_tracks_exact_logical_and_physical_line_start(tmp_path: Path):
    multiline_csv = tmp_path / "multiline.csv"
    multiline_csv.write_text(
        'col_a,col_b\n'
        '1,"line1\nline2"\n'
        '2,"single"\n',
        encoding="utf-8-sig",
    )
    header, rows = read_csv_with_lineage(multiline_csv)
    assert header == ["col_a", "col_b"]
    assert len(rows) == 2
    # Record 1 starts on physical line 2; record 2 starts on physical line 4 (NOT 3!)
    assert rows[0][0] == 1 and rows[0][1] == 2
    assert rows[1][0] == 2 and rows[1][1] == 4


def test_28_duplicate_overlap_with_validation_errors_exact_accounting(synthetic_env):
    cfg = synthetic_env["config"]
    audit = run_cleaning(cfg, run_id="TEST-28")
    ov = audit["duplicate_error_overlap"]
    # R005 is valid duplicate (1 group), R007 is invalid duplicate (1 group)
    assert ov["duplicate_groups_total"] == 2
    assert ov["duplicate_groups_with_valid_canonical"] == 1
    assert ov["duplicate_groups_with_invalid_canonical"] == 1
    assert ov["duplicate_extra_rows_that_also_had_errors"] == 1
    # Raw rows with errors before dedup = R004 (1) + R007 x2 (2) = 3 == quarantine (2) + dup_extra_errors (1)
    assert ov["raw_rows_with_errors_before_dedup"] == 3
    assert ov["error_accounting_matches"] is True
    assert (cfg.reports_dir / "data_validation_report.md").exists()


def test_29_clean_preserves_valid_statuses_and_never_deletes_outliers(synthetic_env):
    cfg = synthetic_env["config"]
    audit = run_cleaning(cfg, run_id="TEST-29")
    clean = pd.read_csv(cfg.processed_dir / "clean.csv", dtype=str, keep_default_na=False)
    # R003 (RETURNED) and R005 (high qty=25 outlier) must both remain in clean.csv
    assert "RETURNED" in set(clean["status"])
    assert "COMPLETED" in set(clean["status"])
    assert "R005" in set(clean["record_id"])
    assert audit["outlier_flagged_rows_preserved"] >= 1

