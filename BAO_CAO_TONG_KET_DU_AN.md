# 🎤 TÀI LIỆU THUYẾT TRÌNH & KỊCH BẢN DEMO — LÁ CHẮN SỐ (ANTISCAM AI)
### Trọng tâm: Kiến trúc Backend & Frontend • Cơ chế RAG • Ưu điểm Tác vụ lúc Kiểm thử • Lợi ích Chức năng • Mã QR

> **Mục đích tài liệu:** Dùng trực tiếp để dàn ý Slide PowerPoint/Canva và làm **kịch bản nói + thao tác demo thực tế** trên ứng dụng trong buổi thuyết trình (thời lượng dự kiến **8–10 phút**).

---

## SLIDE 1 — Giới Thiệu Ứng Dụng & Kiến Trúc Backend ↔ Frontend *(~1 phút)*

### Ý chính đưa lên Slide
- **Lá Chắn Số (AntiScam AI):** Trợ lý phòng chống lừa đảo trực tuyến đa phương thức (tin nhắn, đường link, biên lai chuyển khoản, mô phỏng tình huống và cấp cứu khẩn cấp).
- **Kiến trúc Client–Server tách biệt 3 tầng:**
  - **Frontend (`frontend/`, cổng `3000`):** Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v4.
  - **REST API Gateway (`backend/api/server.py`, cổng `8000`):** Starlette + Uvicorn ASGI cung cấp **8 endpoints** chuẩn REST.
  - **AI Core (`backend/`):** Pipeline đa tầng (URL → RAG → Gemini Model Racing → Dynamic Scorer → Omni-Learn) & Pháp y số ảnh 2 lớp.

![Sơ đồ luồng tương tác hệ thống](./so_do_tuong_tac_tinh_gian.png)

### Gợi ý lời nói thuyết trình
> *"Thay vì dùng một giao diện đơn khối như Streamlit ban đầu, nhóm đã tách hẳn ứng dụng thành **Frontend Next.js 15** và **Backend REST API Starlette/Uvicorn**. Nhờ đó giao diện phản hồi tức thì không bị tải lại trang, còn toàn bộ lõi AI Python phía sau có thể xử lý đa luồng, dễ kiểm thử và dễ mở rộng về sau."*

---

## SLIDE 2 — Chức Năng Tầng Backend & Lõi Xử Lý AI *(~1.5 phút)*

### Ý chính đưa lên Slide
1. **8 REST API Endpoints (`backend/api/server.py`):**
   - `/api/health` (kiểm tra kết nối & API key) • `/api/analyze` (phân tích tin nhắn/link/ảnh)
   - `/api/fake-bill/analyze` & `/api/fake-bill/sample/{type}` (giám định bill 2 lớp)
   - `/api/game/scenarios` & `/api/game/evaluate` (15 kịch bản × 3 lượt, Trọng tài AI)
   - `/api/library` (kho cảnh báo tách nguồn) • `/api/emergency` (cấp cứu 15 phút & 7 hotline).
2. **Xử lý thông minh & chịu lỗi cao:**
   - **Quét URL kỹ thuật (`extract_and_analyze_urls`):** Bắt tên miền rủi ro (`.xyz`, `.top`), link rút gọn, thiếu `HTTPS`.
   - **Model Racing đa luồng (`semantic_analyzer.py`):** Chạy song song 3 model Gemini (`3.1-flash-lite`, `3.5-flash`, `3.7-flash`) qua `ThreadPoolExecutor` — lấy kết quả JSON hợp lệ nhanh nhất.
   - **Fallback ngoại tuyến (`dynamic_scorer.py`):** Tự động chấm điểm cục bộ (hỗ trợ cả tiếng Việt không dấu & teencode) khi mất mạng hoặc hết API key.
   - **Giám định bill 2 lớp (`fake_bill_detector.py`):** Lớp 1 (bố cục/font/ngày) + Lớp 2 (EXIF, chữ ký nhị phân `C2PA/ChatGPT/OpenAI/Photoshop/Canva`, cường độ cạnh & bão hòa HSV) dùng **Singleton Vision Client (`timeout=15s`)** để tăng tốc độ phản hồi.

### Gợi ý lời nói thuyết trình
> *"Điểm mạnh nhất ở Backend là **không phụ thuộc mù quáng vào một lời gọi LLM duy nhất**. Khi kiểm tra tin nhắn, hệ thống đua 3 model Gemini song song để lấy tốc độ nhanh nhất; nếu mất mạng hoặc hết quota, bộ `Dynamic Scorer` cục bộ tự động tiếp quản ngay nên app không bao giờ bị chết khi demo hay sử dụng thực tế."*

---

## SLIDE 3 — Cơ Chế RAG & Tự Học Omni-Learn (Điểm Nhấn AI) *(~1.5 phút)*

### Ý chính đưa lên Slide
```mermaid
flowchart LR
    Q["Tin nhắn nghi ngờ<br/>của người dùng"] --> R1["1. Truy xuất (Retrieve)<br/>FAISS + MiniLM Vector<br/>(+ Fallback lọc stopwords)"]
    KB[("Kho tri thức<br/>20 bài báo chính thống<br/>Bộ Công an / Bộ TT&TT")] --> R1
    R1 -->|"Lọc bỏ Mẫu an toàn"| AUG["2. Bơm ngữ cảnh (Augment)<br/>Chèn thủ đoạn & nguồn báo<br/>vào Prompt"]
    AUG --> GEN["3. Suy luận (Generate)<br/>Gemini Model Racing<br/>-> JSON 6 trường chuẩn"]
    GEN --> OUT["Kết quả có dẫn nguồn<br/>+ Tự học Omni-Learn"]
```

### Tại sao dùng RAG trong Lá Chắn Số? (So sánh trực quan)

| Tiêu chí | Chỉ dùng LLM thuần | Kết hợp cơ chế RAG trong Lá Chắn Số |
|---|---|---|
| **Độ tin cậy & bằng chứng** | Dễ suy diễn chung chung, không có nguồn kiểm chứng | **Đối chiếu đúng bài báo chính thống** (Cục ATTT, Bộ Công an, VnExpress...) và gắn link đọc gốc |
| **Cập nhật thủ đoạn mới** | Phải chờ hãng train lại model rất lâu | Chỉ cần thêm bản ghi vào `scam_knowledge.json` hoặc tự tích lũy qua **Omni-Learn** |
| **Chống báo động giả** | Có thể gán nhầm bài cảnh báo cho tin nhắn bình thường | `retriever.py` lọc stopwords tiếng Việt & loại bỏ *"Mẫu an toàn"*, tách riêng nguồn **Chính thống** vs **AI tự học** |

### Gợi ý lời nói thuyết trình
> *"Với bài toán chống lừa đảo, người dùng — đặc biệt là người lớn tuổi — sẽ không tin nếu AI chỉ nói suông 'đây là lừa đảo'. Cơ chế **RAG** giúp hệ thống truy xuất đúng vụ việc thực tế trong kho 20 bài báo chính thống bằng vector **FAISS + MiniLM**, bơm vào ngữ cảnh cho Gemini phân tích rồi trả về kèm **bài báo đối chiếu**. Nhờ vậy vừa chống ảo giác AI, vừa tăng sức thuyết phục."*

---

## SLIDE 4 — Chức Năng Tầng Frontend (Next.js 15) & Trải Nghiệm Người Dùng *(~1 phút)*

### Ý chính đưa lên Slide
- **4 màn hình chuyên biệt, chuyển trang mượt không reload:**
  1. **Kiểm tra tin nhắn & link (`/`):** Ô nhập ở ngay đầu trang, đồng hồ bán nguyệt `RiskGauge.tsx` (`0–100`), tô sáng từ khóa nguy hiểm, lưu phiên trong `sessionStorage`.
  2. **Soi bill giả (`/fake-bill`):** Chọn mẫu demo / kéo-thả ảnh, bấm **Kiểm tra ngay**, Lightbox phóng to soi chi tiết.
  3. **Đấu trường lừa đảo (`/game`):** 15 tình huống × 3 lượt đối thoại, Trọng tài AI chấm điểm, lưu tiến độ `localStorage`.
  4. **Thư viện cảnh báo (`/library`):** Tách nguồn chính thống / AI tự học, tìm kiếm live search, tổng đài 156/5656 & 4 nguyên tắc vàng.
- **Thiết kế cho cả người trẻ lẫn người lớn tuổi:**
  - **Light / Dark Mode** (*Warm Charcoal* & *Furrow Stone*) nhận diện OS, chống nháy **Zero-FOUC**.
  - **Chữ to, dễ đọc (`115% / 130% / 145%`)** phản hồi **tức thì `0ms`** bằng đơn vị `rem`, không vỡ bố cục.
  - **Mobile Responsive:** Sidebar tự gọn thành Menu trượt, khung nhập xếp hàng rộng rãi dễ bấm trên điện thoại.

---

## SLIDE 5 — Demo Kiểm Thử Trực Tiếp & Ưu Điểm Từng Tác Vụ (Phần 1) *(~2 phút)*

### Tác vụ 1: Kiểm tra tin nhắn lừa đảo trên trang chủ (`/`)
- **Thao tác demo:** Bấm nút **Dán nhanh** (hoặc chọn 1 chạm thẻ *"Giả danh ngân hàng khóa thẻ"* / gõ từ khóa rồi nhấn `Tab`).
- **Kết quả hiển thị:** Đồng hồ `RiskGauge` quay lên mức **Nguy cơ cao** (`78/100`), hiện cảnh báo kỹ thuật tên miền `.xyz` & thiếu HTTPS, bẫy tâm lý, khuyến nghị hành động + nút **Mở quy trình cấp cứu 15 phút**, và bài báo RAG đối chiếu.
- **Ưu điểm khi kiểm thử & sử dụng:**
  - Thao tác kiểm thử mất **1 cú click** (không tốn thời gian gõ lại kịch bản dài khi thuyết trình).
  - Nút **Sao chép cảnh báo** giúp người trẻ gửi ngay tóm tắt cảnh báo qua Zalo để cản người thân kịp thời.

### Tác vụ 2: Kiểm chứng tin nhắn an toàn (Chống báo động giả)
- **Thao tác demo:** Bấm thẻ *"Tin nhắn sinh hoạt an toàn"*.
- **Kết quả hiển thị:** Điểm thấp (`12/100 — An toàn`), nhãn tự chuyển sang **tông xanh lá dịu**, nút đổi thành **Sao chép kết quả**, khối phân tích tự giãn đều 100% chiều ngang.
- **Ưu điểm khi kiểm thử:** Chứng minh trước giảng viên rằng hệ thống **phân biệt rạch ròi** tin thật – tin giả chứ không gán nhãn lừa đảo bừa bãi.

### Tác vụ 3: Giám định biên lai chuyển khoản (`/fake-bill`)
- **Thao tác demo:** Chọn **Mẫu bill giả** → bấm nút **Kiểm tra ngay** → bấm **Phóng to (Lightbox)** để soi → chuyển sang **Mẫu bill thật** và kiểm tra lại.
- **Ưu điểm khi kiểm thử & sử dụng:**
  - Cơ chế **chỉ gọi API khi bấm "Kiểm tra ngay"** giúp tránh bắn request thừa khi mới mở trang, tiết kiệm quota Gemini.
  - Hiện rõ **mức độ rủi ro** và bằng chứng pháp y số 2 lớp (chữ ký `C2PA/ChatGPT`, cường độ cạnh, màu HSV) nên người xem hiểu ngay *vì sao* bill đó giả.

---

## SLIDE 6 — Demo Kiểm Thử Trực Tiếp & Ưu Điểm Từng Tác Vụ (Phần 2) *(~1.5 phút)*

### Tác vụ 4: Thực hành trên Đấu trường lừa đảo (`/game`)
- **Thao tác demo:** Chọn 1 tình huống (VD: *CTV Shopee đánh giá 5 sao*) → chọn 1 trong 3 phương án phản xạ (A / B / C) ở từng lượt.
- **Ưu điểm khi kiểm thử & sử dụng:** Thao tác chạm 1 lần cực dễ cho cả người lớn tuổi lẫn trẻ nhỏ; Trọng tài AI chấm điểm ngay (`+30 điểm`), giải thích tại sao đúng/sai và lưu lịch sử điểm cao nhất vào `localStorage` — giúp người dùng **"tiêm vắc-xin tâm lý"** trước khi gặp kẻ lừa đảo thật.

### Tác vụ 5: Tra cứu Thư viện cảnh báo (`/library`)
- **Thao tác demo:** Chuyển tab *Bài báo chính thống (20)* / *AI tự học*, gõ từ khóa `vneid` vào ô tìm kiếm.
- **Ưu điểm:** Lọc kết quả tức thì theo từ khóa và tách bạch nguồn tin chính thống để người dùng yên tâm đối chiếu.

### Tác vụ 6: Trợ năng & Cấp cứu Giờ Vàng (Điểm cộng lớn khi thuyết trình)
- **Thao tác demo:** Bật công tắc **Chữ to, dễ đọc (130%–145%)**, chuyển **Chế độ Sáng / Tối**, rồi bấm nút đỏ **Tôi lỡ bị lừa**.
- **Ưu điểm:**
  - Chữ phóng to **ngay lập tức 0ms** không hề reload hay tràn màn hình — chứng minh sản phẩm thực sự nghĩ cho người cao tuổi.
  - Bảng **Cấp cứu Giờ Vàng** ghim sẵn quy trình 15 phút đầu và **7 hotline ngân hàng + Cục A05** gắn sẵn `tel:` gọi 1 chạm.

---

## SLIDE 7 — Tổng Hợp Lợi Ích Thực Tế Của Các Chức Năng Có Sẵn *(~1 phút)*

| Chức năng có sẵn | Lợi ích cốt lõi mang lại cho người dùng |
|---|---|
| **Kiểm tra tin nhắn & link + RAG** | Phát hiện nhanh dấu hiệu lừa đảo trong vài giây, có điểm số `0–100` và **dẫn nguồn báo chính thống** để người dùng tin tưởng làm theo |
| **Soi biên lai 2 lớp (Pixel + Vision)** | Bảo vệ chủ shop, người bán hàng online và người dân trước làn sóng **bill chuyển khoản giả bằng AI/Photoshop** |
| **Đấu trường lừa đảo (15 kịch bản)** | Biến kiến thức khô khan thành thực hành đối thoại thực tế — **phòng ngừa chủ động** cho học sinh, sinh viên và người lớn tuổi |
| **Cấp cứu Giờ Vàng 15 phút (SOS)** | Giữ bình tĩnh và hành động đúng thứ tự (khóa thẻ → ngắt mạng → trình báo A05) để **giảm thiểu tối đa thiệt hại tài chính** |
| **Thư viện + Chữ to + Light/Dark + Fallback Offline** | Ai cũng dùng được (từ Gen Z tới người cao tuổi), dùng mượt trên cả điện thoại lẫn máy tính, và **luôn hoạt động kể cả khi offline** |

---

## SLIDE 8 — Kết Luận, Bộ Mã QR Quét Nhanh & Chuẩn Bị Hỏi Đáp *(~1 phút)*

### Quét mã QR trực tiếp trên Slide

| Kho Mã Nguồn GitHub | Cổng Cảnh Báo Quốc Gia | Hotline Cục A05 (Gọi 1 chạm) | Web App Demo |
| :---: | :---: | :---: | :---: |
| ![QR GitHub](https://api.qrserver.com/v1/create-qr-code/?size=160x160&margin=6&data=https%3A%2F%2Fgithub.com%2FGryffinDor-19%2FAnti-Scam-AI) | ![QR CanhBao](https://api.qrserver.com/v1/create-qr-code/?size=160x160&margin=6&data=https%3A%2F%2Fcanhbao.khonggianmang.vn) | ![QR Hotline A05](https://api.qrserver.com/v1/create-qr-code/?size=160x160&margin=6&data=tel%3A0692348560) | ![QR Demo](https://api.qrserver.com/v1/create-qr-code/?size=160x160&margin=6&data=http%3A%2F%2Flocalhost%3A3000) |
| `github.com/GryffinDor-19/Anti-Scam-AI` | `canhbao.khonggianmang.vn` | `tel:0692348560` | `http://localhost:3000` |

### 3 Câu Hỏi Phản Biện Thường Gặp & Cách Trả Lời Ngắn Gọn
1. **"Nếu hết API Key Gemini hoặc mất mạng thì hệ thống có dùng được không?"**
   - **Trả lời:** *Có.* Cả 2 luồng chính đều có fallback cục bộ: tin nhắn chuyển sang `Dynamic Scorer` (chấm đa tiêu chí, hỗ trợ tiếng Việt không dấu/teencode), còn soi bill chuyển sang bộ pháp y số ảnh `EXIF/C2PA/Pixel` bằng Pillow.
2. **"RAG trong hệ thống khác gì tìm kiếm từ khóa thông thường?"**
   - **Trả lời:** `RAGCaseMatcher` dùng embedding **MiniLM + FAISS** để hiểu ngữ nghĩa (kể cả khi kẻ lừa đảo đổi cách diễn đạt), sau đó mới fallback về từ khóa đã lọc stopwords và loại bỏ mẫu an toàn — rồi bơm nội dung bài báo vào Prompt để AI lập luận có căn cứ.
3. **"Tại sao phải chuyển từ Streamlit sang Next.js 15?"**
   - **Trả lời:** Streamlit chạy lại toàn bộ script Python mỗi lần người dùng bấm nút (dễ giật, khó làm giao diện mobile và trợ năng tức thì). Chuyển sang Next.js 15 + Starlette REST API giúp tách biệt Frontend/Backend, phản hồi `0ms` cho Light/Dark & Chữ to, lưu phiên mượt và đạt **0 lỗi Console / 0 lỗi API** khi kiểm thử E2E.
