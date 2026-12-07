"""Data Preparation module for FRESHFOOD_ANALYTICS_AGENT.

Implements deterministic, auditable Python processing strictly aligned with
``DATA_DICTIONARY (1).md`` and ``skills/data_preparation/SKILL.md``:
- Read-only CSV ingestion with exact ``source_file``, ``source_record_index``,
  and physical ``source_line_start`` tracking (safe for multiline CSV fields).
- Manifest & SHA-256 verification (VERIFIED status).
- Schema validation against ``schema_mapping.json``.
- Comprehensive Data Profiling (JSON + Markdown report for CP1).
- Normalization, deterministic deduplication (with conflict HALT), multi-error
  quarantine (single-counted per record), outlier flagging (never auto-deleted),
  and strict reconciliation ``raw_rows == clean_rows + quarantine_rows + duplicate_rows``.
- Grain-safe Multi-Source Integration (dimension PK checks, pre-aggregated
  ``events.csv`` with ``event_count=0`` / ``event_score_mean=NA``, anti-fanout
  verification, zero quarantined record resurrection).
- Isolated Replay Batch idempotency verification (never mixed into 2025 history).
"""

from __future__ import annotations

import csv
import hashlib
import json
import logging
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import pandas as pd

from .config import (
    CANONICAL_TRANSACTION_COLUMNS,
    STATUS_VALIDATED,
    STATUS_VERIFIED,
    VALID_CATEGORIES,
    VALID_CHANNELS,
    VALID_EVENT_TYPES,
    VALID_REGIONS,
    VALID_SEGMENTS,
    VALID_STATUSES,
    DataPathError,
    PipelineConfig,
)


class DataIntegrityError(Exception):
    """Base exception for critical data integrity failures requiring pipeline HALT."""


class HashMismatchError(DataIntegrityError):
    """Raised when an input file's SHA-256 or byte/row count mismatches manifest.json."""


class SchemaValidationError(DataIntegrityError):
    """Raised when required columns or schema_mapping.json definitions are invalid."""


class DuplicateConflictError(DataIntegrityError):
    """Raised when records share a normalized record_id with conflicting business content."""


class ReconciliationError(DataIntegrityError):
    """Raised when raw_rows != clean_rows + quarantine_rows + duplicate_rows."""


class JoinFanoutError(DataIntegrityError):
    """Raised when dimension PK is non-unique or integration changes row count."""


def compute_sha256(file_path: Path) -> str:
    """Compute SHA-256 hex digest of a file without modifying it."""
    digest = hashlib.sha256()
    with open(file_path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


class _LineTrackingFile:
    """File wrapper tracking the physical 1-based line number before each read line."""

    def __init__(self, fh: Any) -> None:
        self._fh = fh
        self.current_line_number: int = 0
        self.last_record_start_line: int = 0

    def __iter__(self) -> "_LineTrackingFile":
        return self

    def __next__(self) -> str:
        line = next(self._fh)
        self.current_line_number += 1
        return line


def read_csv_with_lineage(
    file_path: Path,
) -> Tuple[List[str], List[Tuple[int, int, Dict[str, str]]]]:
    """Read a UTF-8/UTF-8-BOM CSV file preserving exact logical & physical lineage.

    Returns:
        (fieldnames, records) where each record is
        ``(source_record_index, source_line_start, row_dict)``.
        ``source_record_index`` starts at 1 for the first data record after header.
        ``source_line_start`` is the exact 1-based physical line number where the
        record begins in the CSV file (handles embedded newlines inside quoted fields).
    """
    records: List[Tuple[int, int, Dict[str, str]]] = []
    with open(file_path, "r", encoding="utf-8-sig", newline="") as raw_fh:
        tracker = _LineTrackingFile(raw_fh)
        reader = csv.reader(tracker)
        try:
            header = next(reader)
        except StopIteration:
            return [], []

        record_idx = 0
        while True:
            # Physical start line of the next CSV record is current_line_number + 1
            start_line = tracker.current_line_number + 1
            try:
                values = next(reader)
            except StopIteration:
                break
            record_idx += 1
            row_dict: Dict[str, str] = {}
            for col_idx, col_name in enumerate(header):
                row_dict[col_name] = values[col_idx] if col_idx < len(values) else ""
            records.append((record_idx, start_line, row_dict))
    return header, records


def parse_date_strict(raw_value: Optional[str]) -> Tuple[Optional[date], str]:
    """Parse strictly YYYY-MM-DD or DD/MM/YYYY calendar-valid dates."""
    if raw_value is None:
        return None, "missing"
    text = raw_value.strip()
    if not text:
        return None, "empty"
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).date(), fmt
        except ValueError:
            continue
    return None, "invalid_date"


def parse_decimal_strict(raw_value: Optional[str]) -> Tuple[Optional[Decimal], str]:
    """Parse numeric text stripping thousand commas ',' while keeping '.' as decimal."""
    if raw_value is None:
        return None, "missing"
    text = raw_value.strip()
    if not text:
        return None, "empty"
    cleaned = text.replace(",", "")
    try:
        dec = Decimal(cleaned)
        if not dec.is_finite():
            return None, "non_finite"
        return dec, "ok"
    except InvalidOperation:
        return None, "invalid_number"


def parse_int_strict(raw_value: Optional[str]) -> Tuple[Optional[int], str]:
    """Parse an exact integer value (no fractional truncation)."""
    dec, status = parse_decimal_strict(raw_value)
    if status != "ok" or dec is None:
        return None, status
    if dec != dec.to_integral_value():
        return None, "non_integer"
    return int(dec), "ok"


def compute_data_version_hash(manifest_report: Dict[str, Any]) -> str:
    """Compute a deterministic composite hash representing the verified input dataset version."""
    pairs = sorted(
        (item["file"], item["actual_sha256"])
        for item in manifest_report.get("files", [])
        if item.get("actual_sha256")
    )
    payload = json.dumps(pairs, sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def verify_manifest_and_files(
    config: PipelineConfig,
    dq_logger: Optional[logging.Logger] = None,
    include_replay: bool = False,
) -> Dict[str, Any]:
    """Verify presence, SHA-256, byte size, and row counts against manifest.json."""
    manifest_path = config.resolve_source_file(config.manifest_filename, must_exist=True)
    with open(manifest_path, "r", encoding="utf-8-sig") as fh:
        manifest_entries = json.load(fh)

    required_files: Set[str] = set(config.raw_transaction_files) | set(config.reference_files.values())
    if include_replay:
        required_files.add(config.replay_batch_file)

    manifest_by_name = {entry["file"]: entry for entry in manifest_entries}
    results: List[Dict[str, Any]] = []
    errors: List[str] = []

    for filename in sorted(required_files):
        file_path = config.resolve_source_file(filename, must_exist=True)
        actual_bytes = file_path.stat().st_size
        actual_sha = compute_sha256(file_path)
        header, rows = read_csv_with_lineage(file_path)
        actual_rows = len(rows)

        entry = manifest_by_name.get(filename)
        if entry is not None:
            sha_ok = actual_sha == entry["sha256"]
            bytes_ok = actual_bytes == entry["bytes"]
            rows_ok = actual_rows == entry["rows"]
            if not sha_ok:
                errors.append(
                    f"SHA-256 mismatch for '{filename}': expected={entry['sha256']}, actual={actual_sha}"
                )
            if not bytes_ok:
                errors.append(
                    f"Byte size mismatch for '{filename}': expected={entry['bytes']}, actual={actual_bytes}"
                )
            if not rows_ok:
                errors.append(
                    f"Row count mismatch for '{filename}': expected={entry['rows']}, actual={actual_rows}"
                )
        else:
            sha_ok = bytes_ok = rows_ok = True

        results.append(
            {
                "file": filename,
                "path": str(file_path),
                "expected_bytes": entry["bytes"] if entry else None,
                "actual_bytes": actual_bytes,
                "bytes_match": bytes_ok,
                "expected_rows": entry["rows"] if entry else None,
                "actual_rows": actual_rows,
                "rows_match": rows_ok,
                "expected_sha256": entry["sha256"] if entry else None,
                "actual_sha256": actual_sha,
                "sha256_match": sha_ok,
                "columns": header,
            }
        )

    # Also verify schema_mapping.json and data dictionary exist (read-only)
    schema_path = config.resolve_source_file(config.schema_mapping_filename, must_exist=True)
    dict_path = config.resolve_source_file(config.dictionary_filename, must_exist=True)

    if errors:
        msg = "Manifest integrity verification failed:\n- " + "\n- ".join(errors)
        if dq_logger:
            dq_logger.error(msg)
        raise HashMismatchError(msg)

    report = {
        "status": STATUS_VERIFIED,
        "data_dir": str(config.data_dir),
        "manifest_path": str(manifest_path),
        "schema_mapping_path": str(schema_path),
        "dictionary_path": str(dict_path),
        "files": results,
    }
    report["data_version"] = compute_data_version_hash(report)

    if dq_logger:
        dq_logger.info(
            "Manifest verification %s for %d files (data_version=%s)",
            STATUS_VERIFIED,
            len(results),
            report["data_version"][:12],
        )
    return report


def load_schema_mapping(config: PipelineConfig) -> Dict[str, Dict[str, str]]:
    """Load and validate schema_mapping.json."""
    mapping_path = config.resolve_source_file(config.schema_mapping_filename, must_exist=True)
    with open(mapping_path, "r", encoding="utf-8-sig") as fh:
        mapping = json.load(fh)
    if not isinstance(mapping, dict):
        raise SchemaValidationError("schema_mapping.json must be a JSON object mapping filenames to column dicts.")
    return mapping


def validate_transaction_schemas(
    config: PipelineConfig,
    schema_mapping: Dict[str, Dict[str, str]],
    transaction_files: List[str],
) -> Dict[str, Dict[str, Any]]:
    """Validate that every transaction file contains all 12 required mapped columns."""
    schema_report: Dict[str, Dict[str, Any]] = {}
    required_canonical = set(CANONICAL_TRANSACTION_COLUMNS)

    for filename in transaction_files:
        file_path = config.resolve_source_file(filename, must_exist=True)
        header, _ = read_csv_with_lineage(file_path)
        if filename in schema_mapping:
            col_map = schema_mapping[filename]
        elif filename == config.replay_batch_file:
            col_map = {col: col for col in CANONICAL_TRANSACTION_COLUMNS}
        else:
            raise SchemaValidationError(
                f"No schema mapping entry found for transaction file '{filename}' in {config.schema_mapping_filename}."
            )

        missing_source_cols = [src for src in col_map.keys() if src not in header]
        mapped_targets = {col_map[c] for c in header if c in col_map}
        missing_canonical = sorted(required_canonical - mapped_targets)

        if missing_source_cols or missing_canonical:
            raise SchemaValidationError(
                f"Schema validation failed for '{filename}': "
                f"missing_source_columns={missing_source_cols}, missing_canonical_columns={missing_canonical}."
            )

        schema_report[filename] = {
            "actual_columns": header,
            "mapped_canonical_columns": sorted(mapped_targets),
            "valid": True,
        }
    return schema_report


def _load_reference_sets(
    config: PipelineConfig,
) -> Tuple[Dict[str, List[Dict[str, str]]], Dict[str, Set[str]]]:
    """Load dimension & supplemental reference tables (read-only) and verify PK uniqueness."""
    tables: Dict[str, List[Dict[str, str]]] = {}
    pk_sets: Dict[str, Set[str]] = {}

    dim_specs = {
        "units": ("store_id", ["store_id", "unit_name", "region"]),
        "items": ("product_id", ["product_id", "item_name", "category", "standard_price", "sla_days"]),
        "parties": ("customer_id", ["customer_id", "segment"]),
    }

    for key, (pk_col, expected_cols) in dim_specs.items():
        filename = config.reference_files[key]
        path = config.resolve_source_file(filename, must_exist=True)
        header, rows = read_csv_with_lineage(path)
        missing_cols = [c for c in expected_cols if c not in header]
        if missing_cols:
            raise SchemaValidationError(
                f"Reference table '{filename}' missing required columns: {missing_cols}"
            )
        seen_pks: Set[str] = set()
        cleaned_rows: List[Dict[str, str]] = []
        for _, _, row in rows:
            pk_val = (row.get(pk_col) or "").strip().upper()
            if not pk_val:
                raise DataIntegrityError(f"Empty primary key '{pk_col}' in reference table '{filename}'.")
            if pk_val in seen_pks:
                raise JoinFanoutError(
                    f"Duplicate primary key '{pk_col}={pk_val}' in reference table '{filename}'."
                )
            seen_pks.add(pk_val)
            norm_row = dict(row)
            norm_row[pk_col] = pk_val
            cleaned_rows.append(norm_row)
        tables[key] = cleaned_rows
        pk_sets[key] = seen_pks

    # Validate events.csv columns
    events_path = config.resolve_source_file(config.reference_files["events"], must_exist=True)
    e_header, e_rows = read_csv_with_lineage(events_path)
    req_event_cols = ["event_id", "record_id", "event_type", "event_date", "event_score"]
    missing_e = [c for c in req_event_cols if c not in e_header]
    if missing_e:
        raise SchemaValidationError(f"Reference table 'events.csv' missing required columns: {missing_e}")
    tables["events"] = [row for _, _, row in e_rows]

    return tables, pk_sets


def _normalize_and_assess_record(
    raw_row: Dict[str, str],
    col_map: Dict[str, str],
    pk_sets: Dict[str, Set[str]],
    min_date: date,
    max_date: date,
) -> Tuple[Dict[str, Any], Tuple[str, ...], List[str], Dict[str, bool]]:
    """Normalize a raw mapped row and evaluate ALL validation rules (multi-error aware)."""
    mapped = {canon: (raw_row.get(src) if raw_row.get(src) is not None else "") for src, canon in col_map.items()}
    reasons: List[str] = []
    norm_flags: Dict[str, bool] = {
        "store_id_normalized": False,
        "status_normalized": False,
        "ddmmyyyy_date": False,
        "comma_unit_price": False,
        "comma_unit_cost": False,
    }

    # String IDs & categorical fields
    rec_id_raw = mapped["record_id"]
    rec_id = rec_id_raw.strip().upper()
    if not rec_id:
        reasons.append("MISSING_RECORD_ID")

    store_raw = mapped["store_id"]
    store_id = store_raw.strip().upper()
    if store_raw.strip() and store_raw != store_id:
        norm_flags["store_id_normalized"] = True
    if not store_id:
        reasons.append("MISSING_STORE_ID")
    elif store_id not in pk_sets["units"]:
        reasons.append(f"INVALID_STORE_FK:{store_id}")

    prod_raw = mapped["product_id"]
    product_id = prod_raw.strip().upper()
    if not product_id:
        reasons.append("MISSING_PRODUCT_ID")
    elif product_id not in pk_sets["items"]:
        reasons.append(f"INVALID_PRODUCT_FK:{product_id}")

    cust_raw = mapped["customer_id"]
    customer_id = cust_raw.strip().upper()
    if not customer_id:
        reasons.append("MISSING_CUSTOMER_ID")
    elif customer_id not in pk_sets["parties"]:
        reasons.append(f"INVALID_CUSTOMER_FK:{customer_id}")

    channel_raw = mapped["channel"]
    channel = channel_raw.strip().upper()
    if not channel:
        reasons.append("MISSING_CHANNEL")
    elif channel not in VALID_CHANNELS:
        reasons.append(f"INVALID_CHANNEL:{channel}")

    status_raw = mapped["status"]
    status = status_raw.strip().upper()
    if status_raw.strip() and status_raw != status:
        norm_flags["status_normalized"] = True
    if not status:
        reasons.append("MISSING_STATUS")
    elif status not in VALID_STATUSES:
        reasons.append(f"INVALID_STATUS:{status}")

    # Date
    dt, dt_status = parse_date_strict(mapped["record_date"])
    if dt_status == "%d/%m/%Y":
        norm_flags["ddmmyyyy_date"] = True
    if dt is None:
        reasons.append("MISSING_RECORD_DATE" if dt_status in {"missing", "empty"} else "INVALID_RECORD_DATE")
        iso_date = mapped["record_date"].strip()
    else:
        iso_date = dt.isoformat()
        if not (min_date <= dt <= max_date):
            reasons.append(f"OUT_OF_RANGE_DATE:{iso_date}")

    # Quantity (integer > 0; never interpret <= 0 as RETURNED)
    qty, qty_st = parse_int_strict(mapped["quantity"])
    if qty_st != "ok" or qty is None:
        reasons.append("MISSING_QUANTITY" if qty_st in {"missing", "empty"} else f"INVALID_QUANTITY_TYPE:{qty_st}")
    elif qty <= 0:
        reasons.append(f"NON_POSITIVE_QUANTITY:{qty}")

    # Unit price (>= 0; strip thousand commas, never turn 'not_available' into 0)
    if "," in mapped["unit_price"]:
        norm_flags["comma_unit_price"] = True
    u_price, up_st = parse_decimal_strict(mapped["unit_price"])
    if up_st != "ok" or u_price is None:
        reasons.append("MISSING_UNIT_PRICE" if up_st in {"missing", "empty"} else f"INVALID_UNIT_PRICE:{mapped['unit_price'].strip()}")
    elif u_price < 0:
        reasons.append(f"NEGATIVE_UNIT_PRICE:{u_price}")

    # Unit cost (>= 0)
    if "," in mapped["unit_cost"]:
        norm_flags["comma_unit_cost"] = True
    u_cost, uc_st = parse_decimal_strict(mapped["unit_cost"])
    if uc_st != "ok" or u_cost is None:
        reasons.append("MISSING_UNIT_COST" if uc_st in {"missing", "empty"} else f"INVALID_UNIT_COST:{mapped['unit_cost'].strip()}")
    elif u_cost < 0:
        reasons.append(f"NEGATIVE_UNIT_COST:{u_cost}")

    # Discount rate in [0, 1]
    d_rate, dr_st = parse_decimal_strict(mapped["discount_rate"])
    if dr_st != "ok" or d_rate is None:
        reasons.append("MISSING_DISCOUNT_RATE" if dr_st in {"missing", "empty"} else f"INVALID_DISCOUNT_RATE:{mapped['discount_rate'].strip()}")
    elif not (Decimal("0") <= d_rate <= Decimal("1")):
        reasons.append(f"OUT_OF_RANGE_DISCOUNT_RATE:{d_rate}")

    # Shelf days remaining (integer >= 0)
    shelf, sh_st = parse_int_strict(mapped["shelf_days_remaining"])
    if sh_st != "ok" or shelf is None:
        reasons.append("MISSING_SHELF_DAYS" if sh_st in {"missing", "empty"} else f"INVALID_SHELF_DAYS_TYPE:{sh_st}")
    elif shelf < 0:
        reasons.append(f"NEGATIVE_SHELF_DAYS:{shelf}")

    # Business content fingerprint for exact vs conflicting duplicate detection
    biz_fingerprint = (
        iso_date,
        store_id,
        product_id,
        customer_id,
        channel,
        str(qty) if qty is not None else mapped["quantity"].strip(),
        str(u_price.normalize()) if u_price is not None else mapped["unit_price"].strip(),
        str(u_cost.normalize()) if u_cost is not None else mapped["unit_cost"].strip(),
        str(d_rate.normalize()) if d_rate is not None else mapped["discount_rate"].strip(),
        status,
        str(shelf) if shelf is not None else mapped["shelf_days_remaining"].strip(),
    )

    normalized_record: Dict[str, Any] = {
        "record_id": rec_id,
        "record_date": iso_date,
        "store_id": store_id,
        "product_id": product_id,
        "customer_id": customer_id,
        "channel": channel,
        "quantity": qty if qty is not None else mapped["quantity"].strip(),
        "unit_price": format(u_price, "f") if u_price is not None else mapped["unit_price"].strip(),
        "unit_cost": format(u_cost, "f") if u_cost is not None else mapped["unit_cost"].strip(),
        "discount_rate": format(d_rate, "f") if d_rate is not None else mapped["discount_rate"].strip(),
        "status": status,
        "shelf_days_remaining": shelf if shelf is not None else mapped["shelf_days_remaining"].strip(),
    }
    return normalized_record, biz_fingerprint, reasons, norm_flags


def run_profiling(
    config: PipelineConfig,
    run_id: str,
    dq_logger: Optional[logging.Logger] = None,
) -> Dict[str, Any]:
    """Execute Stage 1 & 2 (Ingestion verification + Data Profiling) without altering data.

    Generates ``data/processed/profiling_report.json`` and ``reports/profiling_report.md``
    for human inspection and approval at CP1.
    """
    config.ensure_output_dirs()
    manifest_report = verify_manifest_and_files(config, dq_logger=dq_logger, include_replay=False)
    schema_mapping = load_schema_mapping(config)
    schema_report = validate_transaction_schemas(config, schema_mapping, config.raw_transaction_files)
    ref_tables, pk_sets = _load_reference_sets(config)

    min_dt = date.fromisoformat(config.historical_start_date)
    max_dt = date.fromisoformat(config.historical_end_date)

    per_file_profile: Dict[str, Any] = {}
    all_fingerprints_by_id: Dict[str, List[Tuple[str, int, Tuple[str, ...]]]] = defaultdict(list)
    total_raw_rows = 0
    reason_counter: Counter[str] = Counter()
    multi_error_count = 0
    rows_with_any_error = 0

    for filename in config.raw_transaction_files:
        file_path = config.resolve_source_file(filename, must_exist=True)
        header, rows = read_csv_with_lineage(file_path)
        col_map = schema_mapping[filename]
        total_raw_rows += len(rows)

        missing_by_col: Counter[str] = Counter()
        norm_counts: Counter[str] = Counter()
        file_reasons: Counter[str] = Counter()
        file_error_rows = 0
        file_multi_error_rows = 0

        for rec_idx, _, raw_row in rows:
            for src_col, canon_col in col_map.items():
                if (raw_row.get(src_col) or "").strip() == "":
                    missing_by_col[canon_col] += 1

            norm_rec, fp, reasons, nflags = _normalize_and_assess_record(
                raw_row, col_map, pk_sets, min_dt, max_dt
            )
            for k, v in nflags.items():
                if v:
                    norm_counts[k] += 1
            if reasons:
                file_error_rows += 1
                rows_with_any_error += 1
                if len(reasons) > 1:
                    file_multi_error_rows += 1
                    multi_error_count += 1
                for r in reasons:
                    code = r.split(":")[0]
                    file_reasons[code] += 1
                    reason_counter[code] += 1
            all_fingerprints_by_id[norm_rec["record_id"]].append((filename, rec_idx, fp))

        # Infer per-column data types directly from real raw rows (never hardcoded)
        sample_rows = [raw_row for _, _, raw_row in rows[:500]]
        col_dtypes: Dict[str, str] = {}
        for src_col in header:
            vals = [(r.get(src_col) or "").strip() for r in sample_rows if (r.get(src_col) or "").strip() != ""]
            if not vals:
                col_dtypes[src_col] = "empty/unknown"
            elif all(parse_int_strict(v)[1] == "ok" for v in vals[:100]):
                col_dtypes[src_col] = "integer"
            elif all(parse_decimal_strict(v)[1] == "ok" for v in vals[:100]):
                col_dtypes[src_col] = "decimal"
            elif all(parse_date_strict(v)[1] == "ok" for v in vals[:100]):
                col_dtypes[src_col] = "date"
            else:
                col_dtypes[src_col] = "string"

        per_file_profile[filename] = {
            "row_count": len(rows),
            "column_count": len(header),
            "columns": header,
            "column_dtypes": col_dtypes,
            "missing_by_canonical_column": dict(missing_by_col),
            "normalization_needed": dict(norm_counts),
            "rows_with_validation_errors": file_error_rows,
            "rows_with_multiple_errors": file_multi_error_rows,
            "error_code_counts": dict(file_reasons),
        }

    # Duplicate summary across 2025 raw transactions
    exact_dup_groups = 0
    exact_dup_extra_rows = 0
    conflicting_dup_groups = 0
    empty_id_rows = len(all_fingerprints_by_id.get("", []))

    for rid, entries in all_fingerprints_by_id.items():
        if rid == "" or len(entries) <= 1:
            continue
        distinct_fps = {e[2] for e in entries}
        if len(distinct_fps) == 1:
            exact_dup_groups += 1
            exact_dup_extra_rows += len(entries) - 1
        else:
            conflicting_dup_groups += 1

    # Reference tables profiling summary
    ref_summary: Dict[str, Any] = {}
    for key in ("units", "items", "parties", "events"):
        ref_summary[config.reference_files[key]] = {
            "row_count": len(ref_tables[key]),
            "columns": list(ref_tables[key][0].keys()) if ref_tables[key] else [],
            "unique_pk_verified": True if key != "events" else len({r["event_id"].strip().upper() for r in ref_tables["events"]}) == len(ref_tables["events"]),
        }
    for key in ("targets", "context"):
        p = config.resolve_source_file(config.reference_files[key], must_exist=True)
        h, rws = read_csv_with_lineage(p)
        ref_summary[config.reference_files[key]] = {
            "row_count": len(rws),
            "columns": h,
            "unique_pk_verified": len({(r["month"].strip(), r["store_id"].strip().upper()) for _, _, r in rws}) == len(rws),
        }

    profiling_report: Dict[str, Any] = {
        "run_id": run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "integrity_status": STATUS_VERIFIED,
        "data_version": manifest_report["data_version"],
        "data_dir": str(config.data_dir),
        "manifest_verification": manifest_report,
        "schema_validation": schema_report,
        "historical_2025_summary": {
            "total_raw_rows": total_raw_rows,
            "distinct_non_empty_record_ids": len([k for k in all_fingerprints_by_id if k != ""]),
            "empty_record_id_rows": empty_id_rows,
            "exact_duplicate_groups": exact_dup_groups,
            "exact_duplicate_extra_rows": exact_dup_extra_rows,
            "conflicting_duplicate_groups": conflicting_dup_groups,
            "raw_rows_with_validation_errors": rows_with_any_error,
            "raw_rows_with_multiple_errors": multi_error_count,
            "error_code_counts": dict(reason_counter),
        },
        "per_file_profile": per_file_profile,
        "reference_tables_summary": ref_summary,
        "replay_batch_note": (
            f"'{config.replay_batch_file}' is strictly excluded from 2025 historical profiling and analytics."
        ),
    }

    json_out = config.processed_dir / "profiling_report.json"
    with open(json_out, "w", encoding="utf-8") as fh:
        json.dump(profiling_report, fh, ensure_ascii=False, indent=2)

    md_out = config.reports_dir / "profiling_report.md"
    _write_profiling_markdown(profiling_report, md_out)

    if dq_logger:
        dq_logger.info(
            "Data Profiling completed (run_id=%s, total_raw_rows=%d, exact_dups=%d, conflicts=%d)",
            run_id,
            total_raw_rows,
            exact_dup_extra_rows,
            conflicting_dup_groups,
        )
    return profiling_report


def _write_profiling_markdown(report: Dict[str, Any], out_path: Path) -> None:
    """Render profiling_report.json into a clean Markdown report for CP1 review."""
    hist = report["historical_2025_summary"]
    lines = [
        "# BÁO CÁO KHẢO SÁT DỮ LIỆU (ĐIỂM KIỂM DUYỆT CP1)",
        "",
        f"- **Mã phiên:** `{report['run_id']}`",
        f"- **Thời điểm tạo:** `{report['generated_at']}`",
        f"- **Trạng thái toàn vẹn tệp:** `{report['integrity_status']}`",
        f"- **Mã phiên bản dữ liệu (SHA-256):** `{report['data_version']}`",
        f"- **Thư mục nguồn dữ liệu (chỉ đọc):** `{report['data_dir']}`",
        "",
        "## 1. Tổng quan dữ liệu giao dịch lịch sử 2025",
        "",
        "| Chỉ tiêu Khảo sát dữ liệu | Giá trị |",
        "|---|---:|",
        f"| Tổng số dòng thô (`source_A.csv` + `source_B.csv`) | {hist['total_raw_rows']:,} |",
        f"| Số `record_id` duy nhất (khác rỗng) | {hist['distinct_non_empty_record_ids']:,} |",
        f"| Số dòng thiếu `record_id` | {hist['empty_record_id_rows']:,} |",
        f"| Nhóm bản ghi trùng lặp tương đương | {hist['exact_duplicate_groups']:,} |",
        f"| Số bản ghi trùng lặp dư (`duplicates.csv` dự kiến) | {hist['exact_duplicate_extra_rows']:,} |",
        f"| Nhóm bản ghi trùng lặp xung đột nội dung | {hist['conflicting_duplicate_groups']:,} |",
        f"| Dòng thô có ít nhất 1 lỗi hợp lệ | {hist['raw_rows_with_validation_errors']:,} |",
        f"| Dòng thô có nhiều lỗi cùng lúc | {hist['raw_rows_with_multiple_errors']:,} |",
        "",
        "## 2. Chi tiết từng tệp giao dịch",
        "",
    ]

    for fname, prof in report["per_file_profile"].items():
        lines.append(f"### `{fname}` ({prof['row_count']:,} dòng)")
        lines.append(f"- **Số cột:** {len(prof['columns'])} (`{', '.join(prof['columns'])}`)")
        lines.append(f"- **Giá trị thiếu theo cột chuẩn:** `{prof['missing_by_canonical_column'] or 'Không có'}`")
        lines.append(f"- **Cần chuẩn hóa (hợp lệ sau chuẩn hóa):** `{prof['normalization_needed'] or 'Không có'}`")
        lines.append(f"- **Số dòng có lỗi kiểm tra hợp lệ:** {prof['rows_with_validation_errors']:,} (nhiều lỗi cùng lúc: {prof['rows_with_multiple_errors']:,})")
        lines.append(f"- **Phân bổ mã lỗi:** `{prof['error_code_counts'] or 'Không có'}`")
        lines.append("")

    lines.extend(
        [
            "## 3. Tóm tắt bảng tham chiếu & bổ sung",
            "",
            "| Tệp | Số dòng | Khóa chính duy nhất | Các cột |",
            "|---|---:|---|---|",
        ]
    )
    for fname, info in report["reference_tables_summary"].items():
        lines.append(
            f"| `{fname}` | {info['row_count']:,} | {'Đạt' if info['unique_pk_verified'] else 'LỖI'} | `{', '.join(info['columns'])}` |"
        )

    lines.extend(
        [
            "",
            "## 4. Ghi chú cô lập dữ liệu kiểm thử",
            "",
            "- Tệp `replay_batch.csv` được cô lập hoàn toàn khỏi giai đoạn Khảo sát dữ liệu và phân tích lịch sử năm 2025.",
            "- **Trạng thái điểm kiểm duyệt tại thời điểm tạo báo cáo (Snapshot):** `CP1 = PENDING` (Đang chờ phê duyệt trước khi chạy Làm sạch dữ liệu chính thức; *trạng thái điểm kiểm duyệt hiện hành luôn được đồng bộ trực tiếp từ `HITLController` / `hitl_state.json`*). ",
            "",
        ]
    )
    out_path.write_text("\n".join(lines), encoding="utf-8")


def _flag_outliers_iqr(clean_rows: List[Dict[str, Any]]) -> int:
    """Flag statistical outliers on COMPLETED quantity/gross revenue without deleting any record."""
    if not clean_rows:
        return 0
    qtys = sorted(int(r["quantity"]) for r in clean_rows)
    n = len(qtys)
    q1 = qtys[int(0.25 * (n - 1))]
    q3 = qtys[int(0.75 * (n - 1))]
    iqr = q3 - q1
    upper_qty = q3 + 1.5 * iqr

    prices = sorted(Decimal(r["unit_price"]) for r in clean_rows)
    pq1 = prices[int(0.25 * (n - 1))]
    pq3 = prices[int(0.75 * (n - 1))]
    upper_price = pq3 + Decimal("1.5") * (pq3 - pq1)

    flagged_count = 0
    for row in clean_rows:
        reasons: List[str] = []
        if int(row["quantity"]) > upper_qty:
            reasons.append(f"HIGH_QUANTITY_GT_{upper_qty:.2f}")
        if Decimal(row["unit_price"]) > upper_price:
            reasons.append(f"HIGH_UNIT_PRICE_GT_{upper_price:.2f}")
        row["is_outlier_flagged"] = bool(reasons)
        row["outlier_reason"] = "; ".join(reasons)
        if reasons:
            flagged_count += 1
    return flagged_count


def run_cleaning(
    config: PipelineConfig,
    run_id: str,
    dq_logger: Optional[logging.Logger] = None,
    transaction_files: Optional[List[str]] = None,
    min_date_override: Optional[str] = None,
    max_date_override: Optional[str] = None,
    output_dir_override: Optional[Path] = None,
) -> Dict[str, Any]:
    """Execute Stage 3 & 4 (Cleaning, Deduplication, Quarantine, Outlier Flagging, Reconciliation)."""
    config.ensure_output_dirs()
    out_dir = output_dir_override or config.processed_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    tx_files = transaction_files or config.raw_transaction_files
    schema_mapping = load_schema_mapping(config)
    validate_transaction_schemas(config, schema_mapping, tx_files)
    _, pk_sets = _load_reference_sets(config)

    min_dt = date.fromisoformat(min_date_override or config.historical_start_date)
    max_dt = date.fromisoformat(max_date_override or config.historical_end_date)
    proc_ts = datetime.now(timezone.utc).isoformat()

    # Load all raw rows with exact lineage & deterministic source priority
    raw_entries: List[Dict[str, Any]] = []
    for src_priority, filename in enumerate(tx_files):
        file_path = config.resolve_source_file(filename, must_exist=True)
        _, rows = read_csv_with_lineage(file_path)
        col_map = schema_mapping.get(filename) or {c: c for c in CANONICAL_TRANSACTION_COLUMNS}

        for rec_idx, line_start, raw_row in rows:
            norm_rec, fp, reasons, _ = _normalize_and_assess_record(
                raw_row, col_map, pk_sets, min_dt, max_dt
            )
            raw_entries.append(
                {
                    "entry_uid": len(raw_entries) + 1,
                    "src_priority": src_priority,
                    "source_file": filename,
                    "source_record_index": rec_idx,
                    "source_line_start": line_start,
                    "record_id": norm_rec["record_id"],
                    "normalized": norm_rec,
                    "fingerprint": fp,
                    "reasons": reasons,
                }
            )

    raw_rows_count = len(raw_entries)

    # Group by normalized record_id; records with empty record_id cannot deduplicate and go directly to quarantine
    grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    empty_id_entries: List[Dict[str, Any]] = []
    for entry in raw_entries:
        if entry["record_id"] == "":
            empty_id_entries.append(entry)
        else:
            grouped[entry["record_id"]].append(entry)

    clean_records: List[Dict[str, Any]] = []
    quarantine_records: List[Dict[str, Any]] = []
    duplicate_records: List[Dict[str, Any]] = []
    conflict_groups: List[Dict[str, Any]] = []

    # Process empty record_id entries straight into quarantine
    seen_clean_uids: Set[int] = set()
    seen_quar_uids: Set[int] = set()
    seen_dup_uids: Set[int] = set()
    dup_groups_valid_canonical = 0
    dup_groups_invalid_canonical = 0
    dup_extra_rows_with_errors = 0
    raw_rows_with_errors_before_dedup = sum(1 for e in raw_entries if e["reasons"])

    for entry in empty_id_entries:
        q_row = dict(entry["normalized"])
        q_row.update(
            {
                "source_file": entry["source_file"],
                "source_record_index": entry["source_record_index"],
                "source_line_start": entry["source_line_start"],
                "processing_timestamp": proc_ts,
                "processing_run_id": run_id,
                "reason": "; ".join(entry["reasons"]),
                "error_count": len(entry["reasons"]),
            }
        )
        quarantine_records.append(q_row)
        seen_quar_uids.add(entry["entry_uid"])

    # Process each non-empty record_id group deterministically
    for rid in sorted(grouped.keys()):
        group = sorted(
            grouped[rid],
            key=lambda x: (x["src_priority"], x["source_record_index"]),
        )
        distinct_fps = {item["fingerprint"] for item in group}
        if len(distinct_fps) > 1:
            conflict_groups.append(
                {
                    "record_id": rid,
                    "occurrences": [
                        {
                            "source_file": item["source_file"],
                            "source_record_index": item["source_record_index"],
                            "source_line_start": item["source_line_start"],
                            "normalized": item["normalized"],
                        }
                        for item in group
                    ],
                }
            )
            continue

        canonical = group[0]
        extras = group[1:]

        if extras:
            if canonical["reasons"]:
                dup_groups_invalid_canonical += 1
            else:
                dup_groups_valid_canonical += 1

        # Record extra copies in duplicates.csv ONLY (never re-enter clean or quarantine)
        for dup in extras:
            if dup["reasons"]:
                dup_extra_rows_with_errors += 1
            d_row = dict(dup["normalized"])
            d_row.update(
                {
                    "source_file": dup["source_file"],
                    "source_record_index": dup["source_record_index"],
                    "source_line_start": dup["source_line_start"],
                    "processing_timestamp": proc_ts,
                    "processing_run_id": run_id,
                    "reason": (
                        f"EXACT_DUPLICATE_OF:{canonical['source_file']}#rec{canonical['source_record_index']}"
                        + ("|CANONICAL_QUARANTINED" if canonical["reasons"] else "|CANONICAL_CLEAN")
                    ),
                }
            )
            duplicate_records.append(d_row)
            seen_dup_uids.add(dup["entry_uid"])

        # Evaluate canonical record: if it has ANY error, it goes to quarantine.csv (counted once)
        if canonical["reasons"]:
            q_row = dict(canonical["normalized"])
            q_row.update(
                {
                    "source_file": canonical["source_file"],
                    "source_record_index": canonical["source_record_index"],
                    "source_line_start": canonical["source_line_start"],
                    "processing_timestamp": proc_ts,
                    "processing_run_id": run_id,
                    "reason": "; ".join(canonical["reasons"]),
                    "error_count": len(canonical["reasons"]),
                }
            )
            quarantine_records.append(q_row)
            seen_quar_uids.add(canonical["entry_uid"])
        else:
            c_row = dict(canonical["normalized"])
            c_row.update(
                {
                    "source_file": canonical["source_file"],
                    "source_record_index": canonical["source_record_index"],
                    "source_line_start": canonical["source_line_start"],
                    "processing_timestamp": proc_ts,
                    "processing_run_id": run_id,
                }
            )
            clean_records.append(c_row)
            seen_clean_uids.add(canonical["entry_uid"])

    # HALT immediately if any conflicting duplicate groups were found (Rule 2)
    if conflict_groups:
        conflict_path = out_dir / "duplicate_conflicts.json"
        with open(conflict_path, "w", encoding="utf-8") as fh:
            json.dump(conflict_groups, fh, ensure_ascii=False, indent=2)
        msg = (
            f"Detected {len(conflict_groups)} conflicting record_id group(s) with differing business content. "
            f"Pipeline HALTED for human inspection. Details saved to '{conflict_path}'."
        )
        if dq_logger:
            dq_logger.error(msg)
        raise DuplicateConflictError(msg)

    # Flag outliers on clean_records without deleting any record (Rule 4)
    outlier_flagged_count = _flag_outliers_iqr(clean_records)

    # Strict reconciliation invariant (Rule 5)
    clean_count = len(clean_records)
    quarantine_count = len(quarantine_records)
    duplicate_count = len(duplicate_records)
    reconciliation_ok = raw_rows_count == (clean_count + quarantine_count + duplicate_count)

    # Verify every input row UID appears in exactly one partition
    partition_disjoint = (
        len(seen_clean_uids & seen_quar_uids) == 0
        and len(seen_clean_uids & seen_dup_uids) == 0
        and len(seen_quar_uids & seen_dup_uids) == 0
        and (len(seen_clean_uids) + len(seen_quar_uids) + len(seen_dup_uids)) == raw_rows_count
    )

    if not (reconciliation_ok and partition_disjoint):
        msg = (
            f"Reconciliation failed: raw_rows={raw_rows_count}, "
            f"clean={clean_count}, quarantine={quarantine_count}, duplicates={duplicate_count}, "
            f"partition_disjoint={partition_disjoint}"
        )
        if dq_logger:
            dq_logger.error(msg)
        raise ReconciliationError(msg)

    # Persist outputs
    clean_cols = CANONICAL_TRANSACTION_COLUMNS + [
        "source_file",
        "source_record_index",
        "source_line_start",
        "processing_timestamp",
        "processing_run_id",
        "is_outlier_flagged",
        "outlier_reason",
    ]
    quarantine_cols = CANONICAL_TRANSACTION_COLUMNS + [
        "source_file",
        "source_record_index",
        "source_line_start",
        "processing_timestamp",
        "processing_run_id",
        "reason",
        "error_count",
    ]
    duplicate_cols = CANONICAL_TRANSACTION_COLUMNS + [
        "source_file",
        "source_record_index",
        "source_line_start",
        "processing_timestamp",
        "processing_run_id",
        "reason",
    ]

    _write_csv(out_dir / "clean.csv", clean_cols, clean_records)
    _write_csv(out_dir / "quarantine.csv", quarantine_cols, quarantine_records)
    _write_csv(out_dir / "duplicates.csv", duplicate_cols, duplicate_records)

    multi_error_quarantine = sum(1 for r in quarantine_records if int(r["error_count"]) > 1)
    quarantine_reason_breakdown: Counter[str] = Counter()
    for r in quarantine_records:
        for token in str(r["reason"]).split("; "):
            quarantine_reason_breakdown[token.split(":")[0]] += 1

    status_dist = Counter(r["status"] for r in clean_records)

    audit: Dict[str, Any] = {
        "run_id": run_id,
        "generated_at": proc_ts,
        "validation_status": STATUS_VALIDATED,
        "raw_rows": raw_rows_count,
        "unique_record_ids": len(grouped),
        "clean_rows": clean_count,
        "quarantine_rows": quarantine_count,
        "duplicate_rows": duplicate_count,
        "multi_error_quarantine_rows": multi_error_quarantine,
        "conflicting_duplicate_groups": len(conflict_groups),
        "duplicate_error_overlap": {
            "duplicate_groups_total": dup_groups_valid_canonical + dup_groups_invalid_canonical,
            "duplicate_groups_with_valid_canonical": dup_groups_valid_canonical,
            "duplicate_groups_with_invalid_canonical": dup_groups_invalid_canonical,
            "duplicate_extra_rows_that_also_had_errors": dup_extra_rows_with_errors,
            "raw_rows_with_errors_before_dedup": raw_rows_with_errors_before_dedup,
            "error_accounting_matches": raw_rows_with_errors_before_dedup == (quarantine_count + dup_extra_rows_with_errors),
        },
        "outlier_flagged_rows_preserved": outlier_flagged_count,
        "clean_status_distribution": dict(status_dist),
        "quarantine_error_occurrences_by_code": dict(quarantine_reason_breakdown),
        "reconciliation_formula": "raw_rows == clean_rows + quarantine_rows + duplicate_rows",
        "reconciliation_passed": True,
        "partition_disjoint_passed": True,
    }
    with open(out_dir / "reconciliation_audit.json", "w", encoding="utf-8") as fh:
        json.dump(audit, fh, ensure_ascii=False, indent=2)

    if output_dir_override is None:
        _write_data_validation_markdown(audit, config.reports_dir / "data_validation_report.md")

    if dq_logger:
        dq_logger.info(
            "Data Cleaning %s: raw=%d, clean=%d, quarantine=%d (multi_error=%d), duplicates=%d (overlap_with_errors=%d), outliers_flagged=%d",
            STATUS_VALIDATED,
            raw_rows_count,
            clean_count,
            quarantine_count,
            multi_error_quarantine,
            duplicate_count,
            dup_extra_rows_with_errors,
            outlier_flagged_count,
        )
    return audit


def _write_data_validation_markdown(audit: Dict[str, Any], out_path: Path) -> None:
    """Write human-readable Data Validation & Reconciliation report for CP2 review."""
    ov = audit["duplicate_error_overlap"]
    valid_pct = (audit["clean_rows"] / audit["raw_rows"] * 100.0) if audit["raw_rows"] > 0 else 0.0
    lines = [
        "# BÁO CÁO KIỂM ĐỊNH DỮ LIỆU & ĐỐI SOÁT DỮ LIỆU SAU LÀM SẠCH (ĐIỂM KIỂM DUYỆT CP2)",
        "",
        f"- **Mã phiên:** `{audit['run_id']}`",
        f"- **Thời điểm tạo:** `{audit['generated_at']}`",
        f"- **Trạng thái kiểm định chất lượng dữ liệu:** `{audit['validation_status']}`",
        "",
        "## 1. Kết quả đối soát dữ liệu bắt buộc (`raw_rows = clean_rows + quarantine_rows + duplicate_rows`)",
        "",
        "| Phân loại | Số bản ghi | Tỷ lệ trên tổng thô | Tệp đầu ra |",
        "|---|---:|---:|---|",
        f"| Tổng dòng đầu vào (`raw_rows`) | **{audit['raw_rows']:,}** | 100.00% | `source_A.csv` + `source_B.csv` |",
        f"| Dữ liệu sạch (`clean_rows`) | **{audit['clean_rows']:,}** | {valid_pct:.2f}% | `data/processed/clean.csv` |",
        f"| Dữ liệu cách ly (`quarantine_rows`) | **{audit['quarantine_rows']:,}** | {audit['quarantine_rows'] / audit['raw_rows'] * 100.0 if audit['raw_rows'] else 0:.2f}% | `data/processed/quarantine.csv` |",
        f"| Bản ghi trùng lặp dư (`duplicate_rows`) | **{audit['duplicate_rows']:,}** | {audit['duplicate_rows'] / audit['raw_rows'] * 100.0 if audit['raw_rows'] else 0:.2f}% | `data/processed/duplicates.csv` |",
        "",
        f"- **Kiểm chứng công thức đối soát dữ liệu:** `{audit['raw_rows']:,} == {audit['clean_rows']:,} + {audit['quarantine_rows']:,} + {audit['duplicate_rows']:,}` → **{'ĐẠT' if audit['reconciliation_passed'] else 'LỖI'}**",
        f"- **Kiểm chứng phân hoạch rời nhau (mỗi dòng gốc xuất hiện đúng 1 lần):** **{'ĐẠT' if audit['partition_disjoint_passed'] else 'LỖI'}**",
        f"- **Số `record_id` duy nhất:** `{audit['unique_record_ids']:,}` | **Số nhóm trùng lặp xung đột:** `{audit['conflicting_duplicate_groups']:,}`",
        f"- **Số bản ghi dữ liệu cách ly có nhiều lỗi cùng lúc:** `{audit['multi_error_quarantine_rows']:,}` (mỗi bản ghi chỉ đếm đúng 1 lần)",
        "",
        "## 2. Xác minh giao nhau giữa Bản ghi trùng lặp và Dòng có lỗi dữ liệu",
        "",
        "| Chỉ tiêu kiểm toán giao nhau | Giá trị |",
        "|---|---:|",
        f"| Tổng số dòng thô có lỗi trước khi khử trùng lặp | {ov['raw_rows_with_errors_before_dedup']:,} |",
        f"| Tổng số nhóm bản ghi trùng lặp (`duplicate_groups_total`) | {ov['duplicate_groups_total']:,} |",
        f"| Nhóm trùng lặp có bản ghi chuẩn **hợp lệ** (bản chuẩn → `clean.csv`, bản dư → `duplicates.csv`) | {ov['duplicate_groups_with_valid_canonical']:,} |",
        f"| Nhóm trùng lặp có bản ghi chuẩn **không hợp lệ** (bản chuẩn → `quarantine.csv`, bản dư → `duplicates.csv`) | {ov['duplicate_groups_with_invalid_canonical']:,} |",
        f"| Số bản sao dư cũng mang lỗi dữ liệu (chỉ tính vào `duplicates.csv`, KHÔNG đếm lặp vào `quarantine.csv`) | {ov['duplicate_extra_rows_that_also_had_errors']:,} |",
        f"| Đối soát dữ liệu lỗi trước/sau khử trùng (`raw_errors == quarantine_rows + dup_extra_errors`) | **{'KHỚP 100%' if ov['error_accounting_matches'] else 'LỆCH'}** |",
        "",
        "## 3. Phân bổ mã lỗi trong Dữ liệu cách ly (`quarantine.csv`)",
        "",
        "| Mã lỗi | Số lượt ghi nhận |",
        "|---|---:|",
    ]
    for code, cnt in sorted(audit["quarantine_error_occurrences_by_code"].items()):
        lines.append(f"| `{code}` | {cnt:,} |")

    lines.extend(
        [
            "",
            "## 4. Phân bổ trạng thái & Giá trị ngoại lai trong Dữ liệu sạch (`clean.csv`)",
            f"- **Phân bổ trạng thái hợp lệ được bảo toàn:** `{audit['clean_status_distribution']}`",
            f"- **Số giá trị ngoại lai hợp lệ được gắn cờ và giữ nguyên (0 bị xóa):** `{audit['outlier_flagged_rows_preserved']:,}`",
            "",
            "## 5. Trạng thái Điểm kiểm duyệt (Snapshot tại thời điểm tạo báo cáo)",
            "- **Trạng thái tại thời điểm tạo báo cáo:** `CP2 = PENDING` (Quy trình đã dừng an toàn tại CP2 chờ người dùng phê duyệt trước khi chạy Tích hợp dữ liệu và Phân tích khám phá dữ liệu; *trạng thái hiện hành luôn được đồng bộ trực tiếp từ `HITLController` / `hitl_state.json`*). ",
            "",
        ]
    )
    out_path.write_text("\n".join(lines), encoding="utf-8")


def _write_csv(path: Path, fieldnames: List[str], rows: List[Dict[str, Any]]) -> None:
    """Write rows deterministically to UTF-8 CSV."""
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fieldnames})


def run_integration(
    config: PipelineConfig,
    run_id: str,
    dq_logger: Optional[logging.Logger] = None,
    processed_dir_override: Optional[Path] = None,
) -> Dict[str, Any]:
    """Execute Stage 5 (Data Integration): dimension joins + pre-aggregated events LEFT JOIN."""
    out_dir = processed_dir_override or config.processed_dir
    clean_path = out_dir / "clean.csv"
    if not clean_path.exists():
        raise DataPathError(f"clean.csv not found at '{clean_path}'. Run cleaning first.")

    ref_tables, _ = _load_reference_sets(config)

    clean_df = pd.read_csv(
        clean_path,
        dtype={
            "record_id": str,
            "record_date": str,
            "store_id": str,
            "product_id": str,
            "customer_id": str,
            "channel": str,
            "unit_price": str,
            "unit_cost": str,
            "discount_rate": str,
            "status": str,
            "source_file": str,
            "processing_timestamp": str,
            "processing_run_id": str,
            "outlier_reason": str,
        },
        keep_default_na=False,
    )
    clean_df["quantity"] = clean_df["quantity"].astype(int)
    clean_df["shelf_days_remaining"] = clean_df["shelf_days_remaining"].astype(int)
    clean_df["is_outlier_flagged"] = clean_df["is_outlier_flagged"].astype(str).str.lower() == "true"
    pre_join_rows = len(clean_df)

    # Dimension DataFrames (already PK-uniqueness verified in _load_reference_sets)
    units_df = pd.DataFrame(ref_tables["units"])[["store_id", "unit_name", "region"]]
    items_df = pd.DataFrame(ref_tables["items"])[["product_id", "item_name", "category", "standard_price", "sla_days"]]
    parties_df = pd.DataFrame(ref_tables["parties"])[["customer_id", "segment"]]

    # Pre-aggregate events.csv by normalized record_id BEFORE joining (prevents fan-out)
    events_rows = ref_tables["events"]
    if events_rows:
        events_df = pd.DataFrame(events_rows)
        events_df["record_id"] = events_df["record_id"].astype(str).str.strip().str.upper()
        events_df["event_id"] = events_df["event_id"].astype(str).str.strip().str.upper()
        if events_df["event_id"].duplicated().any():
            raise JoinFanoutError("Duplicate event_id detected in events.csv.")
        events_df["event_score_num"] = pd.to_numeric(events_df["event_score"], errors="coerce")
        events_agg = (
            events_df.groupby("record_id", as_index=False)
            .agg(
                event_count=("event_id", "count"),
                event_score_mean=("event_score_num", "mean"),
            )
        )
    else:
        events_agg = pd.DataFrame(columns=["record_id", "event_count", "event_score_mean"])

    # Strictly LEFT JOIN from clean_df so quarantined records can NEVER be resurrected
    integrated = clean_df.merge(units_df, on="store_id", how="left", validate="many_to_one")
    integrated = integrated.merge(items_df, on="product_id", how="left", validate="many_to_one")
    integrated = integrated.merge(parties_df, on="customer_id", how="left", validate="many_to_one")
    integrated = integrated.merge(events_agg, on="record_id", how="left", validate="one_to_one")

    # Rules: no events -> event_count = 0, event_score_mean = NA (NEVER 0)
    integrated["event_count"] = integrated["event_count"].fillna(0).astype(int)
    integrated["month"] = integrated["record_date"].str.slice(0, 7)

    post_join_rows = len(integrated)
    if post_join_rows != pre_join_rows:
        raise JoinFanoutError(
            f"Integration row count mismatch (join fan-out detected): pre={pre_join_rows}, post={post_join_rows}"
        )

    # Confirm no unmapped dimensions on clean records
    unmapped_units = int(integrated["region"].isna().sum())
    unmapped_items = int(integrated["category"].isna().sum())
    unmapped_parties = int(integrated["segment"].isna().sum())

    # Verify zero quarantine records, zero duplicate record_ids, and zero 2026 replay rows entered integrated
    quar_path = out_dir / "quarantine.csv"
    quar_ids = set(pd.read_csv(quar_path, usecols=["record_id"], dtype=str)["record_id"]) if quar_path.exists() else set()
    integ_ids = set(integrated["record_id"])
    quarantine_overlap = len(integ_ids & quar_ids)
    duplicate_record_ids_in_integrated = int(integrated["record_id"].duplicated().sum())
    non_2025_rows = int((~integrated["record_date"].str.startswith(f"{config.historical_year}-")).sum())

    if quarantine_overlap > 0 or duplicate_record_ids_in_integrated > 0:
        raise JoinFanoutError(
            f"Integration integrity breach: quarantine_overlap={quarantine_overlap}, "
            f"duplicate_record_ids={duplicate_record_ids_in_integrated}"
        )

    parquet_path = out_dir / "integrated.parquet"
    integrated.to_parquet(parquet_path, index=False)
    csv_path = out_dir / "integrated_data.csv"
    integrated.to_csv(csv_path, index=False, encoding="utf-8")

    # Also compute missing count summary on integrated table
    missing_counts = {
        col: int(integrated[col].isna().sum())
        for col in integrated.columns
        if int(integrated[col].isna().sum()) > 0
    }

    integration_audit = {
        "run_id": run_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "validation_status": STATUS_VALIDATED,
        "source_clean_path": str(clean_path),
        "pre_join_rows": pre_join_rows,
        "post_join_rows": post_join_rows,
        "fanout_check_passed": True,
        "quarantine_records_resurrected": quarantine_overlap,
        "duplicate_record_ids_in_integrated": duplicate_record_ids_in_integrated,
        "non_2025_or_replay_rows_in_integrated": non_2025_rows,
        "unmapped_units": unmapped_units,
        "unmapped_items": unmapped_items,
        "unmapped_parties": unmapped_parties,
        "missing_values_by_column": missing_counts,
        "events_raw_rows_loaded": len(events_rows),
        "records_with_events": int((integrated["event_count"] > 0).sum()),
        "records_without_events": int((integrated["event_count"] == 0).sum()),
        "event_score_mean_na_for_zero_events_verified": bool(
            integrated.loc[integrated["event_count"] == 0, "event_score_mean"].isna().all()
        ),
        "output_path": str(parquet_path),
    }
    with open(out_dir / "integration_audit.json", "w", encoding="utf-8") as fh:
        json.dump(integration_audit, fh, ensure_ascii=False, indent=2)

    if dq_logger:
        dq_logger.info(
            "Data Integration %s: rows=%d, with_events=%d, without_events=%d",
            STATUS_VALIDATED,
            post_join_rows,
            integration_audit["records_with_events"],
            integration_audit["records_without_events"],
        )
    return integration_audit


def run_replay_idempotency_test(
    config: PipelineConfig,
    run_id: str,
    sandbox_dir: Path,
    dq_logger: Optional[logging.Logger] = None,
) -> Dict[str, Any]:
    """Run isolated two-pass replay_batch.csv idempotency test without touching 2025 history."""
    sandbox_dir.mkdir(parents=True, exist_ok=True)
    pass1_dir = sandbox_dir / "replay_pass1"
    pass2_dir = sandbox_dir / "replay_pass2"

    # Pass 1: historical + replay_batch once
    pass1_audit = run_cleaning(
        config=config,
        run_id=f"{run_id}_REPLAY_P1",
        dq_logger=dq_logger,
        transaction_files=list(config.raw_transaction_files) + [config.replay_batch_file],
        min_date_override=config.historical_start_date,
        max_date_override="2026-01-31",
        output_dir_override=pass1_dir,
    )
    # Pass 2: historical + replay_batch twice
    pass2_audit = run_cleaning(
        config=config,
        run_id=f"{run_id}_REPLAY_P2",
        dq_logger=dq_logger,
        transaction_files=list(config.raw_transaction_files) + [config.replay_batch_file, config.replay_batch_file],
        min_date_override=config.historical_start_date,
        max_date_override="2026-01-31",
        output_dir_override=pass2_dir,
    )

    p1_ids = set(pd.read_csv(pass1_dir / "clean.csv", usecols=["record_id"])["record_id"])
    p2_ids = set(pd.read_csv(pass2_dir / "clean.csv", usecols=["record_id"])["record_id"])
    idempotent = p1_ids == p2_ids and pass1_audit["clean_rows"] == pass2_audit["clean_rows"]

    result = {
        "run_id": run_id,
        "idempotent_passed": idempotent,
        "pass1_clean_rows": pass1_audit["clean_rows"],
        "pass2_clean_rows": pass2_audit["clean_rows"],
        "pass1_duplicate_rows": pass1_audit["duplicate_rows"],
        "pass2_duplicate_rows": pass2_audit["duplicate_rows"],
        "same_valid_record_id_set": p1_ids == p2_ids,
    }
    with open(sandbox_dir / "replay_idempotency_report.json", "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    return result
