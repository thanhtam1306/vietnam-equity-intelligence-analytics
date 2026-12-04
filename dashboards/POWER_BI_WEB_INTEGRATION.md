# HƯỚNG DẪN TÍCH HỢP WEB VN30 ANALYTICS VÀO POWER BI (`Dashboard.pbix`)

Tài liệu hướng dẫn gắn ứng dụng Web [decision_support/app.py](file:///c:/vietnam-equity-intelligence-analytics/decision_support/app.py) vào [Dashboard.pbix](file:///c:/vietnam-equity-intelligence-analytics/dashboards/Dashboard.pbix) với cơ chế **đồng bộ Slicer 1 chiều (Power BI → Web)** và **hỏi đáp trực tiếp về cấu trúc Power BI & công thức DAX**.

---

## BƯỚC 1: Nạp 4 DAX Measures tích hợp bằng TMDL View (1 phút)

1. Mở [Dashboard.pbix](file:///c:/vietnam-equity-intelligence-analytics/dashboards/Dashboard.pbix) trên Power BI Desktop.
2. Chuyển sang chế độ **TMDL view** (thanh biểu tượng bên trái).
3. Mở file [web_integration_v2_2.tmdl](file:///c:/vietnam-equity-intelligence-analytics/dashboards/dax/web_integration_v2_2.tmdl), copy toàn bộ nội dung dán vào TMDL view và bấm **Apply**.
4. Kiểm tra trong bảng `_Measures` xuất hiện thư mục **`10. Web DSS Integration`** gồm 4 measures:
   - `[DSS Base URL]`: Mặc định `"https://vn30-analytics.onrender.com"` (đổi sang `"http://localhost:8501"` nếu chỉ test cục bộ).
   - `[DSS Deep-Link URL]`: Tự động ghép bộ lọc Slicer hiện tại (`quarter`, `sector`, `market_cap_tier`, `ticker`).
   - `[DSS Embed HTML]`: Sinh thẻ `<iframe>` gọn (`?embed=1&theme=light&page=tro_ly_web`) cho visual `HTML Content`.
   - `[DSS Sync Context Label]`: Hiển thị ngữ cảnh đang truyền sang Web.

---

## BƯỚC 2: Gắn nút mở nhanh đồng bộ Slicer trên Sidebar & Trang 5 (Chạy được ngay với `localhost`)

Cách này hoạt động 100% ổn định ngay cả khi chạy cục bộ `http://localhost:8501` (không bị sandbox iframe chặn):

1. Khởi chạy Web App cục bộ bằng [run.bat](file:///c:/vietnam-equity-intelligence-analytics/run.bat) hoặc `python -m decision_support.app`.
2. Trên Power BI Desktop (Trang 1–4 và Trang 5 `Chi tiết CP`), chọn **Insert → Buttons → Blank** và đặt ở cuối thanh Sidebar trái:
   - **Style → Text**: `Mở Trợ lý Web ↗`
   - **Action**: Bật **On** → **Type**: `Web URL` → bấm biểu tượng **`fx`** tại ô *Web URL* → chọn Measure **`[DSS Deep-Link URL]`**.
3. Khi bạn chọn Slicer (VD: `2026-Q3` + `Ngân hàng` hoặc đang ở Trang 5 mã `VCB`) rồi `Ctrl + Click` nút này, trình duyệt tự mở đúng ngữ cảnh đã lọc.

---

## BƯỚC 3: Tạo Trang 6 `Trợ lý Phân tích` nhúng trực tiếp bằng `HTML Content`

1. Tạo trang mới đặt tên **`Trợ lý Phân tích`** (hoặc `Web DSS`), copy thanh 4 Slicers từ Trang 1 sang (giữ Sync Slicers) để người dùng lọc trực tiếp ngay trên Trang 6.
2. Ở panel **Visualizations**, bấm dấu `...` → **Get more visuals** → tìm và thêm visual miễn phí **`HTML Content`** (của Daniel Marsh-Patrick, đã chứng nhận trên AppSource).
3. Đặt visual `HTML Content` chiếm toàn bộ vùng nội dung chính của Trang 6, kéo Measure **`[DSS Embed HTML]`** vào mục **Values**.

### Lưu ý quan trọng về HTTPS khi nhúng `iframe`
- Power BI Desktop / Service chạy trong sandbox HTTPS nên có thể chặn `iframe` trỏ tới `http://localhost:8501` (Mixed Content).
- Để khung `iframe` hiển thị mượt trên mọi máy:
  1. **Cách 1 (Khuyên dùng cho Portfolio / chia sẻ)**: Đẩy repo lên GitHub và deploy miễn phí lên Render bằng [render.yaml](file:///c:/vietnam-equity-intelligence-analytics/render.yaml) đã cấu hình sẵn → lấy URL dạng `https://vn30-analytics.onrender.com` dán vào Measure `[DSS Base URL]`.
  2. **Cách 2 (Demo nhanh trên máy cá nhân)**: Chạy `cloudflared tunnel --url http://localhost:8501` để lấy 1 URL `https://*.trycloudflare.com` tạm thời rồi dán vào `[DSS Base URL]`.

---

## BƯỚC 4: Kiểm thử hỏi đáp về Power BI & DAX ngay trên Web

Sau khi mở Web (qua Trang 6 hoặc nút Web URL), bạn có thể gõ trực tiếp trong khung chat:
- *"Tổng quan các trang Power BI Dashboard?"*
- *"Công thức DAX của biểu đồ Tornado Trang 2 tính thế nào?"*
- *"Median P/E trên Trang 4 tính ra sao?"*
- *"Làm sao xem Trang 5 Chi tiết CP (Drill-through)?"*
- *"So sánh VCB, BID và TCB?"* (truy vấn số liệu thực chứng song song).
