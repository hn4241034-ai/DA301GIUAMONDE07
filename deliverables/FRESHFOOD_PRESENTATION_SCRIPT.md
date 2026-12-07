# KỊCH BẢN THUYẾT TRÌNH CHI TIẾT – FRESHFOOD ANALYTICS AGENT (BẢN REDESIGN 15 SLIDES)

- **Bộ slide đồng bộ:** `deliverables/FRESHFOOD_ANALYTICS_AGENT_15_SLIDES_REDESIGN.pptx`
- **Dự án:** FRESHFOOD ANALYTICS AGENT – Phân tích Hiệu quả Bán hàng & Rủi ro Hạn sử dụng (Chuỗi thực phẩm Tươi Mỗi Ngày – Đề 07 – Năm 2025)
- **Phiên chạy dữ liệu chính thức:** `RUN-20261205-170552-215C60` (`RELEASED`, `CP1–CP5 APPROVED`)
- **Data Version Hash (SHA-256):** `64c2fc05b37b0a8c053daf85df3f325f5e1e7a90b336fd45967260f8e8e6d652`
- **Thời lượng thuyết trình dự kiến:** **10 – 12 phút**
- **Nguyên tắc trình bày:** Slide giữ tối giản (1 thông điệp/slide, cỡ chữ lớn 18–44pt, ưu tiên KPI & biểu đồ); toàn bộ giải thích chuyên sâu, bối cảnh số liệu và giới hạn kỹ thuật được trình bày trực tiếp qua lời dẫn trong kịch bản này.

---

## SLIDE 01 – COVER: FRESHFOOD ANALYTICS AGENT (0:30)
**Hiển thị trên slide:** `FRESHFOOD ANALYTICS AGENT` | `BIẾN DỮ LIỆU THÀNH QUYẾT ĐỊNH.` | Chuỗi thực phẩm Tươi Mỗi Ngày – Đề 07 – Năm 2025.

**Lời dẫn:**
> "Kính chào thầy/cô và các anh chị trong lớp. Hôm nay tôi xin trình bày dự án **FRESHFOOD ANALYTICS AGENT** – một hệ thống AI Agent chuyên biệt giúp **biến dữ liệu bán lẻ thực phẩm tươi sống thành quyết định quản trị cụ thể**. Dự án được xây dựng cho doanh nghiệp giả định **Chuỗi thực phẩm Tươi Mỗi Ngày** theo Bộ Đề 07, phân tích toàn bộ dữ liệu lịch sử năm 2025. Mọi con số trong bài đều được trích trực tiếp từ lần chạy chính thức đã hoàn tất 5 bước phê duyệt con người."

**Chuyển tiếp:**
> "Câu hỏi đầu tiên đặt ra là: doanh nghiệp đang đối mặt với nút thắt gì khiến việc ra quyết định còn chậm?"

---

## SLIDE 02 – BUSINESS PROBLEM: Dữ liệu nhiều, quyết định còn chậm (0:45)
**Hiển thị trên slide:** 3 thẻ lớn — `01. Dữ liệu phân tán` | `02. Chất lượng chưa đồng nhất` | `03. Khó tìm nguyên nhân lợi nhuận giảm`.

**Lời dẫn:**
> "Chuỗi Tươi Mỗi Ngày vận hành 30 cửa hàng, 120 sản phẩm tươi sống có vòng đời ngắn trên 3 kênh STORE, APP và PHONE. Thực tế quản trị đang vướng 3 điểm nghẽn lớn:
> Thứ nhất, **dữ liệu phân tán** ở nhiều nguồn giao dịch (`source_A.csv` và `source_B.csv`) có cấu trúc cột khác nhau cùng 6 bảng danh mục và chỉ tiêu tách rời.
> Thứ hai, **chất lượng chưa đồng nhất** với nhiều bản ghi thiếu mã cửa hàng, sai mã sản phẩm, đơn giá dạng chữ, số lượng âm hoặc xuất lặp giữa hai nguồn.
> Thứ ba, **khó tìm nguyên nhân lợi nhuận giảm** – khi lợi nhuận gộp Quý 4 sụt giảm mạnh, cách báo cáo thủ công không thể nhanh chóng tách bạch đâu là điểm nóng về kênh bán, khu vực hay nhóm hàng cận hạn."

**Chuyển tiếp:**
> "Để giải quyết trọn vẹn 3 vấn đề đó, mục tiêu của dự án được gói gọn trong chuỗi 3 bước ở Slide 3."

---

## SLIDE 03 – PROJECT OBJECTIVES: Từ dữ liệu thô đến hành động quản trị (0:35)
**Hiển thị trên slide:** Sơ đồ 3 bước `DATA` → `ANALYTICS` → `DECISION`.

**Lời dẫn:**
> "Mục tiêu của FRESHFOOD ANALYTICS AGENT rất rõ ràng và đi theo đúng 3 chặng:
> Ở chặng **DATA**, hệ thống chuẩn hóa, làm sạch và đối soát 100% dữ liệu đầu vào mà tuyệt đối không làm mất dấu dữ liệu gốc.
> Ở chặng **ANALYTICS**, toàn bộ phân tích khám phá EDA, tính toán KPI tài chính và chẩn đoán biến động Quý 3–Quý 4 đều được thực thi bằng Python xác định (`decimal.Decimal` làm tròn `ROUND_HALF_UP` đến 1 VND).
> Và ở chặng **DECISION**, những con số đã kiểm chứng được chuyển hóa thành 3 điểm nóng trọng tâm và 2 hành động quản trị ưu tiên."

**Chuyển tiếp:**
> "Hãy cùng xem quy mô thực tế của khối dữ liệu năm 2025 mà hệ thống tiếp nhận ở Slide 4."

---

## SLIDE 04 – DATA OVERVIEW: 48.480 dòng dữ liệu đầu vào (0:40)
**Hiển thị trên slide:** `48.480` dòng giao dịch | `8 nguồn` CSV chính | `Năm 2025` + Sơ đồ 8 tệp CSV hội tụ về FRESHFOOD ANALYTICS AGENT.

**Lời dẫn:**
> "Hệ thống tiếp nhận tổng cộng **48.480 dòng giao dịch năm 2025** từ 2 tệp chính là `source_A.csv` (24.000 dòng) và `source_B.csv` (24.480 dòng), hội tụ cùng 6 bảng chuẩn gồm: `units.csv` (30 cửa hàng), `items.csv` (120 sản phẩm), `parties.csv` (6.000 khách hàng), `events.csv` (72.485 sự kiện phản hồi), `targets.csv` (360 ô chỉ tiêu doanh thu) và `context.csv` (360 dòng bối cảnh).
> Toàn bộ 8 nguồn chính (cùng tệp `replay_batch.csv` gồm 1.050 dòng tháng 01/2026 được cô lập riêng để test nạp lặp) đều khớp 100% mã băm SHA-256 theo `manifest.json` trước khi chạy."

**Chuyển tiếp:**
> "Toàn bộ 8 nguồn dữ liệu này đi qua một kiến trúc AI Agent được tổ chức như thế nào? Mời xem Slide 5."

---

## SLIDE 05 – SYSTEM ARCHITECTURE: Một Agent, toàn bộ quy trình phân tích (0:45)
**Hiển thị trên slide:** `DATA SOURCES → AI AGENT → ANALYTICS ENGINE → DASHBOARD & REPORT` + 3 vai trò: `PYTHON (Tính toán)` | `AI AGENT (Điều phối & diễn giải)` | `HUMAN (Kiểm tra & phê duyệt)`.

**Lời dẫn:**
> "Điểm cốt lõi tạo nên độ tin cậy của kiến trúc này là **sự phân vai tuyệt đối rõ ràng**:
> **Python** trong Analytics Engine là nguồn sự thật duy nhất cho mọi phép tính số học, đối soát và vẽ biểu đồ – hoàn toàn không để mô hình ngôn ngữ tự cộng trừ hay bịa số liệu.
> **AI Agent** đóng vai trò điều phối quy trình, gọi đúng kỹ năng theo trình tự, tổng hợp diễn giải và tách bạch giữa bằng chứng dữ liệu với nhận định suy luận.
> **Con người (Human)** giữ vai trò quyết định cuối cùng thông qua cơ chế phê duyệt, kèm hệ thống nhật ký kiểm toán bất biến ghi lại toàn bộ `Run ID` và `Data Version Hash`."

**Chuyển tiếp:**
> "Cơ chế kiểm soát của con người được đặt vào quy trình vận hành cụ thể ra sao? Xin chuyển sang Slide 6."

---

## SLIDE 06 – WORKFLOW: 5 checkpoint kiểm soát toàn bộ quy trình (0:45)
**Hiển thị trên slide:** Timeline ngang `INGESTION → PROFILING → CLEANING → EDA → KPI → DIAGNOSTIC → REPORT` với 5 cổng `CP1 – CP5` + thông điệp `"Chưa được phê duyệt – chưa thể tiếp tục."`

**Lời dẫn:**
> "Xuyên suốt 7 giai đoạn xử lý chính, chúng tôi đặt **5 điểm kiểm duyệt bắt buộc từ CP1 đến CP5**: CP1 duyệt hồ sơ dữ liệu, CP2 duyệt làm sạch và đối soát, CP3 duyệt EDA và giả thuyết, CP4 duyệt KPI và chẩn đoán Q3–Q4, và CP5 duyệt bản thảo báo cáo trước khi phát hành chính thức (`RELEASED`).
> Quy tắc vận hành rất kỷ luật: **chưa được phê duyệt – chưa thể tiếp tục**. Người dùng có toàn quyền nhấn `APPROVE` để mở khóa nút `CONTINUE`, hoặc nhấn `REJECT` kèm lý do bắt buộc để hệ thống đánh dấu các bước sau là `STALE`, yêu cầu sửa lỗi và duyệt lại từ đầu."

**Chuyển tiếp:**
> "Để vận hành trơn tru từng chặng trên timeline này, Agent được trang bị 4 năng lực phân tích cốt lõi như ở Slide 7."

---

## SLIDE 07 – AGENT SKILLS: 4 năng lực phân tích cốt lõi (0:40)
**Hiển thị trên slide:** 4 thẻ lớn gắn đúng tên Skill trong Workspace: `Data Quality` (`data_preparation`) | `Data Cleaning` (`data_preparation`) | `EDA` (`eda_analysis`) | `KPI & Diagnostic` (`kpi_engine`, `diagnostic_analysis`).

**Lời dẫn:**
> "Tất cả năng lực trình bày trên slide đều được đối chiếu trực tiếp từ thư mục `skills/` và mã nguồn `src/` thực tế trong Workspace:
> Nhóm kỹ năng `data_preparation` đảm nhiệm cả hai phần **Data Quality** (kiểm tra toàn vẹn SHA-256, lược đồ và phát hiện lỗi) và **Data Cleaning** (cách ly lỗi, tách trùng lặp, đối soát dòng và tích hợp danh mục 0 fan-out).
> Skill `eda_analysis` thực hiện thống kê mô tả với `ddof = 1`, khảo sát 87 ngoại lai và phân tích tương quan.
> Hai Skill `kpi_engine` và `diagnostic_analysis` tính chuẩn xác 8 chỉ số KPI, đối chiếu `targets.csv` và phân rã biến động lợi nhuận gộp Quý 3–Quý 4."

**Chuyển tiếp:**
> "Ngay bây giờ, hãy bước vào kết quả thực tế từ dữ liệu năm 2025, mở đầu bằng Data Profiling ở Slide 8."

---

## SLIDE 08 – DATA PROFILING: Phát hiện bất thường ngay từ đầu vào (0:40)
**Hiển thị trên slide:** `48.480` dòng đầu vào | `480` nhóm trùng lặp | `2.880` dòng có lỗi + Biểu đồ phân bố 6 nhóm lỗi.

**Lời dẫn:**
> "Ngay khi nạp 48.480 dòng đầu vào, bước Profiling đã phát hiện hai bất thường quan trọng cần xử lý trước khi phân tích:
> Có đúng **480 nhóm trùng lặp** `record_id` nằm ở `source_B.csv` (không có xung đột nội dung nghiệp vụ) và **2.880 dòng có lỗi** (chiếm 5,94%), phân bổ đều vào đúng 6 nhóm mỗi nhóm 480 dòng như trên biểu đồ: thiếu mã cửa hàng, giảm giá ngoài khoảng [0–1], ngày giao dịch lỗi, đơn giá không hợp lệ, số lượng ≤ 0 và sai mã sản phẩm. Chúng tôi tuyệt đối không tự điền giá trị thiếu."

**Chuyển tiếp:**
> "Từ kết quả Profiling được phê duyệt ở CP1, dữ liệu được làm sạch và đối soát ra sao? Mời xem Slide 9."

---

## SLIDE 09 – DATA CLEANING: Làm sạch có kiểm soát, không mất dấu dữ liệu (0:40)
**Hiển thị trên slide:** Biểu đồ Sankey lớn (`48.480 RAW` → `45.120 CLEAN`, `2.880 QUARANTINE`, `480 DUPLICATES`) + `48.480 = 45.120 + 2.880 + 480` + `"Giữ dữ liệu gốc – cách ly lỗi – đối soát đầy đủ."`

**Lời dẫn:**
> "Biểu đồ Sankey thể hiện trọn vẹn nguyên tắc làm sạch có kiểm soát: từ **48.480 dòng thô**, hệ thống thu được **45.120 dòng sạch** (93,07%) đưa vào `clean.csv`, tách riêng **2.880 dòng lỗi** vào `quarantine.csv` kèm tên tệp nguồn, vị trí dòng và mã lỗi, và tách **480 bản sao dư** vào `duplicates.csv`.
> Phép đối soát `48.480 = 45.120 + 2.880 + 480` khớp tuyệt đối với sai lệch bằng 0. Đặc biệt, hệ thống giữ nguyên cả 3 trạng thái giao dịch (`COMPLETED`, `CANCELLED`, `RETURNED`), bảo toàn 87 giao dịch ngoại lai hợp lệ và đảm bảo 0 fan-out khi tích hợp danh mục."

**Chuyển tiếp:**
> "Khi đưa 45.120 dòng sạch vào phân tích khám phá EDA, tín hiệu rủi ro nào nổi lên rõ rệt nhất? Mời xem Slide 10."

---

## SLIDE 10 – EDA: Rủi ro cận hạn ảnh hưởng đến biên lợi nhuận (0:45)
**Hiển thị trên slide:** `26,13%` giao dịch cận hạn | `25,92%` giảm giá TB cận hạn | `4,94%` biên lợi nhuận cận hạn + Biểu đồ Donut & Scatter lớn.

**Lời dẫn:**
> "Trên tổng số 39.834 giao dịch hoàn tất (`COMPLETED`), biểu đồ Donut bên trái cho thấy có tới **10.410 giao dịch** thuộc nhóm hàng cận hạn (còn ≤ 3 ngày), chiếm **26,13%** toàn chuỗi.
> Để xả nhóm hàng này, mức giảm giá bình quân bị đẩy lên tới **25,92%** – cao gấp hơn 3 lần nhóm hàng tiêu chuẩn trên 3 ngày (chỉ 7,91%). Hệ quả là biên lợi nhuận gộp cả năm của nhóm cận hạn chỉ còn vỏn vẹn **4,94%** so với 23,65% của nhóm tiêu chuẩn.
> Biểu đồ Scatter bên phải minh họa rất rõ mối tương quan âm mạnh (`r = -0,945`): khi giảm giá vượt ngưỡng sâu, nhiều giao dịch rơi thẳng vào vùng lỗ gộp dưới 0%. Lưu ý rằng tương quan này là tín hiệu cảnh báo mạnh chứ chưa kết luận nhân quả đơn lẻ."

**Chuyển tiếp:**
> "Bức tranh đó phản ánh như thế nào vào kết quả tài chính tổng thể năm 2025? Hãy nhìn sang Bảng KPI ở Slide 11."

---

## SLIDE 11 – KPI DASHBOARD: Doanh thu đạt 96,85% mục tiêu (0:45)
**Hiển thị trên slide:** `11,89 tỷ` Doanh thu | `12,27 tỷ` Mục tiêu | `2,32 tỷ` Lợi nhuận gộp | `19,50%` Gross Margin + Biểu đồ Actual vs Target lớn + `"Thiếu 386,21 triệu đồng so với mục tiêu."`

**Lời dẫn:**
> "Tổng kết cả năm 2025 trên 360 ô chỉ tiêu tháng–cửa hàng:
> Doanh thu thực tế đạt **11,89 tỷ đồng** (chính xác `11.885.129.350 VND`) so với mục tiêu **12,27 tỷ đồng** (`12.271.337.479 VND`), đạt **96,85%** kế hoạch – tức **thiếu 386,21 triệu đồng** (`-386.208.129 VND`).
> Giá vốn hàng bán là 9,57 tỷ đồng, mang lại **Lợi nhuận gộp 2,32 tỷ đồng** (`2.317.100.698 VND`) và **Biên lợi nhuận gộp tổng hợp 19,50%** (khác với trung bình biên từng giao dịch là 18,18%; và `Target Gross Profit = N/A` vì `targets.csv` không có mục tiêu lợi nhuận).
> Nhìn vào biểu đồ 12 tháng, vùng tô hồng ở cuối năm cho thấy khoảng cách hụt mục tiêu rõ nhất vào Quý 4."

**Chuyển tiếp:**
> "Vậy điều gì đã thực sự diễn ra giữa Quý 3 và Quý 4? Mời mọi người xem Slide 12."

---

## SLIDE 12 – DIAGNOSTIC: Q4 suy giảm mạnh hơn Q3 (0:45)
**Hiển thị trên slide:** Biểu đồ so sánh Q3 vs Q4 (Doanh thu & Lợi nhuận gộp) + `-14,23%` Doanh thu | `-39,10%` Lợi nhuận gộp | `-6,03 điểm %` Gross Margin + `"Lợi nhuận giảm nhanh hơn doanh thu."`

**Lời dẫn:**
> "So sánh trên cùng phạm vi đồng nhất **30 cửa hàng chung**, thông điệp cốt lõi của phân tích chẩn đoán là: **Lợi nhuận giảm nhanh hơn doanh thu gần 3 lần**.
> Cụ thể, Doanh thu Quý 4 giảm **14,23%** (từ 3,08 tỷ xuống 2,64 tỷ đồng), nhưng vì Giá vốn chỉ giảm 7,70%, **Lợi nhuận gộp đã giảm tới 39,10%** – mất **250,57 triệu đồng** (từ 640,9 triệu xuống 390,3 triệu đồng). Biên lợi nhuận gộp rơi mạnh **6,03 điểm phần trăm**, từ 20,80% xuống còn 14,77%."

**Chuyển tiếp:**
> "Khi phân rã mức giảm 250,57 triệu đồng này theo từng chiều độc lập, 3 điểm nóng nào hiện ra rõ nhất? Xin mời xem Slide 13."

---

## SLIDE 13 – BUSINESS INSIGHTS: Ba điểm nóng cần được ưu tiên (0:45)
**Hiển thị trên slide:** 3 khối lớn — `01. PHONE: 17,56%` | `02. NAM: 18,70%` | `03. NEAR EXPIRY: 4,94%`.

**Lời dẫn:**
> "Phân rã biến động lợi nhuận gộp theo từng chiều độc lập (sai lệch đối soát = 0 trên mọi chiều, tuyệt đối không cộng gộp giữa các chiều) chỉ rõ **3 điểm nóng ưu tiên hàng đầu**:
> Thứ nhất là kênh **PHONE** với Gross Margin cả năm chỉ **17,56%** – thấp nhất trong 3 kênh (so với STORE 20,44% và APP 20,37%) – và riêng Quý 4 đã đóng góp tới **-189,11 triệu đồng** (75,5% mức giảm toàn chuỗi).
> Thứ hai là khu vực **NAM** với Gross Margin cả năm thấp nhất 3 vùng là **18,70%** (so với BAC 19,93% và TRUNG 19,85%) và giảm **-117,08 triệu đồng** tại Quý 4 (cùng ngành hàng Rau củ VEGETABLE giảm -100,38 triệu).
> Thứ ba là nhóm **NEAR EXPIRY** với biên lợi nhuận cả năm chỉ **4,94%** và riêng Quý 4 đã chuyển sang lỗ gộp **-1,08%** (`-6,65 triệu đồng`) khi mức chiết khấu trung bình tăng lên 29,22%."

**Chuyển tiếp:**
> "Từ 3 điểm nóng có bằng chứng rất sắc nét này, chúng tôi đề xuất 2 hành động ưu tiên cho nhà quản lý ở Slide 14."

---

## SLIDE 14 – ACTION PLAN: Hai hành động ưu tiên cho nhà quản lý (0:45)
**Hiển thị trên slide:** 2 cột — `Tối ưu giảm giá nhóm cận hạn` & `Rà soát hiệu quả kênh PHONE` (`ACTION → OWNER → KPI`).

**Lời dẫn:**
> "Hai hành động được thiết kế tinh gọn, rõ người chịu trách nhiệm và rõ chỉ số đo lường, không tự bịa mục tiêu phần trăm khi chưa có cơ sở ngân sách:
> **Hành động 1 – Tối ưu giảm giá nhóm cận hạn:** Quản lý ngành hàng và Vận hành xây dựng khung giảm giá phân tầng theo từng mốc ngày còn hạn (3–2–1–0 ngày), kèm cơ chế cảnh báo ngăn bán dưới giá vốn; theo dõi sát GM cận hạn, lợi nhuận gộp và tỷ lệ bán trước hạn. *Lưu ý giới hạn:* hiện chưa có dữ liệu tồn kho và nhật ký hủy/hỏng nên cần đánh giá song song chi phí hủy hàng ở giai đoạn sau.
> **Hành động 2 – Rà soát hiệu quả kênh PHONE:** Quản lý kênh bán và Ngành hàng kiểm tra toàn diện bảng giá, cơ cấu sản phẩm, chính sách chiết khấu và quy trình bán hàng trên kênh PHONE (đồng thời rà soát vùng NAM và ngành Rau củ); theo dõi GM theo kênh, lợi nhuận gộp và giá trị đơn hàng trung bình. *Lưu ý giới hạn:* không kết luận nguyên nhân nhân quả chỉ từ tương quan hay tỷ trọng đóng góp."

**Chuyển tiếp:**
> "Và đó là toàn bộ hành trình từ dữ liệu thô đến quyết định kinh doanh. Xin mời đến với Slide cuối cùng."

---

## SLIDE 15 – CLOSING: FROM DATA TO DECISIONS (0:45 + Demo)
**Hiển thị trên slide:** `FROM DATA TO DECISIONS.` | `Reliable Data` | `Smart Analytics` | `Better Decisions` | `FRESHFOOD ANALYTICS AGENT`.

**Lời dẫn:**
> "Khép lại phần trình bày, **FRESHFOOD ANALYTICS AGENT** mang lại ba giá trị nền tảng: **Reliable Data** với dữ liệu sạch đối soát 100%, **Smart Analytics** với tính toán Python xác định và 5 checkpoint kiểm soát con người, để hướng tới **Better Decisions** – những quyết định kinh doanh dựa trên bằng chứng minh bạch.
> Chúng tôi cũng nhấn mạnh minh bạch giới hạn dữ liệu hiện tại: bộ dữ liệu năm 2025 chưa có snapshot tồn kho, dữ liệu nhập hàng và nhật ký hủy/hỏng, nên hệ thống không tuyên bố tính được vòng quay tồn kho hay tỷ lệ hao hụt vật lý.
> Ngay sau đây, tôi xin chuyển sang phần **Demo trực tiếp** trên giao diện ứng dụng Streamlit (`localhost:8501`) để trình diễn quy trình từ tiếp nhận dữ liệu, phê duyệt CP1–CP5 đến xuất Báo cáo Word điều hành. Xin trân trọng cảm ơn thầy/cô và các anh chị!"
