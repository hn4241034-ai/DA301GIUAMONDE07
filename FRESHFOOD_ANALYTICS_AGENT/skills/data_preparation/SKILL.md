# SKILL 1: `data_preparation`

**Đường dẫn:** `FRESHFOOD_ANALYTICS_AGENT/skills/data_preparation/SKILL.md`  
**Giai đoạn phụ trách:** `1. Data Ingestion` → `2. Data Profiling` → *(CP1)* → `3. Data Cleaning` → `4. Data Validation` → *(CP2)* → `5. Data Integration`  
**Động cơ thực thi:** Python (`csv`, `pandas`, `decimal`, `hashlib`) – không dùng LLM để xử lý hoặc đếm dòng thủ công.

---

## 1. Mục tiêu

Tiếp nhận nhiều tệp dữ liệu CSV ở chế độ chỉ đọc, ánh xạ lược đồ thống nhất theo `schema_mapping.json`, kiểm tra đầy đủ dữ liệu thiếu, sai kiểu, trùng lặp và không hợp lệ; phân tách chính xác vào `clean.csv`, `quarantine.csv`, `duplicates.csv` có đầy đủ dấu vết (`source_file`, `source_row`, `reason`), kiểm chứng đối soát dòng 100% và hợp nhất với các bảng danh mục chuẩn để tạo tập dữ liệu đầu vào đáng tin cậy cho EDA và KPI.

---

## 2. Input

| Đầu vào | Đường dẫn / Kiểu | Mô tả & Ghi chú |
|---|---|---|
| `raw_csv_files` | `data/raw/source_A.csv`, `data/raw/source_B.csv` *(chế độ chỉ đọc)* | Nhiều tệp giao dịch CSV (UTF-8 BOM, ngăn cột bằng `,`, số có dấu phẩy hàng nghìn bọc trong `"`). Không trộn `replay_batch.csv` vào lịch sử 2025. |
| `schema_mapping_path` | `data/reference/schema_mapping.json` | Bảng ánh xạ 12 cột chuẩn (`record_id`, `record_date`, `store_id`, `product_id`, `customer_id`, `channel`, `quantity`, `unit_price`, `unit_cost`, `discount_rate`, `status`, `shelf_days_remaining`). |
| `reference_tables` | `data/reference/` (`units.csv`, `items.csv`, `parties.csv`, `events.csv`, `DATA_DICTIONARY.md`, `manifest.json`) | Các bảng danh mục chuẩn để kiểm tra khóa ngoại và hợp nhất. *(Lưu ý: hiện đang thiếu `units.csv` trong Workspace – bắt buộc bổ sung trước khi chạy chế độ đầy đủ.)* |
| `execution_mode` | Enum | `INGEST_AND_PROFILE` \| `CLEAN_AND_VALIDATE` \| `INTEGRATE` \| `REPLAY_TEST`. |

---

## 3. Output

| Tệp đầu ra | Vị trí | Nội dung bắt buộc |
|---|---|---|
| `profiling_report.json` & `.md` | `data/processed/` | Kết quả kiểm kê tệp, SHA-256, cột bắt buộc, tỷ lệ thiếu, kiểu dữ liệu, định dạng ngày, thống kê trùng khóa và lỗi sơ bộ (trình duyệt tại `CP1`). |
| `clean.csv` | `data/processed/clean.csv` | Tập giao dịch sạch hợp lệ giữ đủ `COMPLETED`, `CANCELLED`, `RETURNED`; kèm cột `source_file`, `source_row`, `is_outlier_flagged`. |
| `quarantine.csv` | `data/processed/quarantine.csv` | Tập bản ghi lỗi/không hợp lệ; bắt buộc có `source_file`, `source_row`, `reason` (liệt kê đầy đủ nguyên nhân, mỗi dòng vật lý chỉ xuất hiện 1 lần). |
| `duplicates.csv` | `data/processed/duplicates.csv` | Tập bản ghi xuất lặp dư thừa theo `record_id` có nội dung nghiệp vụ tương đương; bắt buộc có `source_file`, `source_row`, `reason`. |
| `reconciliation_audit.json` | `data/processed/` | Chứng minh `raw_rows == clean_rows + quarantine_rows + duplicate_rows` (trình duyệt tại `CP2`). |
| `integrated.parquet` | `data/processed/integrated.parquet` | Bảng `clean.csv` đã nối danh mục chuẩn (`units`, `items`, `parties`) và tổng hợp `events.csv` (`event_count`, `event_score_mean`). |
| Nhật ký thực thi | `logs/pipeline_execution.jsonl` | Ghi đầy đủ thời gian, tham số, kết quả và lỗi theo `logs/log_schema.json`. |

---

## 4. Cách gọi (Invocation)

### Cách gọi từ AI Agent Orchestrator
```json
{
  "skill": "data_preparation",
  "mode": "CLEAN_AND_VALIDATE",
  "inputs": {
    "raw_files": ["../source_A.csv", "../source_B.csv"],
    "schema_mapping": "../schema_mapping.json",
    "reference_dir": "../",
    "output_dir": "data/processed/",
    "log_file": "logs/pipeline_execution.jsonl"
  }
}
```

### Cách gọi qua Python CLI (dự kiến triển khai ở Task 2)
```bash
python -m src.data_preparation --mode CLEAN_AND_VALIDATE --raw-dir data/raw --ref-dir data/reference --out-dir data/processed
```

---

## 5. Quy tắc bắt buộc

1. **Không ghi đè file nguồn:** Đọc `source_A.csv`, `source_B.csv` và các bảng danh mục ở chế độ chỉ đọc; mọi sản phẩm mới đều ghi vào `data/processed/`.
2. **Bảo toàn dấu vết 100%:** Gắn ngay `source_file` và `source_row` (bắt đầu từ 1 sau dòng tiêu đề) ngay lúc đọc từng dòng CSV.
3. **Chuẩn hóa có quy ước:** Cắt khoảng trắng mã, chuyển chữ hoa các mã và `channel`/`status`; bỏ dấu phẩy hàng nghìn ở cột số; chỉ nhận ngày `YYYY-MM-DD` hoặc `DD/MM/YYYY` hợp lệ theo lịch.
4. **Không tự điền giá trị thiếu:** Tuyệt đối không tự điền mã, ngày, `unit_price` (kể cả bằng `standard_price`), `unit_cost` hay `discount_rate`.
5. **Không tự động xóa ngoại lai:** Đánh dấu cờ `is_outlier_flagged` cho giao dịch có giá trị/số lượng lớn bất thường, giữ nguyên bản ghi hợp lệ trong `clean.csv` để điều tra ở `eda_analysis`.
6. **Không diễn giải `quantity <= 0` thành trả hàng:** `quantity <= 0` bị cách ly vào `quarantine.csv` vì trạng thái `RETURNED` đã mô tả hàng trả lại.
7. **Không kéo lại bản ghi cách ly khi nối `events.csv`:** Tổng hợp `events.csv` theo `record_id` trước rồi `LEFT JOIN` từ `clean.csv`; giao dịch không có sự kiện có `event_count = 0`, `event_score_mean = NA` (không gán `0`).
8. **Ghi log đầy đủ mọi bước** vào `logs/pipeline_execution.jsonl`.

---

## 6. Điều kiện kiểm tra (Validation & HITL Gates)

- **Trước `CLEAN_AND_VALIDATE`:** Phải có bản ghi `CP1 == APPROVE` trong `logs/hitl_approvals.jsonl` và đầy đủ tệp bắt buộc (bao gồm `DATA_DICTIONARY.md` và `units.csv`).
- **Kiểm tra cân bằng dòng:** `raw_rows == clean_rows + quarantine_rows + duplicate_rows` (sai lệch `= 0`).
- **Kiểm tra tính duy nhất khóa:** `record_id` duy nhất 100% trong `clean.csv`; khóa chính duy nhất 100% trong từng bảng danh mục (`store_id`, `product_id`, `customer_id`).
- **Kiểm tra Integration:** `len(integrated) == len(clean)`.
- **Trước chuyển sang `eda_analysis`:** Phải có bản ghi `CP2 == APPROVE` sau khi con người rà soát `clean.csv`, `quarantine.csv`, `duplicates.csv` và danh sách ngoại lai được giữ lại.

---

## 7. Xử lý lỗi

| Mã lỗi | Nguyên nhân | Hành động bắt buộc |
|---|---|---|
| `ERR_MISSING_REQUIRED_FILE` | Thiếu tệp bắt buộc (như `units.csv` hoặc `DATA_DICTIONARY.md`) hoặc sai SHA-256. | **HALT tức thì**, ghi log `CRITICAL`, báo danh sách tệp thiếu lên UI/người dùng; không tự tạo dữ liệu thay thế. |
| `ERR_MISSING_REQUIRED_COLUMN` | Thiếu cột trong 12 trường giao dịch bắt buộc sau ánh xạ `schema_mapping.json`. | **HALT tức thì**, giữ nguyên dữ liệu cũ, không xuất `clean.csv`. |
| `ERR_CONFLICTING_DUPLICATE_ID` | Trùng `record_id` nhưng nội dung nghiệp vụ khác nhau. | **KHÔNG tự chọn bản ghi**; cách ly toàn bộ nhóm mã trùng hoặc **HALT** chuyển con người xử lý. |
| `ERR_RECONCILIATION_MISMATCH` | `raw_rows != clean_rows + quarantine_rows + duplicate_rows`. | **HALT tức thì**, chặn bước tiếp theo, xuất báo cáo chênh lệch để debug. |
| `ERR_NON_UNIQUE_DIM_PK` | Bảng danh mục bị trùng khóa chính. | **HALT tức thì**, không tự sửa bảng danh mục gốc. |
| `ERR_INVALID_ROW_DATA` | Dòng thiếu khóa, sai khóa ngoại, sai ngày, sai kiểu số, `quantity <= 0`, tiền âm, `discount_rate` ngoài `[0,1]`, `shelf_days_remaining < 0`. | Ghi vào `quarantine.csv` kèm `source_file`, `source_row`, `reason`; tiếp tục xử lý các dòng khác. |
