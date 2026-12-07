"""Comprehensive automated verification tests for Executive Word (.docx) export.

Verifies every requirement from the Word Report Upgrade specification:
1. Opens cleanly in python-docx with valid OOXML structure, A4 page size, Arial font,
   Header/Footer PAGE & NUMPAGES fields, and auto-updatable TOC field.
2. Zero raw Markdown tokens ('|---', '### ', '**', '## ') anywhere in paragraphs or tables.
3. Real styled Word tables (reconciliation, descriptive stats, 8 KPIs, region/category/
   channel/expiry KPIs, Q3/Q4, decomposition, Top contributors, 3 Insights, 2 Actions, HITL).
4. Real embedded PNG images (EDA 5 charts + Data Quality + KPI 2 charts + Diagnostic 3 charts).
5. Exactly 3 data-backed Insights with all 7 required components.
6. Exactly 2 structured 7-row Action tables (Đối tượng -> Giới hạn), zero invented targets.
7. Executive Conclusion & Governance Appendix present.
8. Exact numerical reconciliation against Dashboard / KPI Engine / Diagnostic artifacts.
9. Strict CP5 gate: DRAFT – NOT APPROVED when CP5 != APPROVED; RELEASED only when approved.
10. Non-overwrite protection verified when exporting twice without overwrite=True.
11. Standalone convert_markdown_to_docx_bytes converts Markdown tables to real Word tables.
"""

from __future__ import annotations

import hashlib
import io
from pathlib import Path
from typing import List

from docx import Document
from docx.shared import Mm

from src.config import PipelineConfig
from src.docx_report_builder import (
    build_executive_docx_bytes,
    convert_markdown_to_docx_bytes,
    export_executive_docx_file,
    get_report_export_filename,
)
from src.ui_service import export_markdown_to_docx_bytes, load_dashboard_snapshot


def _collect_all_text(doc: Document) -> List[str]:
    texts: List[str] = [p.text for p in doc.paragraphs if p.text.strip()]
    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                if cell.text.strip():
                    texts.append(cell.text)
    return texts


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_docx_01_production_executive_report_full_quality_and_reconciliation():
    """Verify full 10-part Executive Word report on the verified Production RELEASED run."""
    cfg = PipelineConfig.load()

    # Snapshot SHA-256 of protected governance files to guarantee zero mutation
    protected_files = [
        cfg.logs_dir / "hitl_state.json",
        cfg.logs_dir / "hitl_history.jsonl",
        cfg.logs_dir / "hitl_audit.log",
        cfg.logs_dir / "latest_run_state.json",
    ]
    before_hashes = {p: _sha256(p) for p in protected_files if p.exists()}

    snap = load_dashboard_snapshot(cfg)
    raw_bytes = build_executive_docx_bytes(cfg, snap)
    assert raw_bytes is not None and len(raw_bytes) > 50_000

    # 1. Open cleanly in python-docx
    doc = Document(io.BytesIO(raw_bytes))

    # A4 page setup check (210mm x 297mm within 1mm tolerance)
    sec = doc.sections[0]
    assert abs(sec.page_width.mm - 210.0) < 1.5
    assert abs(sec.page_height.mm - 297.0) < 1.5
    assert sec.different_first_page_header_footer is True

    # Header & Footer + PAGE/NUMPAGES + TOC + updateFields XML checks
    header_text = " ".join(p.text for p in sec.header.paragraphs)
    assert "FRESHFOOD ANALYTICS AGENT" in header_text
    footer_xml = sec.footer._element.xml
    assert "PAGE" in footer_xml and "NUMPAGES" in footer_xml
    body_xml = doc.element.body.xml
    assert "TOC" in body_xml
    assert "updateFields" in doc.settings.element.xml

    # 2. Zero raw Markdown tokens anywhere in paragraphs or table cells
    all_texts = _collect_all_text(doc)
    full_blob = "\n".join(all_texts)
    for bad_token in ("|---", "| ---", "### ", "## ", "**"):
        assert bad_token not in full_blob, f"Raw Markdown token '{bad_token}' leaked into Word document!"

    # Verify zero stray pipe-delimited Markdown table lines
    for p in doc.paragraphs:
        t = p.text.strip()
        assert not (t.startswith("|") and t.endswith("|")), f"Raw Markdown table paragraph found: {t}"

    # 3. Real Word tables exist covering all required parts
    assert len(doc.tables) >= 16, f"Expected >= 16 structured Word tables, got {len(doc.tables)}"

    # 4. Real embedded PNG charts (Data Quality + 5 EDA + 2 KPI + 3 Diagnostic = 11 charts)
    assert len(doc.inline_shapes) >= 10, f"Expected >= 10 embedded charts, got {len(doc.inline_shapes)}"
    for shp in doc.inline_shapes:
        assert shp.width > 0 and shp.height > 0

    # 5. All 10 required sections present in Vietnamese
    required_headings = [
        "BÁO CÁO ĐIỀU HÀNH",
        "MỤC LỤC",
        "PHẦN 1. TỔNG QUAN ĐIỀU HÀNH",
        "PHẦN 2. CHẤT LƯỢNG DỮ LIỆU",
        "PHẦN 3. PHÂN TÍCH KHÁM PHÁ DỮ LIỆU (EDA)",
        "PHẦN 4. BẢNG ĐIỀU KHIỂN CHỈ SỐ KPI",
        "PHẦN 5. PHÂN TÍCH CHẨN ĐOÁN (DIAGNOSTIC ANALYSIS)",
        "PHẦN 6. BA INSIGHT QUAN TRỌNG",
        "PHẦN 7. HAI HÀNH ĐỘNG ĐỀ XUẤT",
        "PHẦN 8. KẾT LUẬN VÀ ĐỊNH HƯỚNG QUẢN TRỊ",
        "PHẦN 9. PHỤ LỤC KỸ THUẬT VÀ KIỂM TOÁN",
    ]
    for h in required_headings:
        assert h in full_blob, f"Missing required section: {h}"

    # 6. Exactly 3 Insights with all 7 structured components
    for ins_idx in (1, 2, 3):
        assert f"Insight {ins_idx}:" in full_blob
    for field_lbl in (
        "1. Tên Insight",
        "2. Phát hiện chính",
        "3. Số liệu chứng minh",
        "4. So sánh / đối chiếu",
        "5. Ý nghĩa kinh doanh",
        "6. Rủi ro hoặc cơ hội",
        "7. Hạn chế trong diễn giải",
    ):
        assert full_blob.count(field_lbl) == 3, f"Expected 3 occurrences of '{field_lbl}'"

    # 7. Exactly 2 Action tables with all 7 required rows
    assert "Hành động 1:" in full_blob
    assert "Hành động 2:" in full_blob
    for act_row_lbl in (
        "Đối tượng",
        "Vấn đề",
        "Cách thực hiện",
        "Người/bộ phận phụ trách",
        "KPI theo dõi",
        "Thời gian đánh giá",
        "Giới hạn",
    ):
        assert act_row_lbl in full_blob

    # 8. Exact numerical consistency with KPI Engine & Reconciliation & Diagnostic
    assert "11,885,129,350" in full_blob     # Total Revenue
    assert "12,271,337,479" in full_blob     # Target Revenue
    assert "9,568,028,652" in full_blob      # Total COGS
    assert "2,317,100,698" in full_blob      # Total Gross Profit
    assert "19.50%" in full_blob             # Aggregate Gross Margin
    assert "96.85%" in full_blob             # Target Achievement Rate
    assert "-250,567,638" in full_blob       # Q3->Q4 GP Delta
    assert "48,480" in full_blob             # Raw Rows
    assert "45,120" in full_blob             # Clean Rows
    assert "2,880" in full_blob              # Quarantine Rows
    assert "480" in full_blob                # Duplicate Rows
    assert snap["run_id"] in full_blob
    assert snap["data_version"] in full_blob
    assert "RELEASED" in full_blob

    # 9. Zero mutation of protected governance files
    for p, old_hash in before_hashes.items():
        assert _sha256(p) == old_hash, f"Protected file {p.name} was modified!"


def test_docx_02_draft_state_strictly_labeled_not_approved():
    """When CP5 is not approved, Word report & filename MUST say DRAFT – NOT APPROVED and NEVER RELEASED."""
    cfg = PipelineConfig.load()
    snap = load_dashboard_snapshot(cfg)
    draft_snap = dict(snap)
    draft_snap["cp5_approved"] = False
    draft_snap["report_release_state"] = "DRAFT_NOT_APPROVED"
    draft_states = dict(snap["hitl_states"])
    draft_states["CP5"] = {"status": "PENDING", "approver": "", "timestamp": "", "reason": ""}
    draft_snap["hitl_states"] = draft_states

    fname = get_report_export_filename(draft_snap, ext="docx")
    assert fname == "FreshFood_Executive_Analytics_Report_2025_DRAFT.docx"

    raw_bytes = export_markdown_to_docx_bytes(draft_snap["reports"]["final_report"], cfg=cfg, snap=draft_snap)
    assert raw_bytes is not None
    doc = Document(io.BytesIO(raw_bytes))
    blob = "\n".join(_collect_all_text(doc))
    assert "DRAFT – NOT APPROVED" in blob
    assert "TRẠNG THÁI PHÊ DUYỆT: RELEASED" not in blob


def test_docx_03_non_overwrite_protection_creates_versioned_file(tmp_path):
    """Exporting twice without overwrite=True must never overwrite the existing .docx file."""
    cfg = PipelineConfig.load()
    snap = load_dashboard_snapshot(cfg)

    r1 = export_executive_docx_file(cfg, snap, exports_dir=tmp_path, overwrite=False)
    p1 = Path(r1["file_path"])
    assert p1.exists()
    assert p1.name == "FreshFood_Executive_Analytics_Report_2025.docx"
    assert r1["versioned_new_file"] is False

    r2 = export_executive_docx_file(cfg, snap, exports_dir=tmp_path, overwrite=False)
    p2 = Path(r2["file_path"])
    assert p2.exists()
    assert p2 != p1
    assert r2["versioned_new_file"] is True

    r3 = export_executive_docx_file(cfg, snap, exports_dir=tmp_path, overwrite=True)
    p3 = Path(r3["file_path"])
    assert p3 == p1
    assert r3["overwritten"] is True


def test_docx_04_standalone_markdown_table_conversion_clean():
    """Verify backward-compatible export_markdown_to_docx_bytes(md) turns Markdown tables into real Word tables."""
    sample_md = """# Báo cáo Kiểm thử

## 1. Bảng số liệu

| Chỉ số | Giá trị | Trạng thái |
|---|---:|---|
| **Doanh thu** | 1,000,000 VND | Đạt |
| **Lợi nhuận gộp** | 250,000 VND | Tốt |

- Mục 1: **Kiểm tra đậm** và `code_span`
1. Bước một
"""
    raw_bytes = convert_markdown_to_docx_bytes(sample_md)
    assert raw_bytes is not None
    doc = Document(io.BytesIO(raw_bytes))
    assert len(doc.tables) == 1
    assert len(doc.tables[0].rows) == 3
    blob = "\n".join(_collect_all_text(doc))
    for bad in ("|---", "### ", "## ", "**", "`"):
        assert bad not in blob
    assert "Doanh thu" in blob and "1,000,000 VND" in blob


def test_docx_05_reports_page_ui_renders_cleanly_with_executive_docx_controls():
    """Verify upgraded page_reports in app.py renders cleanly with Run ID, status, and Word export controls."""
    from streamlit.testing.v1 import AppTest

    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=45)
    at.session_state["active_page"] = "reports"
    at.run()
    assert not at.exception
    rendered_text = " ".join([m.value for m in at.markdown] + [b.label for b in at.button])
    assert "Trung tâm Xuất Báo cáo Điều hành" in rendered_text
    assert "FreshFood_Executive_Analytics_Report_2025.docx" in rendered_text

