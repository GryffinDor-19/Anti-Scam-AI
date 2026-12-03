"""
AntiScam Pipeline: Nhạc trưởng điều phối chuỗi phòng thủ AI (Bỏ Fast Filter, chạy thẳng RAG + Gemini).
Phụ trách: Mảng 2 - Cổng điều phối & Chuẩn hóa (TV1)
"""

import os  # Thư viện thao tác hệ thống và đường dẫn thư mục
import sys  # Thư viện quản lý đường dẫn import module của Python
import re  # Thư viện biểu thức chính quy (Regex) để tìm kiếm đường link trong văn bản
import json  # Thư viện đọc và ghi file dữ liệu JSON
from urllib.parse import urlparse  # Hàm tách tên miền (domain) từ đường link
from typing import Dict, Any, Optional  # Khai báo kiểu dữ liệu cho các tham số và giá trị trả về

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))  # Lấy đường dẫn thư mục hiện tại (gateway)
BACKEND_DIR = os.path.dirname(CURRENT_DIR)  # Lấy đường dẫn thư mục backend
ROOT_DIR = os.path.dirname(BACKEND_DIR)  # Lấy đường dẫn thư mục gốc dự án

for p in [CURRENT_DIR, BACKEND_DIR, ROOT_DIR]:  # Duyệt qua 3 thư mục cốt lõi
    if p not in sys.path:  # Kiểm tra nếu thư mục chưa có trong đường dẫn tìm kiếm
        sys.path.insert(0, p)  # Thêm vào đầu sys.path để tránh lỗi ImportError


def extract_and_analyze_urls(text: str) -> dict:  # Định nghĩa hàm quét và phân tích dấu hiệu rủi ro của đường link
    url_pattern = r'(https?://[^\s]+|www\.[^\s]+|\b[a-zA-Z0-9-]+\.(?:com|vn|net|org|xyz|top|vip|cc|tk|ml|ga|cf|info|click|online)\b[^\s]*)'  # Regex bắt cả link có http/www lẫn tên miền trần như q66kpa.top
    urls = re.findall(url_pattern, text)  # Trích xuất danh sách tất cả đường link có trong tin nhắn

    domains = []  # Tạo danh sách rỗng để lưu các tên miền tách được
    warnings = []  # Tạo danh sách rỗng để lưu các cảnh báo kỹ thuật về link
    suspicious_tlds = ('.xyz', '.top', '.vip', '.cc', '.tk', '.ml', '.ga', '.cf')  # Các đuôi tên miền giá rẻ hay dùng để lừa đảo
    shorteners = ('bit.ly', 'tinyurl.com', 't.co', 'goo.gl', 'shorturl.at')  # Các dịch vụ rút gọn link hay dùng để che giấu đích đến

    for url in urls:  # Lặp qua từng đường link tìm được
        full_url = url if url.startswith('http') else f'https://{url}'  # Bổ sung https:// để urlparse tách đúng tên miền
        parsed = urlparse(full_url)  # Phân tách cấu trúc URL thành giao thức, tên miền, đường dẫn
        domain = parsed.netloc.lower()  # Lấy tên miền chính và chuyển thành chữ thường

        if domain:  # Kiểm tra nếu tách được tên miền hợp lệ
            domains.append(domain)  # Lưu tên miền để đưa vào từ khóa cho RAG học
            if any(domain.endswith(tld) for tld in suspicious_tlds):  # Kiểm tra tên miền có dùng đuôi lạ không
                warnings.append(f"Tên miền {domain} dùng đuôi lạ, hay gặp trong lừa đảo")  # Thêm cảnh báo đuôi tên miền
            if any(short in domain for short in shorteners):  # Kiểm tra có phải link rút gọn không
                warnings.append(f"Link rút gọn ({domain}) có nguy cơ che giấu trang độc hại")  # Thêm cảnh báo link rút gọn
            if url.lower().startswith('http://'):  # Chỉ cảnh báo thiếu HTTPS nếu link gốc người dùng gửi thực sự bắt đầu bằng http://
                warnings.append(f"Link {domain} không có bảo mật HTTPS")  # Thêm cảnh báo thiếu HTTPS

    return {"urls": urls, "domains": list(set(domains)), "warnings": warnings}  # Trả về link, tên miền không trùng và cảnh báo


# 1. Nạp Lớp RAG: Knowledge Retriever (TV2)
try:  # Thử import hàm tìm kiếm bài báo RAG theo đường dẫn ngắn
    from knowledge.retriever import find_matching_article  # Nạp hàm đối soát kho dữ liệu RAG
except ImportError:  # Nếu lỗi đường dẫn thì thử nạp từ thư mục gốc
    from backend.knowledge.retriever import find_matching_article  # Nạp hàm đối soát RAG từ backend

# 2. Nạp Lớp AI: Semantic Analyzer (TV1 - Gemini & Multimodal Engine)
try:
    from backend.engines.semantic_analyzer import analyze_scam_content
except ImportError:
    try:
        from engines.semantic_analyzer import analyze_scam_content
    except ImportError:
        try:
            from modules.semantic_analyzer import analyze_scam_content
        except ImportError:
            from backend.modules.semantic_analyzer import analyze_scam_content

# 3. Nạp bộ chuẩn hóa Response Formatter
from .response_formatter import format_scam_response  # Nạp hàm đóng gói JSON chuẩn 6 trường


class AntiScamPipeline:  # Lớp điều phối chính của hệ thống (hỗ trợ đa phương thức: chữ, link, ảnh)
    """
    Chuỗi xử lý phòng thủ AI trực tiếp:
    Bước 1: Quét & phân tích cấu trúc URL
    Bước 2: RAG Retriever - Bốc bài báo chính thống từ Cục ATTT
    Bước 3: Semantic LLM - Gemini phân tích chữ, link và hình ảnh
    Bước 4: Auto-Learn - Tự động học kịch bản & tên miền mới
    """

    def __init__(self):  # Hàm khởi tạo Pipeline
        pass  # Không còn khởi tạo FastFilter nữa

    def execute(
        self,
        user_text: str = "",
        api_key: Optional[str] = None,
        image_bytes: Optional[bytes] = None,
        image_mime: str = "image/jpeg",
        history: Optional[list] = None,  # Thêm tham số lịch sử hội thoại
    ) -> Dict[str, Any]:
        clean_text = (user_text or "").strip()
        if not clean_text and not image_bytes:
            return format_scam_response({
                "risk_score": 0,
                "threat_level": "An toàn",
                "detected_tactic": "Không có nội dung",
                "explanation": "Vui lòng nhập tin nhắn, đường link hoặc tải ảnh cần kiểm tra.",
                "psychological_traps": ["Không phát hiện dấu hiệu thao túng tâm lý"],
                "action_recommendations": ["Nhập nội dung hoặc tải ảnh nghi vấn để thẩm định."]
            })

        # BƯỚC 1: QUÉT & PHÂN TÍCH CẤU TRÚC LINK
        url_info = extract_and_analyze_urls(clean_text) if clean_text else {"urls": [], "domains": [], "warnings": []}

        # BƯỚC 2: ĐỐI SOÁT BÀI BÁO CHÍNH THỐNG (RAG Retriever)
        matched_article = find_matching_article(clean_text) if clean_text else None

        # GHÉP BỐI CẢNH ĐOẠN CHAT TRƯỚC ĐÓ (NẾU NGƯỜI DÙNG ĐANG TRẢ LỜI BỔ SUNG)
        enriched_text = clean_text
        if history and len(history) > 0:
            history_lines = []
            for h in history[-4:]:  # Lấy 4 lượt gần nhất cho gọn
                role_label = "Người dùng gửi trước đó" if h.get("role") == "user" else "Trợ lý đã phân tích"
                history_lines.append(f"- {role_label}: {h.get('content', '')}")
            context_block = "\n".join(history_lines)
            enriched_text = (
                f"[Bối cảnh đoạn hội thoại trước đó trong cùng phiên kiểm tra:\n{context_block}]\n"
                f"Phản hồi/thông tin bổ sung mới nhất của người dùng: \"{clean_text}\"\n"
                f"(Hãy kết hợp bối cảnh trên với thông tin bổ sung mới nhất này để thẩm định lại mức độ rủi ro cho sát thực tế, tránh đánh giá rời rạc)."
            )

        if url_info["warnings"]:
            hint = " | ".join(url_info["warnings"])
            enriched_text = f"{enriched_text}\n[Cảnh báo kỹ thuật từ hệ thống: {hint}]"

        # BƯỚC 3: PHÂN TÍCH NGỮ NGHĨA, LINK & HÌNH ẢNH
        ai_result = analyze_scam_content(
            user_text=enriched_text,
            rag_article=matched_article,
            api_key=api_key,
            image_bytes=image_bytes,
            image_mime=image_mime
        )

        # BƯỚC 4: ĐÓNG GÓI CHUẨN HÓA 6 TRƯỜNG DỮ LIỆU
        final_response = format_scam_response(ai_result)  # Chuẩn hóa kết quả đầu ra theo hợp đồng JSON

        # BƯỚC 5 (BỌC THÉP): TỰ ĐỘNG HỌC MỌI THỨ CHƯA BIẾT (OMNI-LEARNING)
        risk_score = final_response.get("risk_score", 0)  # Lấy điểm rủi ro AI vừa chấm
        tactic = final_response.get("detected_tactic", "")  # Lấy tên thủ đoạn AI vừa trả về
        error_tactics = ("Lỗi kết nối AI", "Hệ thống AI đang bận")  # Các nhãn lỗi không được phép lưu vào kho tri thức
        # Chỉ học khi có văn bản, không phải câu trả lời nối tiếp rời rạc, AI không lỗi và kết quả rõ ràng
        is_valid_to_learn = (
            bool(clean_text)
            and not (history and len(history) > 0)
            and (tactic not in error_tactics)
            and (risk_score <= 15 or risk_score >= 75)
        )

        if not matched_article and is_valid_to_learn:  # Chỉ lưu học mới khi kho RAG chưa có và mẫu đủ độ tin cậy
            try:  # Bọc try-except để lỗi ghi file không làm sập giao diện web
                data_dir = os.path.join(BACKEND_DIR, "data")  # Xác định đường dẫn thư mục data
                knowledge_path = os.path.join(data_dir, "scam_knowledge.json")  # Xác định đường dẫn file JSON tri thức

                if not os.path.exists(data_dir):  # Kiểm tra nếu thư mục data chưa tồn tại
                    os.makedirs(data_dir)  # Tự động tạo mới thư mục data

                db = []  # Khởi tạo danh sách dữ liệu cũ
                if os.path.exists(knowledge_path):  # Nếu file JSON đã tồn tại
                    with open(knowledge_path, "r", encoding="utf-8") as f:  # Mở file ở chế độ đọc UTF-8
                        try:  # Thử đọc dữ liệu JSON
                            db = json.load(f)  # Nạp toàn bộ danh sách bài báo hiện có
                        except Exception:  # Nếu file rỗng hoặc lỗi cấu trúc
                            db = []  # Khởi tạo lại danh sách rỗng

                is_scam = risk_score >= 50  # Xác định mẫu là lừa đảo nếu điểm >= 50
                prefix = "🚨 Mẫu lừa đảo" if is_scam else "✅ Mẫu an toàn"  # Gắn nhãn tiền tố tương ứng

                text_keywords = [w for w in clean_text.lower().split() if len(w) > 3][:8]  # Tách tối đa 8 từ khóa từ clean_text
                combined_keywords = list(set(text_keywords + url_info["domains"]))  # Gộp từ khóa chữ với tên miền link và lọc trùng

                new_item = {  # Tạo khối dữ liệu kiến thức mới
                    "id": len(db) + 1,  # Tự động tăng ID
                    "title": f"{prefix}: {final_response.get('detected_tactic', 'Phân tích mới')}",  # Tiêu đề kèm nhãn phân loại
                    "source": "Hệ thống tự học toàn diện (Omni-Learn)",  # Ghi nhận nguồn tự học
                    "url": url_info["urls"][0] if url_info["urls"] else "",  # Lưu đường link đầu tiên nếu có
                    "category_name": final_response.get('detected_tactic', 'Giao tiếp thông thường'),  # Lưu tên nhóm thủ đoạn
                    "summary": final_response.get('explanation', ''),  # Lưu phần giải thích chi tiết của AI
                    "keywords": combined_keywords  # Lưu danh sách từ khóa đã bao gồm tên miền (domain)
                }

                db.append(new_item)  # Thêm bản ghi mới vào cuối danh sách

                with open(knowledge_path, "w", encoding="utf-8") as f:  # Mở file JSON ở chế độ ghi đè
                    json.dump(db, f, ensure_ascii=False, indent=4)  # Lưu lại toàn bộ dữ liệu giữ nguyên tiếng Việt

                print(f"\n[AUTO-LEARN] ✅ Đã học kịch bản mới và lưu vào: {knowledge_path}\n")  # In thông báo thành công ra Terminal

            except Exception as e:  # Nếu có lỗi trong quá trình lưu dữ liệu
                print(f"\n[AUTO-LEARN] ❌ LỖI LƯU DATA: {e}\n")  # In chi tiết lỗi ra Terminal để dễ kiểm tra

        # BƯỚC 6: TRẢ KẾT QUẢ VỀ CHO WEB
        return final_response  # Trả về kết quả JSON chuẩn cho giao diện Streamlit


pipeline_instance = AntiScamPipeline()  # Khởi tạo sẵn 1 thực thể Pipeline dùng chung (Singleton)


def run_pipeline(
    user_text: str = "",
    api_key: Optional[str] = None,
    image_bytes: Optional[bytes] = None,
    image_mime: str = "image/jpeg",
    history: Optional[list] = None,  # Thêm tham số history
) -> Dict[str, Any]:
    """Hàm tiện ích gọi nhanh pipeline"""
    return pipeline_instance.execute(
        user_text=user_text,
        api_key=api_key,
        image_bytes=image_bytes,
        image_mime=image_mime,
        history=history,
    )