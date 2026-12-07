# BÁO CÁO KIỂM ĐỊNH DỮ LIỆU & ĐỐI SOÁT DỮ LIỆU SAU LÀM SẠCH (ĐIỂM KIỂM DUYỆT CP2)

- **Mã phiên:** `RUN-20261204-085241-25DA7A`
- **Thời điểm tạo:** `2026-12-04T08:52:46.870951+00:00`
- **Trạng thái kiểm định chất lượng dữ liệu:** `VALIDATED`

## 1. Kết quả đối soát dữ liệu bắt buộc (`raw_rows = clean_rows + quarantine_rows + duplicate_rows`)

| Phân loại | Số bản ghi | Tỷ lệ trên tổng thô | Tệp đầu ra |
|---|---:|---:|---|
| Tổng dòng đầu vào (`raw_rows`) | **48,480** | 100.00% | `source_A.csv` + `source_B.csv` |
| Dữ liệu sạch (`clean_rows`) | **45,120** | 93.07% | `data/processed/clean.csv` |
| Dữ liệu cách ly (`quarantine_rows`) | **2,880** | 5.94% | `data/processed/quarantine.csv` |
| Bản ghi trùng lặp dư (`duplicate_rows`) | **480** | 0.99% | `data/processed/duplicates.csv` |

- **Kiểm chứng công thức đối soát dữ liệu:** `48,480 == 45,120 + 2,880 + 480` → **ĐẠT**
- **Kiểm chứng phân hoạch rời nhau (mỗi dòng gốc xuất hiện đúng 1 lần):** **ĐẠT**
- **Số `record_id` duy nhất:** `48,000` | **Số nhóm trùng lặp xung đột:** `0`
- **Số bản ghi dữ liệu cách ly có nhiều lỗi cùng lúc:** `0` (mỗi bản ghi chỉ đếm đúng 1 lần)

## 2. Xác minh giao nhau giữa Bản ghi trùng lặp và Dòng có lỗi dữ liệu

| Chỉ tiêu kiểm toán giao nhau | Giá trị |
|---|---:|
| Tổng số dòng thô có lỗi trước khi khử trùng lặp | 2,880 |
| Tổng số nhóm bản ghi trùng lặp (`duplicate_groups_total`) | 480 |
| Nhóm trùng lặp có bản ghi chuẩn **hợp lệ** (bản chuẩn → `clean.csv`, bản dư → `duplicates.csv`) | 480 |
| Nhóm trùng lặp có bản ghi chuẩn **không hợp lệ** (bản chuẩn → `quarantine.csv`, bản dư → `duplicates.csv`) | 0 |
| Số bản sao dư cũng mang lỗi dữ liệu (chỉ tính vào `duplicates.csv`, KHÔNG đếm lặp vào `quarantine.csv`) | 0 |
| Đối soát dữ liệu lỗi trước/sau khử trùng (`raw_errors == quarantine_rows + dup_extra_errors`) | **KHỚP 100%** |

## 3. Phân bổ mã lỗi trong Dữ liệu cách ly (`quarantine.csv`)

| Mã lỗi | Số lượt ghi nhận |
|---|---:|
| `INVALID_PRODUCT_FK` | 480 |
| `INVALID_RECORD_DATE` | 480 |
| `INVALID_UNIT_PRICE` | 480 |
| `MISSING_STORE_ID` | 480 |
| `NON_POSITIVE_QUANTITY` | 480 |
| `OUT_OF_RANGE_DISCOUNT_RATE` | 480 |

## 4. Phân bổ trạng thái & Giá trị ngoại lai trong Dữ liệu sạch (`clean.csv`)
- **Phân bổ trạng thái hợp lệ được bảo toàn:** `{'COMPLETED': 39834, 'CANCELLED': 3042, 'RETURNED': 2244}`
- **Số giá trị ngoại lai hợp lệ được gắn cờ và giữ nguyên (0 bị xóa):** `87`

## 5. Trạng thái Điểm kiểm duyệt (Snapshot tại thời điểm tạo báo cáo)
- **Trạng thái tại thời điểm tạo báo cáo:** `CP2 = PENDING` (Quy trình đã dừng an toàn tại CP2 chờ người dùng phê duyệt trước khi chạy Tích hợp dữ liệu và Phân tích khám phá dữ liệu; *trạng thái hiện hành luôn được đồng bộ trực tiếp từ `HITLController` / `hitl_state.json`*). 
