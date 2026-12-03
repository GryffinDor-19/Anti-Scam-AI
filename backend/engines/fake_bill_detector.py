"""
Module Thị Giác: Fake Bill Detector - Giám định hóa đơn chuyển khoản ngân hàng giả mạo.
Tích hợp quét dấu vết nhị phân (C2PA/OpenAI), phân tích phổ màu/độ nét (PIL) và Gemini Vision.
Phụ trách: Thành viên 2 (Mô hình Thị giác AI & Giám định)
"""

import io
import os
import re
import json
import queue
import time
import threading
from datetime import datetime
from typing import Dict, Any, Optional, Tuple
from PIL import Image, ExifTags, ImageFilter, ImageStat

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    from google import genai
    from google.genai import types
    HAS_GENAI = True
except ImportError:
    HAS_GENAI = False

_CLIENT_LOCK = threading.Lock()
_CACHED_VISION_CLIENT = None
_CACHED_VISION_KEY: Optional[str] = None


def _get_vision_client(api_key: str):
    """Lấy hoặc khởi tạo Gemini Client dùng chung với timeout và tắt retry chồng chéo."""
    global _CACHED_VISION_CLIENT, _CACHED_VISION_KEY
    with _CLIENT_LOCK:
        if _CACHED_VISION_CLIENT is not None and _CACHED_VISION_KEY == api_key:
            return _CACHED_VISION_CLIENT
        _CACHED_VISION_CLIENT = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=15000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )
        _CACHED_VISION_KEY = api_key
        return _CACHED_VISION_CLIENT


class FakeBillDetector:
    """Module giám định biên lai thanh toán ngân hàng kết hợp metadata, phân tích pixel và thị giác AI"""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY", "")

    def _analyze_pixel_forensics(self, img: Image.Image) -> Dict[str, Any]:
        """Đo cường độ viền nét và độ bão hòa màu để phát hiện ảnh bị AI tái tạo/upscale"""
        rgb_img = img.convert("RGB")

        # 1. Đo cường độ cạnh (AI re-render/upscale thường tạo độ nét gắt bất thường trên toàn ảnh)
        edges = rgb_img.filter(ImageFilter.FIND_EDGES)
        edge_stat = ImageStat.Stat(edges)
        mean_edge_intensity = round(sum(edge_stat.mean) / 3, 2)

        # 2. Đo độ bão hòa màu trung bình (AI sửa bill thường đẩy rực màu xanh chữ tiền và đỏ logo)
        hsv_img = rgb_img.convert("HSV")
        s_channel = hsv_img.split()[1]
        mean_saturation = round(ImageStat.Stat(s_channel).mean[0], 2)

        return {
            "mean_edge_intensity": mean_edge_intensity,
            "mean_color_saturation": mean_saturation
        }

    def _extract_image_metadata(self, img: Image.Image, image_path: str) -> Dict[str, Any]:
        """Trích xuất thông số kỹ thuật, EXIF, chữ ký AI nhị phân và phổ điểm ảnh"""
        width, height = img.size
        file_size_kb = round(os.path.getsize(image_path) / 1024, 2)
        aspect_ratio = round(width / height, 3) if height > 0 else 0

        metadata: Dict[str, Any] = {
            "format": img.format or "Unknown",
            "mode": img.mode,
            "resolution": f"{width}x{height} px",
            "aspect_ratio": aspect_ratio,
            "file_size_kb": file_size_kb,
            "exif_tags": {},
            "software_signatures": [],
            "layout_warnings": [],
            "pixel_forensics": self._analyze_pixel_forensics(img)
        }

        # 1. Đọc EXIF chuẩn
        try:
            exif_data = img.getexif()
            if exif_data:
                for tag_id, value in exif_data.items():
                    tag_name = ExifTags.TAGS.get(tag_id, str(tag_id))
                    val_str = str(value).strip()
                    if len(val_str) <= 200:
                        metadata["exif_tags"][tag_name] = val_str
                    if tag_name in ("Software", "ProcessingSoftware", "HostComputer"):
                        metadata["software_signatures"].append(f"{tag_name}: {val_str}")
        except Exception:
            pass

        # 2. Đọc metadata text trong header ảnh
        if hasattr(img, "info") and isinstance(img.info, dict):
            ignored_keys = {"icc_profile", "exif", "photoshop", "dpi", "jfif", "jfif_version", "jfif_unit", "jfif_density"}
            for key, value in img.info.items():
                if key.lower() not in ignored_keys and not isinstance(value, bytes):
                    val_str = str(value).strip()
                    if len(val_str) <= 200:
                        metadata["exif_tags"][f"info_{key}"] = val_str
                    if any(kw in key.lower() or kw in val_str.lower() for kw in ("software", "photoshop", "canva", "picsart", "gimp", "creator", "openai", "chatgpt")):
                        metadata["software_signatures"].append(f"{key}: {val_str}")

        # 3. Quét chuỗi nhị phân (bytes) bắt watermark C2PA / ChatGPT / OpenAI / XMP
        try:
            with open(image_path, "rb") as f:
                raw_bytes = f.read().lower()

            binary_markers = {
                b"chatgpt": "ChatGPT (OpenAI)",
                b"openai": "OpenAI Image Generator",
                b"c2pa": "C2PA Content Credentials (Dấu vết ảnh AI/chỉnh sửa)",
                b"trainedalgorithmicmedia": "C2PA: Ảnh được tạo hoặc chỉnh sửa bằng AI",
                b"adobe photoshop": "Adobe Photoshop",
                b"adobe xmp": "Adobe XMP Editor",
                b"canva": "Canva",
                b"picsart": "Picsart",
            }
            for marker, label in binary_markers.items():
                if marker in raw_bytes and label not in metadata["software_signatures"]:
                    metadata["software_signatures"].append(label)
        except Exception:
            pass

        # 4. Bắt bất thường tỷ lệ khung hình
        if aspect_ratio > 0.58:
            metadata["layout_warnings"].append(
                f"Tỷ lệ khung hình bất thường ({aspect_ratio}): Ảnh bị bè ngang so với màn hình điện thoại chuẩn (0.43 - 0.56)."
            )

        return metadata

    @staticmethod
    def _normalize_risk_fields(result: Dict[str, Any]) -> Dict[str, Any]:
        """Chuẩn hóa risk_score (0-100) và risk_level nhất quán với is_fake và suspicious_points."""
        is_fake = bool(result.get("is_fake", False))
        suspicious = result.get("suspicious_points") or []
        raw_risk = result.get("risk_score")

        if raw_risk is None:
            conf = int(result.get("confidence_score", 90))
            risk_score = conf if is_fake else max(5, 100 - conf)
        else:
            try:
                risk_score = int(round(float(raw_risk)))
            except (TypeError, ValueError):
                risk_score = 85 if is_fake else 10

        risk_score = max(0, min(100, risk_score))
        if is_fake:
            risk_score = max(risk_score, 70)
        elif not suspicious:
            risk_score = min(risk_score, 25)
        else:
            risk_score = max(30, min(risk_score, 60))

        if risk_score >= 65:
            risk_level = "Nguy cơ cao"
        elif risk_score >= 30:
            risk_level = "Cần lưu ý"
        else:
            risk_level = "An toàn"

        result["risk_score"] = risk_score
        result["risk_level"] = risk_level
        return result

    def _heuristic_forensic_fallback(self, tech_meta: Dict[str, Any], img: Image.Image, reason: str = "") -> Dict[str, Any]:
        """Bộ phân tích pháp y số và heuristic dự phòng khi Gemini Vision API không khả dụng."""
        signatures = tech_meta.get("software_signatures", [])
        warnings = tech_meta.get("layout_warnings", [])
        pixel = tech_meta.get("pixel_forensics", {})
        mean_edge = pixel.get("mean_edge_intensity", 0)
        mean_sat = pixel.get("mean_color_saturation", 0)

        is_fake = False
        confidence = 90
        risk_score = 10
        suspicious_points = []
        layer_1 = []
        layer_2 = []

        # 1. Kiểm tra chữ ký phần mềm/AI đồ họa
        if signatures:
            is_fake = True
            confidence = 96
            risk_score = 96
            sig_str = ", ".join(signatures)
            suspicious_points.append(f"Phát hiện dấu vết phần mềm/AI tạo sinh trong siêu dữ liệu file: {sig_str}")
            layer_1.append(f"❌ Dấu vết can thiệp đồ họa: File được xử lý qua {sig_str}, phông chữ và bố cục có nguy cơ cao bị làm giả.")
            layer_2.append(f"❌ Chữ ký nhị phân (Binary Forensics): Phát hiện siêu dữ liệu của {sig_str} nhúng trong tệp ảnh.")

        # 2. Kiểm tra tỷ lệ khung hình
        if warnings:
            is_fake = True
            confidence = max(confidence, 88)
            risk_score = max(risk_score, 85)
            for w in warnings:
                suspicious_points.append(w)
                layer_1.append(f"⚠️ {w}")

        # 3. Kiểm tra độ nét/nén pixel
        if mean_edge > 5.0:
            if not is_fake:
                risk_score = max(risk_score, 35)
                suspicious_points.append(f"Cường độ cạnh nét bất thường (Edge Intensity: {mean_edge}).")
            layer_2.append(f"⚠️ Cường độ cạnh nét bất thường (Edge Intensity: {mean_edge}): Dấu hiệu ảnh được AI tái tạo hoặc dùng bộ lọc tăng nét đè lên.")
        elif mean_edge > 0:
            layer_2.append(f"✅ Cường độ viền nét tự nhiên (Edge Intensity: {mean_edge}).")

        if not is_fake:
            layer_1.append("✅ Bố cục và tỷ lệ khung hình đạt tiêu chuẩn ảnh chụp màn hình điện thoại thực tế.")
            layer_1.append("✅ Không phát hiện phông chữ lạ hay dấu hiệu làm giả số tiền qua phân tích siêu dữ liệu.")
            layer_2.append("✅ Không tìm thấy chữ ký phần mềm đồ họa chỉnh sửa ảnh hay công cụ AI trong tệp tin.")
            conclusion = "Biên lai không phát hiện dấu vết cắt ghép hình ảnh bằng phần mềm. Tuy nhiên đối với giao dịch tài chính quan trọng, bạn hãy luôn mở ứng dụng ngân hàng để kiểm tra biến động số dư thực tế trước khi bàn giao hàng."
        else:
            conclusion = "Biên lai có dấu hiệu can thiệp/làm giả rõ ràng! Tuyệt đối KHÔNG giao hàng, gửi mã thẻ hoặc chuyển tiền hoàn lại khi tiền chưa thực sự về tài khoản ngân hàng của bạn."

        return self._normalize_risk_fields({
            "success": True,
            "transaction_info": {
                "bank": "Ngân hàng nhận diện qua ảnh",
                "recipient": "Xem trực tiếp trên ảnh biên lai",
                "account_number": "Xem trực tiếp trên ảnh biên lai",
                "amount": "Đối chiếu kỹ số tiền trên ảnh",
                "transaction_time": "Đối chiếu thời gian giao dịch"
            },
            "layer_1_typography": layer_1,
            "layer_2_pixel_forensics": layer_2,
            "forensic_notes": f"Phân tích pháp y số dựa trên siêu dữ liệu tệp, chữ ký nhị phân và cường độ điểm ảnh ({'Ảnh có dấu vết chỉnh sửa' if is_fake else 'Ảnh tự nhiên'}).",
            "is_fake": is_fake,
            "risk_score": risk_score,
            "confidence_score": confidence,
            "suspicious_points": suspicious_points,
            "conclusion": conclusion,
            "model_used": "Pháp y Số & Heuristic (Cục bộ)",
            "technical_metadata": tech_meta,
            "gemini_notice": reason
        })

    def _prepare_ai_image_bytes(self, img: Image.Image, max_dim: int = 1920, quality: int = 88) -> bytes:
        """Chuẩn hóa ảnh sang JPEG bytes (giữ chi tiết chữ/logo, giảm dung lượng & an toàn đa luồng)."""
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            rgba = img.convert("RGBA")
            rgb = Image.new("RGB", rgba.size, (255, 255, 255))
            rgb.paste(rgba, mask=rgba.split()[3])
        elif img.mode != "RGB":
            rgb = img.convert("RGB")
        else:
            rgb = img

        if max(rgb.size) > max_dim:
            rgb = rgb.copy()
            rgb.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=quality, optimize=True)
        return buf.getvalue()

    def _call_vision_model(
        self,
        client,
        model_name: str,
        thinking_budget: Optional[int],
        prompt: str,
        ai_image_bytes: bytes,
    ) -> Dict[str, Any]:
        """Gọi một model Gemini Vision với ảnh bytes đã tối ưu và trả về JSON đã parse."""
        cfg_kwargs: Dict[str, Any] = {
            "response_mime_type": "application/json",
            "temperature": 0.1,
            "max_output_tokens": 1400,
        }
        if thinking_budget is not None:
            cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=thinking_budget)

        image_part = types.Part.from_bytes(data=ai_image_bytes, mime_type="image/jpeg")
        response = client.models.generate_content(
            model=model_name,
            contents=[prompt, image_part],
            config=types.GenerateContentConfig(**cfg_kwargs),
        )
        raw_text = (response.text or "").strip()
        if not raw_text:
            raise ValueError(f"{model_name} trả về phản hồi rỗng")
        if raw_text.startswith("```"):
            json_match = re.search(r"\{.*\}", raw_text, re.DOTALL)
            if json_match:
                raw_text = json_match.group(0)
        result = json.loads(raw_text)
        if not isinstance(result, dict) or "is_fake" not in result:
            raise ValueError(f"{model_name} trả về JSON thiếu trường is_fake")
        result["model_used"] = model_name
        return result

    def analyze_bill(self, image_path: str) -> Dict[str, Any]:
        """Giám định biên lai bằng pháp y số trên ảnh gốc kết hợp đua song song Gemini Vision"""
        if not os.path.exists(image_path):
            return {"success": False, "error": "Không tìm thấy file ảnh tại đường dẫn này."}

        try:
            with Image.open(image_path) as img:
                tech_meta = self._extract_image_metadata(img, image_path)
                ai_image_bytes = self._prepare_ai_image_bytes(img)
        except Exception as e:
            return {"success": False, "error": f"File ảnh bị lỗi hoặc không đọc được: {str(e)}"}

        if not HAS_GENAI:
            return self._heuristic_forensic_fallback(tech_meta, None, "Chưa cài đặt thư viện google-genai.")

        active_key = (self.api_key or os.environ.get("GEMINI_API_KEY", "")).strip()
        if not active_key or "YOUR_API_KEY" in active_key:
            return self._heuristic_forensic_fallback(tech_meta, None, "Thiếu GEMINI_API_KEY hợp lệ.")

        meta_summary = json.dumps(tech_meta, ensure_ascii=False, indent=2)
        current_date = datetime.now().strftime("%d/%m/%Y")

        prompt = f"""
        Bạn là chuyên gia pháp y hình ảnh số và giám định gian lận biên lai chuyển khoản ngân hàng/ví điện tử tại Việt Nam.
        THỜI GIAN HIỆN TẠI: Hôm nay là ngày {current_date} (Ngày/Tháng/Năm).

        DỮ LIỆU KỸ THUẬT TRÍCH XUẤT TỪ FILE ẢNH GỐC:
        {meta_summary}

        NGUYÊN TẮC GIÁM ĐỊNH ĐA NGÂN HÀNG (ÁP DỤNG CHUNG CHO MỌI APP):
        1. Tôn trọng giao diện đặc thù của từng ngân hàng:
           - Các app ngân hàng tại Việt Nam (MB Bank, Vietcombank, Techcombank, BIDV, ACB, TPBank, VPBank, MoMo...) sử dụng nhiều phong cách thiết kế khác nhau cho tính năng "Lưu ảnh / Chia sẻ" như nền 3D, thẻ kính mờ (glassmorphism), nền họa tiết hoặc giao diện tối (Dark Mode), và thường ẩn thanh pin/sóng điện thoại.
           - TUYỆT ĐỐI KHÔNG coi phong cách thiết kế (nền 3D, kính mờ) hay đặc điểm thiết kế gốc của logo (ví dụ: các nét gạch bo tròn tạo thành ngôi sao của MB Bank) là dấu hiệu giả mạo.
           - Mặc định coi biên lai là HỢP LỆ (`"is_fake": false`) nếu bố cục cân đối, chữ và số thẳng hàng, đúng chính tả và không có bằng chứng chỉnh sửa rõ ràng.

        2. Các bằng chứng CHẮC CHẮN là giả mạo (chỉ bật `"is_fake": true` khi thấy ít nhất 1 dấu hiệu rõ rệt sau):
           - Bằng chứng kỹ thuật file: `software_signatures` chứa tên công cụ chỉnh sửa/AI (`ChatGPT`, `OpenAI`, `C2PA`, `Photoshop`, `Canva`, `Picsart`...) HOẶC `layout_warnings` cảnh báo tỷ lệ khung hình bị bóp bè ngang bất thường (> 0.58, như tỷ lệ 2:3 của AI).
           - Lỗi chữ & số tiền (dấu vết sửa thủ công hoặc AI viết sai): Lệch họ font, lệch cỡ chữ hoặc lệch hàng ngang (baseline) ở dãy số tiền; sai quy tắc dấu chấm/phẩy lẫn lộn (ví dụ `1,450.000`); lỗi chính tả tiếng Việt hoặc dính/mất nét chữ ở các dòng thông báo nhỏ.
           - Vết can thiệp điểm ảnh cục bộ: Vùng nền ngay dưới số tiền hoặc tên người nhận bị mờ bệt, loang màu khác hẳn vùng nền xung quanh do xóa/đè chữ; hoặc quanh logo ngân hàng có viền trắng/răng cưa cắt dán thô.
           - Sai logic thời gian: Ngày giao dịch nằm SAU ngày hôm nay ({current_date}) hoặc không tồn tại trên lịch.

        YÊU CẦU ĐẦU RA (JSON ĐÚNG CẤU TRÚC SAU):
        {{
            "success": true,
            "transaction_info": {{
                "bank": "<Tên ngân hàng nhận diện được, ví dụ: Vietcombank, MB Bank, Techcombank, BIDV... hoặc 'Không xác định'>",
                "recipient": "<Tên người nhận tiền nếu đọc được hoặc 'Không xác định'>",
                "account_number": "<Số tài khoản nếu đọc được hoặc 'Không xác định'>",
                "amount": "<Số tiền chuyển, ví dụ: '50,000,000 đ' hoặc 'Không xác định'>",
                "transaction_time": "<Thời gian giao dịch nếu đọc được hoặc 'Không xác định'>"
            }},
            "layer_1_typography": [
                "<Phân tích cụ thể 1-3 gạch đầu dòng về phông chữ số tiền, căn lề baseline, logo và màu sắc nhận diện>"
            ],
            "layer_2_pixel_forensics": [
                "<Phân tích cụ thể 1-3 gạch đầu dòng về cấu trúc pixel, dấu vết nén ELA, quầng mờ sửa ảnh hoặc chữ ký công cụ>"
            ],
            "forensic_notes": "Nhận xét khách quan về: (1) Metadata/chữ ký file và tỷ lệ khung hình, (2) Sự thẳng hàng và đồng nhất font của số tiền/chữ tiếng Việt, (3) Độ liền mạch của nền và logo, (4) Tính hợp lệ của ngày giao dịch so với {current_date}",
            "is_fake": <true CHỈ KHI có bằng chứng chỉnh sửa/AI/sai lệch rõ ràng ở mục 2, false nếu biên lai hợp lệ>,
            "risk_score": <số nguyên 0-100 đánh giá MỨC ĐỘ RỦI RO CỦA BIÊN LAI: 0-20 nếu biên lai hợp lệ/an toàn, 30-60 nếu còn điểm nghi vấn chưa rõ ràng, 75-98 nếu là bill giả/có dấu vết chỉnh sửa/AI>,
            "confidence_score": <số nguyên 0-100 thể hiện độ chắc chắn của kết luận>,
            "suspicious_points": ["Liệt kê các bằng chứng bất thường cụ thể; để mảng rỗng [] nếu là bill thật"],
            "conclusion": "<Kết luận rõ ràng và khuyến nghị luôn đối chiếu biến động số dư thực tế trong tài khoản>"
        }}
        """

        client = _get_vision_client(active_key)
        # Đua song song nhiều model Vision trên daemon threads để tránh nghẽn 503 và thoát tức thì khi có kết quả
        race_specs: Tuple[Tuple[str, Optional[int]], ...] = (
            ("gemini-3.8-flash", 0),
            ("gemini-3.7-flash", 0),
            ("gemini-3.5-flash", 0),
            ("gemini-3.5-flash-lite", None),
        )
        result_queue: queue.Queue = queue.Queue()

        def _worker(m_name: str, tb: Optional[int]) -> None:
            try:
                res = self._call_vision_model(client, m_name, tb, prompt, ai_image_bytes)
                result_queue.put(("ok", m_name, res))
            except Exception as exc:
                result_queue.put(("err", m_name, str(exc)))

        for model_name, tb in race_specs:
            threading.Thread(target=_worker, args=(model_name, tb), daemon=True).start()

        errors = []
        deadline = time.monotonic() + 18.0
        for _ in range(len(race_specs)):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                errors.append("Quá thời gian chờ 18 giây.")
                break
            try:
                status, model_name, payload = result_queue.get(timeout=remaining)
            except queue.Empty:
                errors.append("Quá thời gian chờ 18 giây.")
                break

            if status == "ok":
                result = self._normalize_risk_fields(payload)
                result["technical_metadata"] = tech_meta
                if "transaction_info" not in result:
                    result["transaction_info"] = {
                        "bank": "Ngân hàng nhận diện qua ảnh",
                        "recipient": "Xem trực tiếp trên ảnh biên lai",
                        "account_number": "Xem trực tiếp trên ảnh biên lai",
                        "amount": "Đối chiếu trên ảnh",
                        "transaction_time": "Đối chiếu trên ảnh",
                    }
                return result
            errors.append(f"{model_name}: {payload}")

        # Nếu các model Gemini đều lỗi (ví dụ không có mạng hoặc quota), chuyển sang bộ heuristic nội bộ
        return self._heuristic_forensic_fallback(
            tech_meta,
            None,
            f"Gemini API không phản hồi ({'; '.join(errors[:2])}), tự động kích hoạt bộ giám định pháp y số nội bộ."
        )


if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    detector = FakeBillDetector()
    current_dir = os.path.dirname(os.path.abspath(__file__))
    sample_img = os.path.join(current_dir, "..", "modules", "fake_bill.jpg")
    if os.path.exists(sample_img):
        ket_qua = detector.analyze_bill(sample_img)
        print(json.dumps(ket_qua, ensure_ascii=False, indent=2))
