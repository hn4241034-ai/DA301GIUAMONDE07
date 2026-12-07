# BÁO CÁO KIỂM TRA TOÀN VẸN DỮ LIỆU (DATA INTEGRITY AUDIT)

**Dự án:** `FRESHFOOD_ANALYTICS_AGENT` – Chuỗi thực phẩm **Tươi Mỗi Ngày** (Đề 07)  
**Giai đoạn:** Task 2 – Giai đoạn 1: Data Integrity Audit (Chỉ đọc, chưa chạy xử lý dữ liệu hay FULL_PIPELINE)  
**Thời điểm kiểm tra:** 2026-12-04  
**Trạng thái kết thúc:** **`VERIFIED`**

> **Cam kết kiểm toán:** Toàn bộ số liệu dưới đây được kiểm tra trực tiếp bằng Python trên tệp gốc ở chế độ chỉ đọc (`read-only`). Không có tệp gốc nào bị chỉnh sửa, ghi đè hoặc tự ý điền dữ liệu thiếu. Tệp `replay_batch.csv` được kiểm tra độc lập và tuyệt đối không gộp vào dữ liệu lịch sử năm 2025.

---

## 1. Danh sách file đã tìm thấy

Toàn bộ các tệp dữ liệu và siêu dữ liệu hiện nằm trực tiếp tại thư mục gốc Workspace (`c:\Users\cong chua sofia\Downloads\DE07\`):

| STT | Tên tệp | Đường dẫn chính xác | Kích thước (bytes) | Mã hóa UTF-8 BOM | Vai trò |
|---:|---|---|---:|---|---|
| 1 | `source_A.csv` | `c:\Users\cong chua sofia\Downloads\DE07\source_A.csv` | 1,855,780 | Có (`utf-8-sig`) | Giao dịch lịch sử 2025 (phần A) |
| 2 | `source_B.csv` | `c:\Users\cong chua sofia\Downloads\DE07\source_B.csv` | 1,884,209 | Có (`utf-8-sig`) | Giao dịch lịch sử 2025 (phần B, tiền tố `src_*`) |
| 3 | `targets.csv` | `c:\Users\cong chua sofia\Downloads\DE07\targets.csv` | 8,314 | Có (`utf-8-sig`) | Chỉ tiêu doanh thu theo `(month, store_id)` năm 2025 |
| 4 | `schema_mapping.json` | `c:\Users\cong chua sofia\Downloads\DE07\schema_mapping.json` | 903 | Không | Bảng ánh xạ 12 cột cho `source_A.csv` & `source_B.csv` |
| 5 | `manifest.json` | `c:\Users\cong chua sofia\Downloads\DE07\manifest.json` | 1,453 | Không | Danh mục đối chiếu 9 tệp CSV, số dòng, bytes & SHA-256 |
| 6 | `items.csv` | `c:\Users\cong chua sofia\Downloads\DE07\items.csv` | 4,927 | Có (`utf-8-sig`) | Danh mục mặt hàng (`product_id`) |
| 7 | `parties.csv` | `c:\Users\cong chua sofia\Downloads\DE07\parties.csv` | 90,024 | Có (`utf-8-sig`) | Danh mục khách hàng (`customer_id`) |
| 8 | `events.csv` | `c:\Users\cong chua sofia\Downloads\DE07\events.csv` | 3,841,762 | Có (`utf-8-sig`) | Bảng sự kiện chất lượng (`event_id`, `record_id`) |
| 9 | `context.csv` | `c:\Users\cong chua sofia\Downloads\DE07\context.csv` | 6,916 | Có (`utf-8-sig`) | Bảng bối cảnh tháng–cửa hàng (`promo_index`, `operating_days`) |
| 10 | `units.csv` | `c:\Users\cong chua sofia\Downloads\DE07\units.csv` | 800 | Có (`utf-8-sig`) | Danh mục cửa hàng (`store_id`, `unit_name`, `region`) |
| 11 | `DATA_DICTIONARY (1).md` | `c:\Users\cong chua sofia\Downloads\DE07\DATA_DICTIONARY (1).md` | 10,315 | Không | Từ điển dữ liệu, Quy tắc 1–8 và định nghĩa KPI |
| 12 | `replay_batch.csv` *(kiểm thử riêng)* | `c:\Users\cong chua sofia\Downloads\DE07\replay_batch.csv` | 80,965 | Có (`utf-8-sig`) | Lô kiểm thử chạy lại (1.000 mã `01/2026` + 50 mã cũ; **tách riêng khỏi 2025**) |

---

## 2. Danh sách file còn thiếu

- **File bắt buộc trong danh sách kiểm tra & `manifest.json` còn thiếu:** **0 file** (11/11 tệp yêu cầu ở Mục 1 + `replay_batch.csv` đều đã có đầy đủ).
- **Lưu ý nhỏ về tên/vị trí tệp (không phải thiếu dữ liệu):**
  - Tệp từ điển mang tên `DATA_DICTIONARY (1).md` (không có tệp mang tên `DATA_DICTIONARY.md` nhưng đã thỏa mãn điều kiện *"DATA_DICTIONARY.md hoặc DATA_DICTIONARY (1).md"*).
  - Các tệp gốc hiện nằm ở thư mục gốc `DE07/` thay vì `FRESHFOOD_ANALYTICS_AGENT/data/raw/` và `data/reference/` (pipeline Task 2 cần cấu hình đường dẫn đọc trực tiếp ở chế độ read-only hoặc dùng đường dẫn tham số).
- **Dữ liệu ngoài phạm vi bộ dữ liệu (theo thiết kế Đề 07):** Không có bảng tồn kho, nhập hàng và hủy hàng (tiếp tục duy trì nguyên tắc cấm kết luận tỷ lệ hủy hàng hoặc vòng quay kho).

---

## 3. Kết quả SHA-256 từng file

| Tên tệp | SHA-256 thực tế | Khai báo trong `manifest.json` | Kết quả |
|---|---|---|---|
| `units.csv` | `3f2cb63388ff02a49d09e2ad428bc7be92f68f2276449446b0d5192c5a076cdd` | `3f2cb63388ff02a49d09e2ad428bc7be92f68f2276449446b0d5192c5a076cdd` | **KHỚP 100%** |
| `source_A.csv` | `41cbfa7b91b76c3c88d9da3681815db070fec268d83023becf8989938d18cbb5` | `41cbfa7b91b76c3c88d9da3681815db070fec268d83023becf8989938d18cbb5` | **KHỚP 100%** |
| `source_B.csv` | `cbafeb80ec7495097700a26429140326cf109484e9fc07ae44c5e174b12e3149` | `cbafeb80ec7495097700a26429140326cf109484e9fc07ae44c5e174b12e3149` | **KHỚP 100%** |
| `targets.csv` | `7f9827409b62c390fe2e04c946afc0b5308fe104f9a11adcb5a23dd46b143305` | `7f9827409b62c390fe2e04c946afc0b5308fe104f9a11adcb5a23dd46b143305` | **KHỚP 100%** |
| `items.csv` | `22859b1d95d1bba3581becd9706fc887b5c421f931523207122c38d9976e4100` | `22859b1d95d1bba3581becd9706fc887b5c421f931523207122c38d9976e4100` | **KHỚP 100%** |
| `parties.csv` | `f83eee1e2e4cc9901c4129f7cfe4b24074e810499eee2e1e44cfd3d898db709d` | `f83eee1e2e4cc9901c4129f7cfe4b24074e810499eee2e1e44cfd3d898db709d` | **KHỚP 100%** |
| `events.csv` | `f87c198d21d807618e67833adb3f0c84e9ca0f26d30fae6765f13b50f093a9e2` | `f87c198d21d807618e67833adb3f0c84e9ca0f26d30fae6765f13b50f093a9e2` | **KHỚP 100%** |
| `context.csv` | `223dfcac9cf9d39ac5dc2951da45a6d77b1f4e15075f6802663dfe47602cdebc` | `223dfcac9cf9d39ac5dc2951da45a6d77b1f4e15075f6802663dfe47602cdebc` | **KHỚP 100%** |
| `replay_batch.csv` | `55ec25f53650715d48ea3e6516833246f4bf9fb5c223050d040e78f7744d0a18` | `55ec25f53650715d48ea3e6516833246f4bf9fb5c223050d040e78f7744d0a18` | **KHỚP 100%** |
| `schema_mapping.json` | `85de2eadab5b06f40b4a408d60afd9bb14f6bc1720c9979a45a44a593919ca79` | *(không khai báo trong manifest)* | Đọc JSON hợp lệ |
| `manifest.json` | `be9470faab32d76421a1ca81bdf6d7d2116bb0a3226144ff74d8288c3bfa580d` | *(tệp manifest gốc)* | Đọc JSON hợp lệ |
| `DATA_DICTIONARY (1).md` | `676e4a021ff026436e9f2d06489d7dba2646f3e01059ee940578326005b31e26` | *(không khai báo trong manifest)* | Đọc Markdown hợp lệ |

---

## 4. Kết quả kiểm tra chi tiết `units.csv`

| Tiêu chí kiểm tra | Yêu cầu chuẩn | Kết quả thực tế | Đánh giá |
|---|---|---|---|
| Sự tồn tại tệp | Có tại Workspace | Có (`c:\Users\cong chua sofia\Downloads\DE07\units.csv`) | **ĐẠT** |
| SHA-256 | `3f2cb63388ff02a49d09e2ad428bc7be92f68f2276449446b0d5192c5a076cdd` | `3f2cb63388ff02a49d09e2ad428bc7be92f68f2276449446b0d5192c5a076cdd` | **ĐẠT** |
| Kích thước tệp | `800` bytes | `800` bytes | **ĐẠT** |
| Số dòng dữ liệu (không tính header) | `30` dòng | `30` dòng | **ĐẠT** |
| Danh sách & thứ tự cột | `store_id`, `unit_name`, `region` | `['store_id', 'unit_name', 'region']` | **ĐẠT** |
| Giá trị thiếu / khoảng trắng thừa | `0` | `0` thiếu, `0` lỗi khoảng trắng | **ĐẠT** |
| Trùng lặp khóa chính `store_id` / tên `unit_name` | `0` | `0` trùng `store_id`, `0` trùng `unit_name` | **ĐẠT** |
| Miền giá trị `region` (`BAC`, `TRUNG`, `NAM`) | Hợp lệ 100% | `BAC: 10`, `TRUNG: 10`, `NAM: 10` (`0` sai miền) | **ĐẠT** |
| Liên kết khóa ngoại từ `targets.csv` & `context.csv` | 100% khớp 30 cửa hàng | `360/360` dòng `targets.csv` và `360/360` dòng `context.csv` khớp đủ 30/30 `store_id` | **ĐẠT** |

---

## 5. Bảng đối chiếu `manifest.json` (9/9 tệp CSV)

| Tệp | Tồn tại | Dòng (Manifest vs Thực tế) | Khớp dòng | Bytes (Manifest vs Thực tế) | Khớp bytes | Khớp SHA-256 |
|---|---|---:|---|---:|---|---|
| `context.csv` | Có | 360 vs 360 | Đạt | 6,916 vs 6,916 | Đạt | Đạt |
| `events.csv` | Có | 72,485 vs 72,485 | Đạt | 3,841,762 vs 3,841,762 | Đạt | Đạt |
| `items.csv` | Có | 120 vs 120 | Đạt | 4,927 vs 4,927 | Đạt | Đạt |
| `parties.csv` | Có | 6,000 vs 6,000 | Đạt | 90,024 vs 90,024 | Đạt | Đạt |
| `replay_batch.csv` *(tách riêng)* | Có | 1,050 vs 1,050 | Đạt | 80,965 vs 80,965 | Đạt | Đạt |
| `source_A.csv` | Có | 24,000 vs 24,000 | Đạt | 1,855,780 vs 1,855,780 | Đạt | Đạt |
| `source_B.csv` | Có | 24,480 vs 24,480 | Đạt | 1,884,209 vs 1,884,209 | Đạt | Đạt |
| `targets.csv` | Có | 360 vs 360 | Đạt | 8,314 vs 8,314 | Đạt | Đạt |
| `units.csv` | Có | 30 vs 30 | Đạt | 800 vs 800 | Đạt | Đạt |

---

## 6. Kết quả kiểm tra Schema, Dữ liệu thiếu & Trùng lặp

### 6.1. Kiểm tra ánh xạ `schema_mapping.json`
- `source_A.csv`: Đủ chính xác **12/12 cột chuẩn** (`record_id`, `record_date`, `store_id`, `product_id`, `customer_id`, `channel`, `quantity`, `unit_price`, `unit_cost`, `discount_rate`, `status`, `shelf_days_remaining`) khớp cả tập khóa và thứ tự trong `schema_mapping.json`.
- `source_B.csv`: Đủ chính xác **12/12 cột tiền tố `src_*`** (`src_record_id` → `src_shelf_days_remaining`) khớp 100% `schema_mapping.json` và ánh xạ đủ 12 cột chuẩn.
- `replay_batch.csv` *(kiểm tra độc lập)*: Đủ chính xác 12 cột chuẩn như `source_A.csv`, `0` dòng lỗi, `1,000` mã mới tháng `01/2026` + `50` mã trùng lịch sử 2025.

### 6.2. Bảng danh mục & bảng bổ sung (100% sạch)

| Bảng | Cột thực tế | Số dòng | Thiếu | Trùng PK | Miền giá trị & Kiểu dữ liệu |
|---|---|---:|---:|---:|---|
| `units.csv` | `store_id, unit_name, region` | 30 | 0 | 0 | Hợp lệ 100% (`BAC/TRUNG/NAM` mỗi vùng 10) |
| `items.csv` | `product_id, item_name, category, standard_price, sla_days` | 120 | 0 | 0 | Hợp lệ 100% (`VEGETABLE/FRUIT/MEAT/DAIRY` mỗi nhóm 30; `0` lỗi giá/SLA) |
| `parties.csv` | `customer_id, segment` | 6,000 | 0 | 0 | Hợp lệ 100% (`NEW/REGULAR/PRIORITY` mỗi nhóm 2,000) |
| `targets.csv` | `month, store_id, revenue_target` | 360 | 0 | 0 | Đủ 12 tháng `2025-01`..`2025-12` × 30 cửa hàng; `0` giá trị âm |
| `context.csv` | `month, store_id, promo_index, operating_days` | 360 | 0 | 0 | Khớp 100% bộ khóa `(month, store_id)` với `targets.csv`; `promo_index` ∈ `[0,10]`, `operating_days > 0` |
| `events.csv` | `event_id, record_id, event_type, event_date, event_score` | 72,485 | 0 | 0 | 100% `QUALITY_REPORT`; `event_score` ∈ `{1..5}` (`0` lỗi); `0` ngày lỗi |

### 6.3. Kiểm tra trùng lặp và bất thường dữ liệu thô trên `source_A.csv` & `source_B.csv` (Lịch sử 2025 – không gồm `replay_batch.csv`)

- **Tổng dòng thô 2025:** `24,000 + 24,480 = 48,480` dòng; `48,000` mã `record_id` duy nhất (`0` dòng khuyết `record_id`).
- **Trùng lặp `record_id`:**
  - Trong `source_A.csv`: `0` dòng trùng.
  - Chéo giữa `source_A.csv` và `source_B.csv`: `0` mã giao nhau.
  - Trong `source_B.csv`: **`480` nhóm trùng (480 dòng dư)**, và **100% (480/480) có nội dung nghiệp vụ tương đương sau chuẩn hóa** → **`0` nhóm trùng xung đột nội dung** (đáp ứng Quy tắc 2).
- **Các dạng lỗi cần chuẩn hóa (Quy tắc 1 – hợp lệ sau chuẩn hóa):**
  - `source_A.csv`: `480` dòng `store_id` có khoảng trắng & chữ thường (ví dụ `' u003 '`, `' u022 '`); `480` dòng `unit_price` có dấu phẩy hàng nghìn (ví dụ `'95,100'`, `'100,100'`).
  - `source_B.csv`: `480` dòng `src_status` viết chữ thường (`completed`: 426, `cancelled`: 34, `returned`: 20); `480` dòng `src_record_date` định dạng `DD/MM/YYYY`.
- **Các dạng lỗi dữ liệu cần cách ly vào `quarantine.csv` ở giai đoạn Cleaning (Quy tắc 3 – tuyệt đối không tự điền):**
  - `source_A.csv`: `480` dòng `product_id = 'UNKNOWN'`; `480` dòng `unit_price = 'not_available'`; `480` dòng `discount_rate = 1.2` (ngoài `[0, 1]`).
  - `source_B.csv`: `480` dòng `src_store_id` rỗng (`<EMPTY>`); `480` dòng `src_record_date` sai lịch (ví dụ `2025-02-30`); `480` dòng `src_quantity = 0` (`<= 0`).

---

## 7. Kết quả kiểm tra Khóa ngoại (Referential Integrity)

| Quan hệ khóa ngoại | Nguồn → Đích | Không khớp (Raw chưa chuẩn hóa) | Không khớp (Sau `strip().upper()`) | Giá trị không khớp & Ghi chú |
|---|---|---:|---:|---|
| `source_A.store_id` → `units.store_id` | `source_A.csv` → `units.csv` | 480 | **0** | 480 dòng raw do khoảng trắng/chữ thường (`' u003 '`); khớp **24,000/24,000** sau chuẩn hóa. |
| `source_B.src_store_id` → `units.store_id` | `source_B.csv` → `units.csv` | 480 | **480** | 480 dòng rỗng (`<EMPTY>`) – cách ly `quarantine.csv`; 24,000 dòng còn lại khớp 100%. |
| `targets.store_id` → `units.store_id` | `targets.csv` → `units.csv` | 0 | **0** | Khớp 360/360 (đủ 30/30 cửa hàng). |
| `context.store_id` → `units.store_id` | `context.csv` → `units.csv` | 0 | **0** | Khớp 360/360 (đủ 30/30 cửa hàng). |
| `source_A.product_id` → `items.product_id` | `source_A.csv` → `items.csv` | 480 | **480** | 480 dòng giá trị `'UNKNOWN'` – cách ly `quarantine.csv`. |
| `source_B.src_product_id` → `items.product_id` | `source_B.csv` → `items.csv` | 0 | **0** | Khớp 24,480/24,480 (100%). |
| `source_A.customer_id` → `parties.customer_id` | `source_A.csv` → `parties.csv` | 0 | **0** | Khớp 24,000/24,000 (100%). |
| `source_B.src_customer_id` → `parties.customer_id` | `source_B.csv` → `parties.csv` | 0 | **0** | Khớp 24,480/24,480 (100%). |
| `events.record_id` → Lịch sử 2025 (`source_A ∪ source_B`) | `events.csv` → giao dịch 2025 | 0 | **0** | **72,485/72,485** sự kiện gắn với **36,231** `record_id` trong lịch sử 2025 (`0` sự kiện mồ côi; `11,769` `record_id` không có sự kiện). |

---

## 8. Các lỗi và cảnh báo cần lưu ý khi triển khai Task 2

Không phát hiện lỗi blocker phá vỡ tính toàn vẹn tệp nguồn. Các điểm cảnh báo vận hành cần xử lý chặt bằng mã nguồn Python trong Task 2:

1. **Dữ liệu bẩn có chủ đích trong `source_A.csv` và `source_B.csv` (Cần làm sạch & cách ly đúng Quy tắc 1–5):**
   - Bắt buộc chuẩn hóa `strip().upper()` trước khi kiểm tra khóa ngoại (`480` `store_id` ở `source_A`, `480` `status` ở `source_B`), bỏ dấu phẩy hàng nghìn ở `unit_price` (`480` dòng) và hỗ trợ `DD/MM/YYYY` (`480` dòng).
   - Bắt buộc khử `480` dòng trùng lặp trong `source_B.csv` vào `duplicates.csv` (đều là trùng tương đương, `0` xung đột).
   - Bắt buộc cách ly các dòng `product_id = UNKNOWN` (480), `unit_price = not_available` (480), `discount_rate = 1.2` (480), `store_id` rỗng (480), ngày sai lịch (480) và `quantity = 0` (480) vào `quarantine.csv` kèm `source_file`, `source_row`, `reason` — tuyệt đối không tự điền hay suy diễn `quantity = 0` là `RETURNED`.
2. **Cảnh báo Quy tắc 6 khi nối `events.csv`:**
   - Toàn bộ 72,485 sự kiện khớp với `record_id` thô của 2025, bao gồm một số `record_id` sẽ bị cách ly (ví dụ `D07-000001` có `product_id = UNKNOWN` nhưng có 2 sự kiện trong `events.csv`). Khi Integration ở Task 2, bắt buộc dùng **`LEFT JOIN` từ `clean.csv` sang bảng tổng hợp `events`** để không kéo bản ghi cách ly quay lại bảng phân tích, và giữ `event_score_mean = NA` cho các giao dịch không có sự kiện.
3. **Đường dẫn & tên tệp từ điển:**
   - Pipeline Python cần đọc từ đường dẫn cấu hình linh hoạt (hiện dữ liệu đặt tại thư mục gốc Workspace `DE07/` và từ điển mang tên `DATA_DICTIONARY (1).md`) ở chế độ chỉ đọc, không ghi đè tệp nguồn.
4. **Cô lập `replay_batch.csv`:**
   - Giữ tách biệt tuyệt đối `replay_batch.csv` (1.050 dòng) khỏi lịch sử 2025; chỉ sử dụng trên bản sao trạng thái cho bước kiểm thử idempotency.

---

## 9. Kết luận & Trạng thái kiểm tra

- **Trạng thái kết thúc:** **`VERIFIED`**
- **Kết luận điều kiện triển khai Task 2:** **ĐỦ ĐIỀU KIỆN.** Toàn bộ 9/9 tệp trong `manifest.json` (bao gồm `units.csv` với đúng SHA-256 `3f2cb63388ff02a49d09e2ad428bc7be92f68f2276449446b0d5192c5a076cdd`, 800 bytes, 30 dòng, 3 cột chuẩn), `schema_mapping.json` và `DATA_DICTIONARY (1).md` đã được xác minh thực tế 100%. Toàn bộ các bảng danh mục/bổ sung đều sạch 100%, không có trùng mã xung đột nội dung, và mọi lỗi dữ liệu thô trong `source_A.csv`/`source_B.csv` đều nằm gọn trong phạm vi quy tắc làm sạch đã thiết kế.

> **Trạng thái dừng chờ:** Đã dừng theo đúng yêu cầu và chờ xác nhận từ bạn trước khi triển khai các module Python trong `FRESHFOOD_ANALYTICS_AGENT/src/`.
