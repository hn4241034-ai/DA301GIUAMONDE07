# NGUỒN DỮ LIỆU & ĐỐI SOÁT SỐ LIỆU CHO 15 SLIDE – FRESHFOOD ANALYTICS AGENT

- **Phiên chạy chính thức xác thực (Run ID):** `RUN-20261205-170552-215C60`
- **Mã phiên bản dữ liệu (Data Version Hash – SHA-256):** `64c2fc05b37b0a8c053daf85df3f325f5e1e7a90b336fd45967260f8e8e6d652`
- **Trạng thái kiểm duyệt:** `RELEASED` (`CP1`, `CP2`, `CP3`, `CP4`, `CP5` đều `APPROVED` trong `FRESHFOOD_ANALYTICS_AGENT/logs/hitl_state.json` và `hitl_history.jsonl`)
- **Nguyên tắc đối soát:** 100% số liệu trích trực tiếp từ các tệp đầu ra Python xác định trong `FRESHFOOD_ANALYTICS_AGENT/data/processed/` và `FRESHFOOD_ANALYTICS_AGENT/logs/`. Không dùng số liệu ước lượng hoặc bịa đặt.

---

## 1. Bảng ánh xạ nguồn dữ liệu & báo cáo theo từng Slide

| Slide | Tiêu đề Slide | Tệp nguồn / Báo cáo / Mã nguồn tham chiếu | Số liệu & nội dung chính đã kiểm chứng |
|---|---|---|---|
| **01** | Trang bìa | `logs/latest_run_state.json`, `data/processed/reconciliation_audit.json`, `deliverables/slide_assets/slide01_cover_visual.png` | Chuỗi Tươi Mỗi Ngày, Đề 07, Năm 2025, `48.480` dòng thô, `Run ID: RUN-20261205-170552-215C60`, `Data Version Hash`, trạng thái `RELEASED`. |
| **02** | Tổng quan dự án | `FRESHFOOD_ANALYTICS_AGENT/README.md`, `agent/agent_blueprint.md`, `data/processed/profiling_report.json`, `data/processed/reconciliation_audit.json` | 30 cửa hàng, 120 mặt hàng, 3 kênh (`STORE`, `APP`, `PHONE`), `48.480` dòng đối soát 100%, `39.834` GD hoàn tất, 8 KPI, 5 Checkpoint HITL, 92/92 kiểm thử tự động PASS. |
| **03** | Bài toán kinh doanh | `DATA_DICTIONARY (1).md`, `schema_mapping.json`, `reports/profiling_report.md`, `reports/diagnostic_summary.md` | 5 bài toán thực tế từ đa nguồn `source_A`/`source_B`, `replay_batch.csv` (01/2026), sai lệch định dạng, fan-out JOIN, chẩn đoán Q3–Q4 và ranh giới tương quan ≠ nhân quả. |
| **04** | Mục tiêu và Phạm vi | `manifest.json`, `data/processed/profiling_report.json`, `DATA_DICTIONARY (1).md` | 9/9 tệp khớp SHA-256: `source_A.csv` (24.000), `source_B.csv` (24.480), `units.csv` (30), `items.csv` (120), `parties.csv` (6.000), `events.csv` (72.485), `targets.csv` (360), `context.csv` (360), `replay_batch.csv` (1.050 – cô lập). |
| **05** | Kiến trúc hệ thống AI Agent | `docs/architecture.md`, `agent/agent_blueprint.md`, `FRESHFOOD_ANALYTICS_AGENT/src/` | 10 tầng xử lý từ `DATA SOURCES` đến `HUMAN APPROVAL & RELEASE`; 4 lớp: Python Deterministic Sandbox, AI Agent Orchestrator, HITL (`CP1–CP5`), Immutable Audit Logs. |
| **06** | Quy trình vận hành | `agent/human_in_the_loop.md`, `src/hitl_controller.py`, `src/workflow_controller.py`, `src/ui_workflow.py` | 12 bước quy trình chuẩn, 5 cổng kiểm duyệt CP1–CP5, 4 cơ chế `CONTINUE – TIẾP TỤC`, `APPROVE – PHÊ DUYỆT`, `REJECT – TỪ CHỐI`, `REASON – LÝ DO TỪ CHỐI`, trạng thái `STALE` và khóa cứng bước sau. |
| **07** | Agent Skills | `FRESHFOOD_ANALYTICS_AGENT/skills/*/SKILL.md`, `skills/skill_*.md`, `src/data_preparation.py`, `src/eda_analysis.py`, `src/kpi_engine.py`, `src/diagnostic_analysis.py` | Đúng 4 Skills thực tế đã triển khai & chạy: `data_preparation`, `eda_analysis`, `kpi_engine`, `diagnostic_analysis` + mô-đun điều phối thực tế (`hitl_controller.py`, `pipeline_orchestrator.py`, `workflow_controller.py`, `report_generator.py`, `docx_report_builder.py`). |
| **08** | Data Ingestion & Profiling | `data/processed/profiling_report.json`, `data/processed/reconciliation_audit.json`, `reports/profiling_report.md`, `slide_assets/slide08_error_breakdown.png` | `source_A.csv` = `24.000`, `source_B.csv` = `24.480`, Tổng = `48.480`; 6 nhóm lỗi × `480` dòng = `2.880` dòng lỗi (`5,94%`), `480` trùng lặp, `87` ngoại lai. |
| **09** | Data Cleaning & Validation | `data/processed/reconciliation_audit.json`, `data/processed/integration_audit.json`, `reports/data_validation_report.md`, `slide_assets/slide09_cleaning_sankey.png` | `48.480 = 45.120 + 2.880 + 480` (`reconciliation_passed = true`, `partition_disjoint_passed = true`), `87` ngoại lai bảo toàn, tích hợp `45.120 → 45.120` (0 fan-out). |
| **10** | EDA: Exploratory Data Analysis | `data/processed/integrated.parquet`, `data/processed/eda_stats.json`, `data/processed/eda_correlations.csv`, `data/processed/diagnostic_near_expiry.csv`, `slide_assets/slide10_eda_4panel.png` | `COMPLETED = 39.834`, `CANCELLED = 3.042`, `RETURNED = 2.244`; Cận hạn `10.410` (`26,13%`); Giảm giá TB cận hạn `25,92%` vs `>3 ngày` `7,91%`; Pearson(`discount_rate`, `tx_gross_margin`) = `-0,94521` (`N = 39.834`); `ddof = 1`. |
| **11** | KPI Dashboard | `data/processed/kpi_summary.csv`, `data/processed/kpi_by_dimensions.csv`, `data/processed/kpi_reconciliation.json`, `slide_assets/slide11_actual_vs_target.png`, `slide_assets/slide11_gm_cat_channel.png` | Doanh thu `11.885.129.350`, Mục tiêu `12.271.337.479`, Chênh lệch `-386.208.129`, Đạt `96,85%`, COGS `9.568.028.652`, LN gộp `2.317.100.698`, GM tổng hợp `19,50%` (TB GD `18,18%`), `Target Gross Profit = N/A`. GM kênh: `STORE 20,44%`, `APP 20,37%`, `PHONE 17,56%`. |
| **12** | Diagnostic Analysis | `data/processed/diagnostic_q3_q4.csv`, `data/processed/diagnostic_gp_decomposition.json`, `data/processed/diagnostic_near_expiry.csv`, `slide_assets/slide12_waterfall_channel.png`, `slide_assets/slide12_negative_groups.png` | 30 CH chung: DT `3.080.606.126 → 2.642.238.330` (`-14,23%`), LN gộp `640.899.766 → 390.332.128` (`-39,10%`, `-250.567.638`), GM `20,80% → 14,77%` (`-6,03 điểm %`). Đóng góp độc lập: `PHONE -189,11 tr (75,5%)`, `NAM -117,08 tr (46,7%)`, `VEGETABLE -100,38 tr (40,1%)`, `STANDARD_GT_3 -198,03 tr`, `NEAR_EXPIRY_LE_3 -52,53 tr`. |
| **13** | Business Insights | `reports/freshfood_analytics_report.md`, `data/processed/diagnostic_gp_decomposition.json`, `data/processed/diagnostic_near_expiry.csv`, `data/processed/kpi_by_dimensions.csv` | 3 Insights gắn trực tiếp bằng chứng: (1) LN gộp giảm `-39,10%` vs DT `-14,23%` (`-6,03 điểm %`); (2) Kênh PHONE GM `17,56%` & `-189,11 tr` Q4; (3) Cận hạn GM năm `4,94%`, Q4 `-1,08%` (`-6,65 tr VND`, giảm giá TB `29,22%`). |
| **14** | Đề xuất hành động | `reports/freshfood_analytics_report.md`, `src/docx_report_builder.py` | 2 hành động chuẩn `PROBLEM → ACTION → OWNER → KPI → OUTCOME & GIỚI HẠN` gắn trực tiếp Insight 1–3; không bịa đặt mục tiêu phần trăm. |
| **15** | Kết luận & Demo | `app.py`, `logs/hitl_state.json`, `reports/exports/FreshFood_Executive_Analytics_Report_2025.docx`, `data/processed/diagnostic_gp_decomposition.json` (`data_limitations`) | Tổng kết 5 thành tựu, kịch bản Demo 6 bước trên `localhost:8501`, công bố rõ giới hạn thiếu dữ liệu tồn kho/nhập hàng/hủy hỏng. |

---

## 2. Kết quả đối chiếu giữa số liệu tham chiếu trong đề bài và kết quả chạy thực tế

| Chỉ tiêu | Số liệu tham chiếu đề bài | Kết quả chạy chính thức (`RUN-20261205-170552-215C60`) | Trạng thái khớp |
|---|---:|---:|---|
| `source_A.csv` / `source_B.csv` / Tổng thô | 24.000 / 24.480 / 48.480 | 24.000 / 24.480 / 48.480 | **KHỚP 100%** |
| Clean / Quarantine / Duplicate | 45.120 / 2.880 / 480 | 45.120 / 2.880 / 480 | **KHỚP 100%** |
| COMPLETED / CANCELLED / RETURNED | 39.834 / 3.042 / 2.244 | 39.834 / 3.042 / 2.244 | **KHỚP 100%** |
| GD cận hạn / Tỷ lệ cận hạn | 10.410 / 26,13% | 10.410 / 26,1335% (`26,13%`) | **KHỚP 100%** |
| Giảm giá TB cận hạn / >3 ngày | 25,92% / 7,91% | 25,9177% / 7,9149% | **KHỚP 100%** |
| Pearson (`discount_rate`, `tx_gross_margin`) | -0,94521 | -0,945210 (`N = 39.834`) | **KHỚP 100%** |
| Doanh thu / Mục tiêu / Chênh lệch / Đạt % | 11.885.129.350 / 12.271.337.479 / -386.208.129 / 96,85% | 11.885.129.350 / 12.271.337.479 / -386.208.129 / 96,8528% | **KHỚP 100%** |
| COGS / Lợi nhuận gộp / GM tổng hợp | 9.568.028.652 / 2.317.100.698 / 19,50% | 9.568.028.652 / 2.317.100.698 / 19,4958% | **KHỚP 100%** |
| Doanh thu Q3 / Q4 / % giảm | 3.080.606.126 / 2.642.238.330 / -14,23% | 3.080.606.126 / 2.642.238.330 / -14,2299% | **KHỚP 100%** |
| LN gộp Q3 / Q4 / % giảm | 640.899.766 / 390.332.128 / -39,10% | 640.899.766 / 390.332.128 / -39,0962% | **KHỚP 100%** |
| GM Q3 / Q4 / chênh điểm % | 20,80% / 14,77% / -6,03 điểm % | 20,8043% / 14,7728% / -6,0316 điểm % | **KHỚP 100%** |
| GM kênh PHONE / STORE / APP | 17,56% / 20,44% / 20,37% | 17,5572% / 20,4435% / 20,3703% | **KHỚP 100%** |
| Đóng góp Q4 kênh PHONE | -189,11 triệu VND | -189.107.159 VND (`-189,11 triệu VND`) | **KHỚP 100%** |
| Nhóm cận hạn: GM năm / GM Q4 / LN gộp Q4 | 4,94% / -1,08% / -6,65 triệu VND | 4,9377% / -1,0791% / -6.650.751 VND (`-6,65 triệu VND`) | **KHỚP 100%** |

> **Kết luận đối soát:** Không phát hiện bất kỳ sai lệch nào giữa số liệu tham chiếu và kết quả kiểm chứng thực tế trên lần chạy `RUN-20261205-170552-215C60`.
