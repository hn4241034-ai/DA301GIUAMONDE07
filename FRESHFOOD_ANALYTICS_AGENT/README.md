# FRESHFOOD ANALYTICS AGENT – Chuỗi thực phẩm Tươi Mỗi Ngày

Hệ thống **Data Analytics Agent** xử lý dữ liệu CSV thực tế bằng **Python** kết hợp kiểm soát con người (**Human-in-the-loop `CP1`–`CP5`**) và **giao diện demo Streamlit (`app.py`)** kết nối trực tiếp Backend Python, phục vụ phân tích hiệu quả bán hàng năm 2025, biến động lợi nhuận gộp **Q3 vs Q4/2025**, và rủi ro nhóm hàng cận hạn (`shelf_days_remaining <= 3`).

> **Trạng thái hiện tại:** `CP1–CP4 = APPROVED`, **`CP5 = PENDING`** (bản dự thảo `reports/freshfood_analytics_report.md` đang gắn nhãn `DRAFT – NOT APPROVED`, chưa phát hành chính thức).

---

## Cấu trúc dự án

```text
FRESHFOOD_ANALYTICS_AGENT/
├── app.py                          # Giao diện demo Streamlit 11 trang (SaaS Light Theme)
├── .streamlit/config.toml          # Cấu hình nền sáng (Trắng / Xanh lá – Xanh dương, không nền đen)
├── config/pipeline_config.json     # Cấu hình đường dẫn dữ liệu linh hoạt (không hard-code cá nhân)
├── src/
│   ├── config.py                   # Nạp cấu hình & kiểm tra đường dẫn tường minh
│   ├── logging_config.py           # Nhật ký pipeline_execution.log, data_quality.log, hitl_audit.log
│   ├── data_preparation.py         # Manifest SHA-256, Profiling, Cleaning, Quarantine, Integration, Replay
│   ├── eda_analysis.py             # EDA (ddof=1), 4 biểu đồ, tương quan (N), giữ nguyên ngoại lai
│   ├── kpi_engine.py               # Python Decimal + ROUND_HALF_UP, targets.csv LEFT JOIN, 5 chiều KPI
│   ├── diagnostic_analysis.py      # Q3 vs Q4 2025, phân rã GP 7 chiều (sai lệch=0), Near-expiry
│   ├── hitl_controller.py          # Quản trị 5 điểm kiểm soát CP1–CP5 (không tự phê duyệt)
│   ├── report_generator.py         # Báo cáo 15 mục (DRAFT – NOT APPROVED trước CP5) + 5 biểu đồ điều hành
│   ├── pipeline_orchestrator.py    # Điều phối 10 giai đoạn, dừng cứng tại mọi checkpoint PENDING
│   └── ui_service.py               # Tầng kết nối Streamlit ↔ Backend Python & xuất DOCX
├── data/
│   ├── raw/ | reference/           # Quy ước nguồn dữ liệu chỉ đọc (không chỉnh sửa file gốc)
│   ├── processed/                  # Kết quả thực tế Python (clean, quarantine, duplicates, integrated, KPI...)
│   └── uploads/                    # Vùng staging cô lập khi tải thử CSV qua giao diện web
├── reports/                        # Báo cáo Markdown & 9 biểu đồ PNG (reports/charts/)
├── tests/                          # Bộ kiểm thử tự động pytest (Backend + HITL + UI Service)
├── logs/                           # Nhật ký thực thi & trạng thái kiểm duyệt CP1–CP5
├── skills/                         # 4 Agent Skills (SKILL.md)
└── requirements.txt                # Danh sách thư viện Python
```

---

## Hướng dẫn cài đặt & chạy giao diện Demo trên Windows

### 1. Cài đặt thư viện Python
Mở PowerShell tại thư mục `FRESHFOOD_ANALYTICS_AGENT/`:

```powershell
cd "FRESHFOOD_ANALYTICS_AGENT"
python -m pip install -r requirements.txt
```

*(Tùy chọn: thiết lập thư mục dữ liệu gốc bằng biến môi trường `FRESHFOOD_DATA_DIR` hoặc chỉnh `config/pipeline_config.json`; mặc định `..` trỏ tới thư mục gốc chứa dữ liệu DE07 ở chế độ chỉ đọc.)*

### 2. Chạy kiểm thử tự động (`pytest`)

```powershell
python -m pytest tests -v
```

### 3. Khởi chạy giao diện demo Streamlit trên Windows

```powershell
streamlit run app.py
```

Sau khi chạy, mở trình duyệt tại `http://localhost:8501` để trình diễn đầy đủ **11 trang sidebar** (từ Tổng quan hệ thống, Tiếp nhận nhiều tệp CSV, Profiling, Cleaning & Quarantine Viewer, Integration & Replay Test, EDA, KPI Dashboard, Diagnostic Q3–Q4, Human Approval `CP1`–`CP5`, Báo cáo `DRAFT/RELEASED` kèm tải Markdown/DOCX đến Lịch sử chạy hệ thống).

---

## Nguyên tắc vận hành bắt buộc

1. Python thực hiện **100%** phép tính dữ liệu (`Decimal` + `ROUND_HALF_UP`); AI không tự tính số liệu.
2. Không chỉnh sửa, di chuyển hoặc ghi đè dữ liệu gốc; các tệp CSV tải lên qua giao diện chỉ lưu ở `data/uploads/`.
3. Không tự động phê duyệt `CP1`–`CP5`; giữ nguyên `CP5 = PENDING` và nhãn `DRAFT – NOT APPROVED` cho đến khi người dùng thực sự phê duyệt `CP5`.
4. Không kết luận **tỷ lệ hủy hàng**, **vòng quay tồn kho** hay **chất lượng nhân viên** vì thiếu dữ liệu tồn kho/nhập–hủy hàng và `event_score` là điểm giả lập.
