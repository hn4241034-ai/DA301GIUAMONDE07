# BÁO CÁO KHẢO SÁT DỮ LIỆU (ĐIỂM KIỂM DUYỆT CP1)

- **Mã phiên:** `RUN-20261204-084731-BE360C`
- **Thời điểm tạo:** `2026-12-04T08:47:35.167766+00:00`
- **Trạng thái toàn vẹn tệp:** `VERIFIED`
- **Mã phiên bản dữ liệu (SHA-256):** `64c2fc05b37b0a8c053daf85df3f325f5e1e7a90b336fd45967260f8e8e6d652`
- **Thư mục nguồn dữ liệu (chỉ đọc):** `C:\Users\cong chua sofia\Downloads\DE07`

## 1. Tổng quan dữ liệu giao dịch lịch sử 2025

| Chỉ tiêu Khảo sát dữ liệu | Giá trị |
|---|---:|
| Tổng số dòng thô (`source_A.csv` + `source_B.csv`) | 48,480 |
| Số `record_id` duy nhất (khác rỗng) | 48,000 |
| Số dòng thiếu `record_id` | 0 |
| Nhóm bản ghi trùng lặp tương đương | 480 |
| Số bản ghi trùng lặp dư (`duplicates.csv` dự kiến) | 480 |
| Nhóm bản ghi trùng lặp xung đột nội dung | 0 |
| Dòng thô có ít nhất 1 lỗi hợp lệ | 2,880 |
| Dòng thô có nhiều lỗi cùng lúc | 0 |

## 2. Chi tiết từng tệp giao dịch

### `source_A.csv` (24,000 dòng)
- **Số cột:** 12 (`record_id, record_date, store_id, product_id, customer_id, channel, quantity, unit_price, unit_cost, discount_rate, status, shelf_days_remaining`)
- **Giá trị thiếu theo cột chuẩn:** `Không có`
- **Cần chuẩn hóa (hợp lệ sau chuẩn hóa):** `{'store_id_normalized': 480, 'comma_unit_price': 480}`
- **Số dòng có lỗi kiểm tra hợp lệ:** 1,440 (nhiều lỗi cùng lúc: 0)
- **Phân bổ mã lỗi:** `{'INVALID_PRODUCT_FK': 480, 'INVALID_UNIT_PRICE': 480, 'OUT_OF_RANGE_DISCOUNT_RATE': 480}`

### `source_B.csv` (24,480 dòng)
- **Số cột:** 12 (`src_record_id, src_record_date, src_store_id, src_product_id, src_customer_id, src_channel, src_quantity, src_unit_price, src_unit_cost, src_discount_rate, src_status, src_shelf_days_remaining`)
- **Giá trị thiếu theo cột chuẩn:** `{'store_id': 480}`
- **Cần chuẩn hóa (hợp lệ sau chuẩn hóa):** `{'ddmmyyyy_date': 480, 'status_normalized': 480}`
- **Số dòng có lỗi kiểm tra hợp lệ:** 1,440 (nhiều lỗi cùng lúc: 0)
- **Phân bổ mã lỗi:** `{'NON_POSITIVE_QUANTITY': 480, 'INVALID_RECORD_DATE': 480, 'MISSING_STORE_ID': 480}`

## 3. Tóm tắt bảng tham chiếu & bổ sung

| Tệp | Số dòng | Khóa chính duy nhất | Các cột |
|---|---:|---|---|
| `units.csv` | 30 | Đạt | `store_id, unit_name, region` |
| `items.csv` | 120 | Đạt | `product_id, item_name, category, standard_price, sla_days` |
| `parties.csv` | 6,000 | Đạt | `customer_id, segment` |
| `events.csv` | 72,485 | Đạt | `event_id, record_id, event_type, event_date, event_score` |
| `targets.csv` | 360 | Đạt | `month, store_id, revenue_target` |
| `context.csv` | 360 | Đạt | `month, store_id, promo_index, operating_days` |

## 4. Ghi chú cô lập dữ liệu kiểm thử

- Tệp `replay_batch.csv` được cô lập hoàn toàn khỏi giai đoạn Khảo sát dữ liệu và phân tích lịch sử năm 2025.
- **Trạng thái điểm kiểm duyệt tại thời điểm tạo báo cáo (Snapshot):** `CP1 = PENDING` (Đang chờ phê duyệt trước khi chạy Làm sạch dữ liệu chính thức; *trạng thái điểm kiểm duyệt hiện hành luôn được đồng bộ trực tiếp từ `HITLController` / `hitl_state.json`*). 
