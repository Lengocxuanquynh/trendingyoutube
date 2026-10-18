"""
AI Evaluator Service Module (services/ai_evaluator.py)
Thẩm định tiềm năng kênh Faceless bằng Trí tuệ Nhân tạo (Gemini / OpenAI / DeepSeek / Custom).

Chức năng chính:
- Nạp bức tranh toàn diện của kênh (Thống kê, 15-30 video gần nhất, views, tags, tần suất đăng video).
- AI phân tích chuyên sâu và trả lời 3 câu hỏi chốt:
  1. Kênh có đang sống khỏe và đều view không?
  2. Chủ đề này có dễ làm kênh Faceless (không lộ mặt, bán tự động AI: kịch bản, giọng đọc, hình ảnh) không?
  3. Kết luận dứt khoát: ĐÁNG SPY hay BỎ QUA.
- Trích xuất cấu trúc dữ liệu chuẩn xác (Điểm số, Nhãn phân loại, Gợi ý quy trình AI).
- Xuất báo cáo thẩm định chuyên sâu ra định dạng Markdown (.md) hoặc Plain Text (.txt).
"""

import json
import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

from services.ai_manager import AIManager, AIResponse
from services.spy_analyzer import RecentVideoInfo, SpyAnalysisReport

logger = logging.getLogger(__name__)


@dataclass
class AIEvaluationResult:
    """Kết quả thẩm định tiềm năng kênh từ AI."""
    channel_name: str
    channel_id: str
    verdict: str  # "ĐÁNG SPY" hoặc "BỎ QUA"
    health_score: int = 5  # Thang điểm 1 - 10
    is_healthy: bool = True  # Kênh sống khỏe hay không
    faceless_score: int = 5  # Thang điểm 1 - 10 về độ dễ làm Faceless
    faceless_feasibility: str = "Trung Bình"  # "Rất Dễ", "Trung Bình", "Khó / Cần Người Thật"
    is_faceless_friendly: bool = True  # Phù hợp làm Faceless/Auto hay không

    # Nhận xét chi tiết từng phần
    health_analysis: str = ""
    faceless_analysis: str = ""
    recommended_tools: List[str] = field(default_factory=list)  # Ví dụ: ["ElevenLabs", "CapCut", "ChatGPT", "Midjourney"]
    breakout_formats: str = ""  # Format nội dung hút view nhất của kênh
    actionable_advice: str = ""  # Khuyến nghị hành động cụ thể cho người làm YouTube

    # Toàn bộ nội dung báo cáo chi tiết
    full_markdown_report: str = ""
    provider_used: str = ""
    model_used: str = ""
    created_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class AIEvaluator:
    """
    Bộ thẩm định tiềm năng kênh YouTube Faceless.
    Sử dụng AIManager để gửi prompt chuyên gia tới nhà cung cấp AI đã chọn.
    """

    SYSTEM_PROMPT = """Bạn là một chuyên gia hàng đầu về phân tích YouTube Analytics, nghiên cứu thị trường ngách (Niche Research) và xây dựng hệ sinh thái kênh YouTube Faceless (kênh không lộ mặt, tự động hóa/bán tự động bằng AI).

Nhiệm vụ của bạn là thẩm định bức tranh tổng thể và 15-30 video gần nhất của một kênh YouTube để trả lời 3 câu hỏi then chốt:
1. Sức khỏe kênh: Kênh có đang sống khỏe, view đều đặn hay đang tụt dốc/ngáp ruồi?
2. Độ khả thi Faceless: Chủ đề này có dễ tái tạo dưới dạng Faceless (AI Script + Voice AI + Stock footage/Canva/CapCut/AI visuals) không? Có đòi hỏi KOL/người thật/thương hiệu cá nhân không?
3. Kết luận dứt khoát: ĐÁNG SPY hay BỎ QUA.

Hãy phân tích cực kỳ thực tế, sắc sảo, không hoa mỹ rườm rà."""

    def __init__(self, ai_manager: Optional[AIManager] = None):
        """
        Khởi tạo AIEvaluator.
        :param ai_manager: Thể hiện AIManager (nếu None sẽ tự tạo mặc định).
        """
        self.ai_manager = ai_manager or AIManager()

    def evaluate_channel(
        self,
        report_data: Union[SpyAnalysisReport, Dict[str, Any]],
        provider: Optional[str] = None,
        model: Optional[str] = None,
    ) -> AIEvaluationResult:
        """
        Nạp dữ liệu kênh đối thủ và thực hiện thẩm định AI.
        
        :param report_data: SpyAnalysisReport từ spy_analyzer hoặc dict thông tin kênh.
        :param provider: Tùy chọn override nhà cung cấp AI ("gemini", "openai", "deepseek", "custom").
        :param model: Tùy chọn override model AI.
        :return: AIEvaluationResult chứa kết quả thẩm định.
        """
        # Chuẩn hóa dữ liệu đầu vào thành dict
        if isinstance(report_data, SpyAnalysisReport):
            data = report_data.to_dict()
        else:
            data = dict(report_data)

        channel_name = data.get("channel_name", "Kênh không tên")
        channel_id = data.get("channel_id", "")

        # Xây dựng prompt chi tiết
        user_prompt = self._build_evaluation_prompt(data)

        # Gọi AI qua AIManager
        response: AIResponse = self.ai_manager.generate_text(
            prompt=user_prompt,
            system_prompt=self.SYSTEM_PROMPT,
            provider=provider,
            model=model,
            temperature=0.4,  # Nhiệt độ vừa phải để đánh giá khách quan, logic
            max_tokens=3000,
        )

        if not response.success:
            logger.error("AI Evaluation failed: %s", response.error)
            # Trả về kết quả dự phòng khi AI lỗi
            return AIEvaluationResult(
                channel_name=channel_name,
                channel_id=channel_id,
                verdict="CHƯA ĐÁNH GIÁ ĐƯỢC",
                health_score=0,
                is_healthy=False,
                faceless_score=0,
                faceless_feasibility="Không rõ",
                is_faceless_friendly=False,
                health_analysis=f"Lỗi kết nối AI: {response.error}",
                faceless_analysis="Không thể thực hiện thẩm định do lỗi API.",
                full_markdown_report=f"### ❌ Lỗi thẩm định kênh {channel_name}\n\nChi tiết lỗi: {response.error}",
                provider_used=response.provider,
                model_used=response.model,
                created_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            )

        # Phân tích cú pháp kết quả AI
        result = self._parse_ai_response(
            raw_text=response.text,
            channel_name=channel_name,
            channel_id=channel_id,
            provider=response.provider,
            model=response.model,
        )
        return result

    def _build_evaluation_prompt(self, data: Dict[str, Any]) -> str:
        """Xây dựng prompt chi tiết đưa toàn bộ thông số kênh vào AI."""
        channel_name = data.get("channel_name", "N/A")
        channel_id = data.get("channel_id", "N/A")
        subscribers = data.get("total_subscribers", 0)
        views = data.get("total_views", 0)
        videos_count = data.get("total_videos", 0)
        created_at = data.get("channel_created_at", "N/A")
        avg_recent_views_5 = data.get("avg_recent_views_5", 0)
        publishing_frequency_days = data.get("publishing_frequency_days", 0)
        days_since_last_upload = data.get("days_since_last_upload", 0)
        top_video_title = data.get("top_video_title", "N/A")
        top_video_views = data.get("top_video_views", 0)
        status_label = data.get("status_label", "N/A")

        # Danh sách video gần đây
        recent_videos = data.get("recent_videos", [])
        vids_summary = []
        for idx, v in enumerate(recent_videos[:25], 1):
            if isinstance(v, dict):
                title = v.get("title", "")
                v_views = v.get("view_count", 0)
                pub_date = v.get("published_date_formatted") or v.get("published_at", "")
                dur = v.get("duration_seconds", 0)
                tags = v.get("tags", [])
            else:
                title = getattr(v, "title", "")
                v_views = getattr(v, "view_count", 0)
                pub_date = getattr(v, "published_date_formatted", "") or getattr(v, "published_at", "")
                dur = getattr(v, "duration_seconds", 0)
                tags = getattr(v, "tags", [])

            dur_str = f"{dur//60}:{dur%60:02d}" if dur > 0 else "N/A"
            tag_str = ", ".join(tags[:5]) if tags else "Không có"
            vids_summary.append(
                f"{idx}. \"{title}\" | {v_views:,} views | Đăng: {pub_date} | Thời lượng: {dur_str} | Tags: {tag_str}"
            )

        videos_block = "\n".join(vids_summary) if vids_summary else "Chưa có danh sách video cụ thể."

        prompt = f"""Dưới đây là dữ liệu toàn diện về một kênh YouTube đối thủ cần thẩm định:

---
THÔNG TIN KÊNH:
- Tên kênh: {channel_name} (ID: {channel_id})
- Số người đăng ký (Subscribers): {subscribers:,}
- Tổng số lượt xem (Total Views): {views:,}
- Tổng số video đã đăng: {videos_count:,}
- Ngày thành lập kênh: {created_at}
- Nhãn sơ bộ hệ thống: {status_label}
- Tần suất đăng video: trung bình {publishing_frequency_days} ngày / 1 video
- Số ngày kể từ video mới nhất: {days_since_last_upload} ngày
- View trung bình 5 video gần nhất: {avg_recent_views_5:,.0f} views
- Video đỉnh nhất gần đây: "{top_video_title}" ({top_video_views:,} views)

DANH SÁCH {len(recent_videos)} VIDEO GẦN NHẤT CỦA KÊNH:
{videos_block}
---

YÊU CẦU BẮT BUỘC:
Hãy phân tích và trả về kết quả theo định dạng JSON chuẩn ở đầu (trong khối ```json ... ```), theo sau là Báo Cáo Thẩm Định Markdown đầy đủ và chuyên nghiệp.

Cấu trúc JSON cần có:
```json
{{
  "verdict": "ĐÁNG SPY" hoặc "BỎ QUA",
  "health_score": <số nguyên từ 1 đến 10>,
  "is_healthy": <true hoặc false>,
  "faceless_score": <số nguyên từ 1 đến 10>,
  "faceless_feasibility": "Rất Dễ" hoặc "Trung Bình" hoặc "Khó / Cần Người Thật",
  "is_faceless_friendly": <true hoặc false>,
  "health_analysis": "<Nhận xét sắc sảo về sức khỏe kênh trong 2-3 câu>",
  "faceless_analysis": "<Nhận xét về khả năng làm tự động/Faceless bằng AI trong 2-3 câu>",
  "recommended_tools": ["<Công cụ AI 1>", "<Công cụ AI 2>", "<Công cụ AI 3>"],
  "breakout_formats": "<Dạng nội dung/công thức tiêu đề mang lại nhiều view nhất>",
  "actionable_advice": "<Lời khuyên cụ thể cho người làm YouTube có nên nhảy vào ngách này không và nên làm thế nào>"
}}
```

Sau khối JSON, hãy viết phần **BÁO CÁO THẨM ĐỊNH KÊNH (MARKDOWN)** thật chi tiết với các đề mục:
1. 🩺 Đánh giá Sức Khỏe & Phong Độ Kênh
2. 🎭 Thẩm Định Tiềm Năng Làm Faceless / Bán Tự Động AI (Gợi ý quy trình: Kịch bản, Voice, Visuals, Dựng phim)
3. 🎯 Công Thức Hút View & Format Nội Dung Đột Phá
4. 🏁 Kết Luận & Quyết Định Chiến Lược (Chốt: ĐÁNG SPY hay BỎ QUA)
"""
        return prompt

    def _parse_ai_response(
        self,
        raw_text: str,
        channel_name: str,
        channel_id: str,
        provider: str,
        model: str,
    ) -> AIEvaluationResult:
        """Trích xuất khối JSON và toàn bộ markdown report từ phản hồi của AI."""
        # 1. Tìm kiếm khối JSON trong raw_text
        json_data = {}
        json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw_text, re.DOTALL)
        if json_match:
            try:
                json_data = json.loads(json_match.group(1))
            except Exception as e:
                logger.warning("Could not parse JSON block from AI response: %s", e)

        # Fallback nếu không có code block json nhưng text có json
        if not json_data:
            bracket_match = re.search(r"(\{\s*\"verdict\".*?\})", raw_text, re.DOTALL)
            if bracket_match:
                try:
                    json_data = json.loads(bracket_match.group(1))
                except Exception:
                    pass

        # 2. Trích xuất các trường từ JSON (hoặc fallback nếu parse thất bại)
        verdict = json_data.get("verdict", "").upper()
        if "ĐÁNG SPY" in verdict or "DANG SPY" in verdict:
            verdict = "ĐÁNG SPY"
        elif "BỎ QUA" in verdict or "BO QUA" in verdict:
            verdict = "BỎ QUA"
        else:
            # Heuristic tìm trong raw_text
            if "ĐÁNG SPY" in raw_text.upper():
                verdict = "ĐÁNG SPY"
            else:
                verdict = "BỎ QUA"

        health_score = int(json_data.get("health_score", 7 if verdict == "ĐÁNG SPY" else 4))
        is_healthy = bool(json_data.get("is_healthy", health_score >= 6))
        faceless_score = int(json_data.get("faceless_score", 8 if verdict == "ĐÁNG SPY" else 5))
        faceless_feasibility = json_data.get(
            "faceless_feasibility",
            "Rất Dễ" if faceless_score >= 7 else "Trung Bình"
        )
        is_faceless_friendly = bool(json_data.get("is_faceless_friendly", faceless_score >= 6))
        health_analysis = json_data.get("health_analysis", "")
        faceless_analysis = json_data.get("faceless_analysis", "")
        recommended_tools = json_data.get("recommended_tools", [])
        if not isinstance(recommended_tools, list):
            recommended_tools = [str(recommended_tools)]
        breakout_formats = json_data.get("breakout_formats", "")
        actionable_advice = json_data.get("actionable_advice", "")

        # 3. Tạo toàn bộ Markdown Report
        # Loại bỏ khối JSON ban đầu khỏi markdown để báo cáo sạch đẹp
        clean_markdown = re.sub(r"```(?:json)?\s*\{.*?\}\s*```", "", raw_text, flags=re.DOTALL).strip()
        if not clean_markdown:
            clean_markdown = raw_text

        # Header chuẩn cho Markdown Report
        icon = "🚀" if verdict == "ĐÁNG SPY" else "⚠️"
        header = f"""# {icon} BÁO CÁO THẨM ĐỊNH KÊNH: {channel_name}
> **Kết luận AI**: **{verdict}**  
> **Điểm sức khỏe kênh**: **{health_score}/10** ({'Sống khỏe' if is_healthy else 'Yếu/Sụt giảm'})  
> **Khả năng làm Faceless/AI**: **{faceless_score}/10** ({faceless_feasibility})  
> **Model thực hiện**: `{provider.upper()}` ({model}) | {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}

---
"""
        full_report = header + clean_markdown

        return AIEvaluationResult(
            channel_name=channel_name,
            channel_id=channel_id,
            verdict=verdict,
            health_score=health_score,
            is_healthy=is_healthy,
            faceless_score=faceless_score,
            faceless_feasibility=faceless_feasibility,
            is_faceless_friendly=is_faceless_friendly,
            health_analysis=health_analysis,
            faceless_analysis=faceless_analysis,
            recommended_tools=recommended_tools,
            breakout_formats=breakout_formats,
            actionable_advice=actionable_advice,
            full_markdown_report=full_report,
            provider_used=provider,
            model_used=model,
            created_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        )

    # -------------------------------------------------------------------------
    # Xuất báo cáo ra file (.md hoặc .txt)
    # -------------------------------------------------------------------------

    def export_report_to_markdown(
        self,
        result: AIEvaluationResult,
        output_path: Optional[Union[str, Path]] = None,
    ) -> Path:
        """
        Xuất toàn bộ báo cáo thẩm định ra file Markdown (.md) chuẩn UTF-8.
        """
        if not output_path:
            clean_name = re.sub(r'[\\/*?:"<>|]', "", result.channel_name).replace(" ", "_")
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = Path(f"Bao_Cao_Tham_Dinh_{clean_name}_{timestamp}.md")
        else:
            output_path = Path(output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(result.full_markdown_report)

        logger.info("Exported evaluation markdown report to: %s", output_path)
        return output_path

    def export_report_to_text(
        self,
        result: AIEvaluationResult,
        output_path: Optional[Union[str, Path]] = None,
    ) -> Path:
        """
        Xuất tóm tắt báo cáo thẩm định ra file text (.txt) chuẩn UTF-8.
        """
        if not output_path:
            clean_name = re.sub(r'[\\/*?:"<>|]', "", result.channel_name).replace(" ", "_")
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = Path(f"Tham_Dinh_{clean_name}_{timestamp}.txt")
        else:
            output_path = Path(output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        tools_str = ", ".join(result.recommended_tools) if result.recommended_tools else "Chưa xác định"

        text_content = f"""======================================================================
BÁO CÁO THẨM ĐỊNH KÊNH YOUTUBE FACELESS
======================================================================
Kênh: {result.channel_name} (ID: {result.channel_id})
Thời gian: {result.created_at}
Model AI: {result.provider_used.upper()} ({result.model_used})
----------------------------------------------------------------------
KẾT LUẬN CHIẾN LƯỢC: {result.verdict}
- Điểm sức khỏe kênh: {result.health_score}/10 ({'Sống khỏe' if result.is_healthy else 'Yếu/Tụt view'})
- Khả năng làm Faceless/AI: {result.faceless_score}/10 ({result.faceless_feasibility})
----------------------------------------------------------------------
1. ĐÁNH GIÁ SỨC KHỎE KÊNH:
{result.health_analysis or 'Xem chi tiết trong báo cáo đầy đủ'}

2. KHẢ NĂNG LÀM FACELESS:
{result.faceless_analysis or 'Xem chi tiết trong báo cáo đầy đủ'}

3. CÔNG CỤ AI GỢI Ý:
{tools_str}

4. DẠNG NỘI DUNG ĐỘT PHÁ:
{result.breakout_formats or 'Xem chi tiết trong báo cáo đầy đủ'}

5. LỜI KHUYÊN HÀNH ĐỘNG:
{result.actionable_advice or 'Xem chi tiết trong báo cáo đầy đủ'}
======================================================================
"""
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(text_content)

        logger.info("Exported evaluation plain text report to: %s", output_path)
        return output_path
