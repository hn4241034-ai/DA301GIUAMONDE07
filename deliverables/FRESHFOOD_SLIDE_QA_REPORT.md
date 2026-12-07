# BÁO CÁO KIỂM TRA CHẤT LƯỢNG (QA REPORT) – BỘ 15 SLIDE POWERPOINT

- **Tệp được kiểm định:** `deliverables/FRESHFOOD_ANALYTICS_AGENT_15_SLIDES.pptx`
- **Công cụ kiểm định:** Kiểm tra tự động bằng Python (`python-pptx` geometry, typography & reconciliation verifier) kết hợp kiểm tra trực quan từng biểu đồ PNG 220 DPI.
- **Phiên dữ liệu đối chiếu:** `RUN-20261205-170552-215C60` (`RELEASED`, `Data Version Hash: 64c2fc05b37b...`)

---

## 1. Bảng tổng hợp kết quả kiểm tra QA (PASS 100%)

| # | Hạng mục kiểm tra | Tiêu chí đạt chuẩn | Kết quả kiểm tra thực tế | Trạng thái |
|---|---|---|---|---|
| 1 | **Số lượng slide & Tỷ lệ khung hình** | Đúng 15 slide, tỷ lệ 16:9 (`13.333 × 7.500 in`) | `15` slides, `13.333 × 7.500 in` (`ratio = 1.778`), định dạng `.pptx` chỉnh sửa đầy đủ | **PASS** |
| 2 | **Font chữ tiếng Việt** | Dùng 100% font hỗ trợ UTF-8 tiếng Việt (`Arial`), không lỗi dấu | `0` run dùng font lạ (`BAD_FONTS = []`), toàn bộ bảng, thẻ, tiêu đề và biểu đồ dùng `Arial` | **PASS** |
| 3 | **Tràn khung / Lệch bố cục / Đè chân trang** | 0 đối tượng vượt ngoài slide, 0 đối tượng đè chân trang (`y > 7.05`), 0 cảnh báo tràn chữ | `OOB = []`, `FOOTER_HITS = []`, `OVERFLOW_WARNS = []` trên cả 15 slide | **PASS** |
| 4 | **Tính trực quan (không slide chỉ có chữ)** | Mọi slide có sơ đồ, KPI cards, bảng, flowchart, biểu đồ hoặc hình minh họa | 15/15 slide đều có thành phần trực quan: 1 hình bìa vector, 7 biểu đồ PNG 220 DPI từ dữ liệu thật, 2 bảng dữ liệu, sơ đồ 3–12 bước & KPI Cards đồng bộ | **PASS** |
| 5 | **Biểu đồ, đơn vị, chú giải & nguồn dữ liệu** | Mọi biểu đồ có tiêu đề, trục, đơn vị, chú giải và dòng nguồn + `Run ID` | 7/7 biểu đồ PNG (Slides 08, 09, 10, 11, 12) đã kiểm tra trực quan: đầy đủ tiêu đề, trục X/Y, đơn vị, chú giải, nguồn file và `Run ID` | **PASS** |
| 6 | **Tính chính xác số liệu & Phép tính** | Khớp 100% với `data/processed/*` & báo cáo chính thức | Kiểm tra tự động 32/32 mốc số liệu cốt lõi (`MISSING_METRICS = []`): `48.480 = 45.120 + 2.880 + 480`, `11.885.129.350`, `19,50%`, `-250,57 tr`, `-189,11 tr`, `-1,08%`, `-6,65 tr`... | **PASS** |
| 7 | **Kỷ luật phân tích & Ranh giới dữ liệu** | Không gán nhân quả từ tương quan; không bịa `Target GP`; nêu rõ thiếu tồn kho/hủy hàng | Đã kiểm chứng trên Slide 10 (cảnh báo `Tương quan ≠ Nhân quả`), Slide 11 (`Target GP = N/A`, phân biệt GM tổng hợp `19,50%` vs TB GD `18,18%`), Slide 12 (không cộng gộp giữa các chiều độc lập), Slide 14–15 (giới hạn thiếu tồn kho/nhập/hủy) | **PASS** |
| 8 | **Tính trung thực của Agent Skills (Slide 07)** | Chỉ liệt kê Skill thực tế có trong Workspace & mã nguồn | Khớp 100% 4 Skills thực tế (`data_preparation`, `eda_analysis`, `kpi_engine`, `diagnostic_analysis`) và các mô-đun `src/*.py` hiện hữu | **PASS** |

---

## 2. Nhật ký kiểm tra trực quan & chỉnh sửa đã thực hiện trước khi bàn giao

Trong quá trình tự kiểm tra (self-audit) toàn bộ 15 slide và 7 biểu đồ PNG:
1. **Slide 10 – Biểu đồ 4 khung (`slide10_eda_4panel.png`):**
   - *Phát hiện lần 1:* Nhãn `"Cận hạn <=3 ngày (26,13%)"` ở Histogram chạm mép cột cam; hộp chú thích ở biểu đồ đường che đoạn đầu đường màu cam (T01–T04); khung `Pearson r` chạm nhẹ tiêu đề phụ; khoảng trống dưới khung biểu đồ còn dư `1,15 in`.
   - *Đã khắc phục:* Nâng trục Y Histogram (`1.24×`) để đặt nhãn thoáng phía trên cột; dời legend biểu đồ đường vào vùng trống giữa (`center left`); chỉnh tọa độ khung Pearson xuống dưới tiêu đề phụ; bổ sung khung **Tổng hợp 4 phát hiện EDA trình duyệt CP3** ngay dưới biểu đồ để cân bằng hoàn toàn bố cục Slide 10.
2. **Slide 12 – KPI Cards Q3 vs Q4:**
   - *Phát hiện lần 1:* Giá trị Doanh thu và Lợi nhuận gộp Q3/Q4 hiển thị dạng rút gọn triệu VND (`3.080,61 tr`).
   - *Đã khắc phục:* Cập nhật hiển thị đầy đủ giá trị chính xác đến 1 VND (`3.080.606.126 → 2.642.238.330 VND` và `640.899.766 → 390.332.128 VND`) ngay trên thẻ KPI, đồng thời giữ tỷ lệ phần trăm nổi bật làm số chính.

---

## 3. Kiểm tra chi tiết từng Slide (01 – 15)

| Slide | Bố cục & Thành phần trực quan | Số đối tượng | Hình / Bảng | Trạng thái QA |
|---|---|---:|---|---|
| **01** | Trang bìa 16:9, dải xanh đậm bên trái, thẻ metadata, hình vector chuỗi cung ứng + BI | 11 | 1 hình bìa PNG | **PASS** |
| **02** | Bối cảnh + 3 cột `Business Problem → AI Agent Solution → Business Value` + dải kết quả | 35 | Sơ đồ 3 trụ cột | **PASS** |
| **03** | Sơ đồ 3 giai đoạn `DATA PROBLEMS → ANALYTICS CHALLENGES → BUSINESS DECISIONS` | 34 | Sơ đồ mũi tên 3 tầng | **PASS** |
| **04** | 4 KPI Scope Cards + Bảng phạm vi 9 tệp nguồn DE07 + 4 thẻ Mục tiêu M1–M4 | 54 | 1 bảng + 4 KPI Cards | **PASS** |
| **05** | Sơ đồ kiến trúc 10 tầng (2 cột có mũi tên) + 4 thẻ tầng quản trị hệ thống | 82 | Sơ đồ 10 tầng + 4 thẻ | **PASS** |
| **06** | Flowchart 12 bước (2 tầng, nổi bật CP1–CP5) + 4 thẻ `CONTINUE / APPROVE / REJECT / REASON` | 106 | Flowchart 12 bước | **PASS** |
| **07** | Lưới 2×2 cho 4 Skills thực tế (`SKILL.md`, `src/*.py`, Input/Output/Role) + thanh mô-đun | 33 | 4 thẻ Skill chuẩn | **PASS** |
| **08** | Sơ đồ tiếp nhận `source_A + source_B → 48.480` + Biểu đồ phân bổ 6 nhóm lỗi thực tế | 29 | 1 biểu đồ PNG 220 DPI | **PASS** |
| **09** | 4 KPI Cards đối soát + Thanh công thức `48.480 = 45.120 + 2.880 + 480` + Biểu đồ Sankey | 38 | 1 biểu đồ Sankey PNG | **PASS** |
| **10** | Bảng trạng thái GD + Thông số cận hạn/Pearson + Biểu đồ 4 khung EDA (Hist/Box/Line/Scatter) | 21 | 1 bảng + 1 ảnh 4 biểu đồ | **PASS** |
| **11** | 6 KPI Cards 2025 + Biểu đồ Actual vs Target + Biểu đồ GM theo Nhóm hàng & Kênh bán | 47 | 2 biểu đồ PNG + 6 Cards | **PASS** |
| **12** | 4 KPI Cards Q3–Q4 + Biểu đồ Waterfall theo Kênh + Biểu đồ các nhóm đóng góp tiêu cực | 37 | 2 biểu đồ PNG + 4 Cards | **PASS** |
| **13** | 3 thẻ Insight lớn (mỗi thẻ đủ 4 khối Bằng chứng / Ý nghĩa / Rủi ro / Nhóm ưu tiên) | 65 | 3 thẻ Insight 4 tầng | **PASS** |
| **14** | 2 thẻ Hành động dạng chuỗi ngang 5 khối `PROBLEM → ACTION → OWNER → KPI → OUTCOME` | 65 | 2 chuỗi hành động | **PASS** |
| **15** | 5 thành tựu cốt lõi + Lộ trình Demo 6 bước + Cảnh báo giới hạn dữ liệu + Thông điệp kết | 52 | Stepper Demo 6 bước | **PASS** |

---

## 4. Xác nhận cuối cùng
- **Không có số liệu hoặc nội dung bịa đặt.** Mọi số liệu, tên Skill và biểu đồ đều đối chiếu trực tiếp từ Workspace và lần chạy chính thức `RUN-20261205-170552-215C60`.
- Bộ slide sẵn sàng để thuyết trình ngay trên PowerPoint / Google Slides và hỗ trợ chỉnh sửa hoàn toàn.
