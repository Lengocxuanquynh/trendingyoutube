"""
Policy Guard Service Module (services/policy_guard.py)
Kiểm duyệt chính sách & Chống lỗi trung thực (Misleading Metadata & Deceptive Practices) cho video YouTube.

Chức năng chính:
- Đối soát Tiêu đề video mới với lịch sử 15-30 video cũ của kênh:
  1. Kiểm tra nguy cơ vi phạm chính sách "Siêu dữ liệu gây hiểu lầm / Gian lận" (Misleading Metadata / Clickbait quá đà).
  2. Kiểm tra độ lệch pha với tệp khán giả trung thành của kênh (Audience Misalignment).
  3. Đánh giá nguy cơ bị YouTube quét vàng tiền, tắt kiếm tiền hoặc dính gậy cộng đồng.
- Cảnh báo mức độ rủi ro theo thang màu trực quan:
  🟢 AN TOÀN (Safe - Rủi ro < 30%)
  🟡 CẢNH BÁO (Moderate Risk - Rủi ro 30% - 69%)
  🔴 NGUY HIỂM (High Risk - Rủi ro >= 70%)
- Gợi ý 3-5 tiêu đề thay thế an toàn nhưng vẫn giữ nguyên sức hút tò mò, giật tít kéo CTR cao.
- Bộ quét Heuristic Rule-based hoạt động ngay cả khi offline / không có API Key AI.
"""

import json
import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from services.ai_manager import AIManager, AIResponse
from services.spy_analyzer import RecentVideoInfo, SpyAnalysisReport

logger = logging.getLogger(__name__)


class PolicyRiskLevel(str, Enum):
    """Mức độ rủi ro chính sách."""
    SAFE = "AN TOÀN"
    WARNING = "CẢNH BÁO"
    DANGER = "NGUY HIỂM"


# Danh sách từ khóa/cụm từ kích hoạt cờ đỏ thuật toán (Red Flag Triggers)
HIGH_RISK_PATTERNS = [
    # Gian lận / Lừa đảo / Kiếm tiền ảo
    (r"(nhận|tặng|hack)\s+(\d+|tiền|kim cương|robux|free)", "Dấu hiệu lừa đảo/gian lận tương tác (Spam/Scams)"),
    (r"kiếm\s+\d+\s*(triệu|tỷ|usd|\$)\s+(1 ngày|mỗi ngày|ngay lập tức)", "Hứa hẹn tài chính phi thực tế (Deceptive Practices)"),
    (r"(chữa khỏi|đặc trị|thần dược)\s+(ung thư|hiv|covid|tiểu đường)", "Tuyên bố y tế nguy hiểm/sai lệch (Medical Misinformation)"),
    (r"(lộ clip|link full|18\+|lộ hàng|phim sex)", "Nội dung người lớn/khiêu dâm (Adult/Sexually Suggestive Content)"),
    (r"(tự tử|tự sát|giết người|chết thảm)", "Nội dung bạo lực hoặc tự hại (Violent or Graphic Content)"),
]


@dataclass
class PolicyCheckResult:
    """Kết quả kiểm duyệt chính sách và độ an toàn của tiêu đề video."""
    new_title: str
    risk_level: str  # "AN TOÀN" | "CẢNH BÁO" | "NGUY HIỂM"
    risk_score: int  # 0 đến 100 (0: cực kỳ an toàn, 100: nguy cơ vi phạm nghiêm trọng)
    is_safe: bool

    misleading_metadata_risk: str  # "Thấp" | "Trung Bình" | "Cao"
    audience_alignment_status: str  # "Phù Hợp" | "Hơi Lệch Pha" | "Lệch Pha Hoàn Toàn"

    policy_issues_found: List[str] = field(default_factory=list)
    safe_title_recommendations: List[str] = field(default_factory=list)
    detailed_analysis: str = ""
    full_markdown_report: str = ""
    method_used: str = "AI"
    checked_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class PolicyGuard:
    """
    Hệ thống kiểm duyệt chính sách và bảo vệ kênh YouTube trước các thuật toán phạt.
    """

    SYSTEM_PROMPT = """Bạn là một chuyên gia kiểm duyệt chính sách YouTube Policy & Trust and Safety cấp cao.
Nhiệm vụ của bạn là đánh giá một TIÊU ĐỀ VIDEO MỚI dự kiến sản xuất so với LỊCH SỬ CÁC VIDEO CŨ của kênh để phát hiện:
1. Vi phạm chính sách Siêu dữ liệu gây hiểu lầm / Gian lận (Misleading Metadata / Clickbait lừa gạt).
2. Sự lệch pha với tệp khán giả hiện tại của kênh (Audience Misalignment dẫn đến tụt đề xuất / phản ứng tiêu cực).
3. Nguy cơ bị tắt kiếm tiền hoặc bị đánh gậy nguyên tắc cộng đồng (Community Guidelines Strike).

Đưa ra đánh giá công tâm, chỉ rõ lỗi nếu có và đề xuất 3-5 tiêu đề thay thế tối ưu: Vừa an toàn 100% với chính sách YouTube, vừa giật tít giữ được CTR cao.

YÊU CẦU: Trả về JSON chuẩn trong khối ```json ... ``` theo định dạng quy định."""

    def __init__(self, ai_manager: Optional[AIManager] = None):
        """
        Khởi tạo PolicyGuard.
        :param ai_manager: Thể hiện AIManager (nếu None sẽ tự tạo mặc định).
        """
        self.ai_manager = ai_manager or AIManager()

    def check_title(
        self,
        new_title: str,
        channel_history: Optional[Union[SpyAnalysisReport, List[str], List[RecentVideoInfo], Dict[str, Any]]] = None,
        channel_name: Optional[str] = None,
        niche_topic: Optional[str] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
    ) -> PolicyCheckResult:
        """
        Kiểm tra độ an toàn của tiêu đề video mới so với lịch sử kênh.
        
        :param new_title: Tiêu đề video mới muốn kiểm tra.
        :param channel_history: Lịch sử video cũ (SpyAnalysisReport, list tiêu đề, hoặc list RecentVideoInfo).
        :param channel_name: Tên kênh (tùy chọn).
        :param niche_topic: Tên ngách nội dung (tùy chọn).
        :param provider: Tùy chọn override nhà cung cấp AI.
        :param model: Tùy chọn override model AI.
        :return: PolicyCheckResult.
        """
        clean_new_title = str(new_title or "").strip()
        if not clean_new_title:
            return PolicyCheckResult(
                new_title="",
                risk_level=PolicyRiskLevel.DANGER.value,
                risk_score=100,
                is_safe=False,
                misleading_metadata_risk="Cao",
                audience_alignment_status="Lệch Pha Hoàn Toàn",
                policy_issues_found=["Tiêu đề đầu vào trống!"],
                detailed_analysis="Vui lòng nhập tiêu đề video dự kiến.",
                checked_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            )

        # 1. Chuẩn hóa danh sách tiêu đề lịch sử
        past_titles: List[str] = self._extract_past_titles(channel_history)

        # 2. Quét nhanh bằng bộ lọc quy tắc Heuristic (Rule-based Pre-scan)
        heuristic_issues, heuristic_risk = self._rule_based_scan(clean_new_title, past_titles)

        # 3. Gửi AI phân tích chuyên sâu
        ai_result = self._check_with_ai(
            new_title=clean_new_title,
            past_titles=past_titles,
            channel_name=channel_name,
            niche_topic=niche_topic,
            heuristic_issues=heuristic_issues,
            provider=provider,
            model=model,
        )

        if ai_result:
            return ai_result

        # 4. Fallback Rule-based nếu AI không khả dụng (offline / hết key)
        logger.info("Using Rule-based Fallback for Policy Check.")
        return self._create_fallback_result(clean_new_title, past_titles, heuristic_issues, heuristic_risk, niche_topic)

    # -------------------------------------------------------------------------
    # Rule-Based Heuristic Scanner
    # -------------------------------------------------------------------------

    def _extract_past_titles(
        self, history: Optional[Union[SpyAnalysisReport, List[str], List[RecentVideoInfo], Dict[str, Any]]]
    ) -> List[str]:
        """Trích xuất danh sách tiêu đề từ các định dạng dữ liệu lịch sử khác nhau."""
        past_titles: List[str] = []
        if not history:
            return past_titles

        if isinstance(history, SpyAnalysisReport):
            for v in history.recent_videos:
                if v.title:
                    past_titles.append(v.title)
        elif isinstance(history, list):
            for item in history:
                if isinstance(item, str):
                    past_titles.append(item.strip())
                elif isinstance(item, RecentVideoInfo):
                    if item.title:
                        past_titles.append(item.title)
                elif isinstance(item, dict) and "title" in item:
                    past_titles.append(item["title"])
        elif isinstance(history, dict):
            for v in history.get("recent_videos", []):
                if isinstance(v, dict) and "title" in v:
                    past_titles.append(v["title"])

        return past_titles[:25]

    def _rule_based_scan(self, new_title: str, past_titles: List[str]) -> Tuple[List[str], int]:
        """
        Quét các lỗi clickbait và vi phạm phổ biến theo từ khóa mẫu.
        Trả về danh sách vấn đề phát hiện và điểm rủi ro ước tính (0-100).
        """
        issues = []
        risk_score = 10

        # Kiểm tra các mẫu regex cờ đỏ
        for pattern, desc in HIGH_RISK_PATTERNS:
            if re.search(pattern, new_title, re.IGNORECASE):
                issues.append(f"🔴 Cảnh báo nghiêm trọng: {desc}")
                risk_score += 45

        # Kiểm tra lạm dụng viết hoa toàn bộ (ALL CAPS SPAM)
        words = new_title.split()
        if len(words) >= 4:
            caps_words = [w for w in words if w.isupper() and len(w) > 1]
            if len(caps_words) / len(words) >= 0.7:
                issues.append("🟡 Lạm dụng viết HOA toàn bộ tiêu đề (gây ức chế người xem, dễ bị bóp phân phối).")
                risk_score += 15

        # Kiểm tra lạm dụng dấu chấm câu quá đà (!!! ???)
        if re.search(r"(!{3,}|\?{3,})", new_title):
            issues.append("🟡 Lạm dụng dấu câu kích động (!!! hoặc ??? liên tiếp).")
            risk_score += 10

        # Kiểm tra độ lệch pha với lịch sử kênh
        if past_titles:
            alignment_score = self._calculate_audience_similarity(new_title, past_titles)
            if alignment_score < 0.05 and len(past_titles) >= 5:
                issues.append(
                    "⚠️ Lệch pha chủ đề với tệp người xem cũ: Tiêu đề này có vẻ hoàn toàn xa lạ so với các chủ đề thường đăng trên kênh."
                )
                risk_score += 25

        risk_score = min(risk_score, 100)
        return issues, risk_score

    def _calculate_audience_similarity(self, new_title: str, past_titles: List[str]) -> float:
        """Tính độ tương đồng từ vựng Jaccard giữa tiêu đề mới và kho tiêu đề cũ."""
        def tokenize(text: str) -> Set[str]:
            words = re.findall(r"\w+", text.lower())
            return {w for w in words if len(w) > 2}

        new_tokens = tokenize(new_title)
        if not new_tokens:
            return 0.5

        all_past_tokens: Set[str] = set()
        for t in past_titles:
            all_past_tokens.update(tokenize(t))

        if not all_past_tokens:
            return 0.5

        intersection = new_tokens.intersection(all_past_tokens)
        similarity = len(intersection) / len(new_tokens)
        return similarity

    # -------------------------------------------------------------------------
    # AI-Powered Deep Policy Inspector
    # -------------------------------------------------------------------------

    def _check_with_ai(
        self,
        new_title: str,
        past_titles: List[str],
        channel_name: Optional[str],
        niche_topic: Optional[str],
        heuristic_issues: List[str],
        provider: Optional[str] = None,
        model: Optional[str] = None,
    ) -> Optional[PolicyCheckResult]:
        """Gửi dữ liệu tới AI để phân tích toàn diện và tạo gợi ý tiêu đề thay thế."""
        past_str = "\n".join(f"- {t}" for t in past_titles[:15]) if past_titles else "Chưa có dữ liệu video cũ."
        channel_str = f"Kênh: {channel_name}" if channel_name else "Kênh: Chưa xác định"
        topic_str = f"Ngách chính: {niche_topic}" if niche_topic else "Ngách chính: Tự động nhận diện"

        prompt = f"""Dưới đây là thông tin cần kiểm duyệt chính sách trước khi xuất bản video mới:

{channel_str}
{topic_str}

TIÊU ĐỀ VIDEO MỚI DỰ KIẾN:
"{new_title}"

LỊCH SỬ CÁC VIDEO CŨ CỦA KÊNH:
{past_str}

CÁC DẤU HIỆU CẦN CHÚ Ý SƠ BỘ:
{', '.join(heuristic_issues) if heuristic_issues else 'Không phát hiện từ khóa cấm cơ bản'}
---

YÊU CẦU:
Hãy phân tích cực kỳ thực tế theo luật YouTube Studio hiện hành:
1. Tiêu đề này có bị coi là Misleading Metadata / Clickbait lừa gạt không?
2. Có nguy cơ bị tắt kiếm tiền (vàng tiền) hay gậy cộng đồng không?
3. Khán giả của kênh có đón nhận tự nhiên không hay sẽ bị coi là lạc đề (Audience Misalignment)?
4. Đề xuất 3-5 tiêu đề thay thế vừa AN TOÀN TUYỆT ĐỐI vừa GIỮ NGUYÊN ĐƯỢC ĐỘ TÒ MÒ / CTR CAO.

Trả về kết quả bằng JSON trong khối ```json ... ```:
```json
{{
  "risk_level": "AN TOÀN" hoặc "CẢNH BÁO" hoặc "NGUY HIỂM",
  "risk_score": <số nguyên từ 0 đến 100>,
  "is_safe": <true nếu rủi ro < 40, false nếu rủi ro >= 40>,
  "misleading_metadata_risk": "Thấp" hoặc "Trung Bình" hoặc "Cao",
  "audience_alignment_status": "Phù Hợp" hoặc "Hơi Lệch Pha" hoặc "Lệch Pha Hoàn Toàn",
  "policy_issues_found": [
    "<Vấn đề chính sách 1>",
    "<Vấn đề chính sách 2>"
  ],
  "safe_title_recommendations": [
    "<Tiêu đề thay thế 1 (an toàn & CTR cao)>",
    "<Tiêu đề thay thế 2>",
    "<Tiêu đề thay thế 3>"
  ],
  "detailed_analysis": "<Giải thích ngắn gọn 2-3 câu về lý do đánh giá>"
}}
```

Sau khối JSON, hãy viết phần **BÁO CÁO KIỂM DUYỆT CHÍNH SÁCH (MARKDOWN)** chi tiết."""

        response: AIResponse = self.ai_manager.generate_text(
            prompt=prompt,
            system_prompt=self.SYSTEM_PROMPT,
            provider=provider,
            model=model,
            temperature=0.3,
            max_tokens=2500,
        )

        if not response.success or not response.text:
            return None

        # Trích xuất JSON từ phản hồi AI
        json_data = {}
        json_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", response.text, re.DOTALL)
        if json_match:
            try:
                json_data = json.loads(json_match.group(1))
            except Exception:
                pass

        if not json_data:
            bracket_match = re.search(r"(\{\s*\"risk_level\".*?\})", response.text, re.DOTALL)
            if bracket_match:
                try:
                    json_data = json.loads(bracket_match.group(1))
                except Exception:
                    pass

        risk_level_str = json_data.get("risk_level", "").upper()
        if "NGUY HIỂM" in risk_level_str or "DANGER" in risk_level_str:
            risk_level = PolicyRiskLevel.DANGER.value
        elif "CẢNH BÁO" in risk_level_str or "WARNING" in risk_level_str:
            risk_level = PolicyRiskLevel.WARNING.value
        elif "AN TOÀN" in risk_level_str or "SAFE" in risk_level_str:
            risk_level = PolicyRiskLevel.SAFE.value
        else:
            risk_level = PolicyRiskLevel.WARNING.value

        risk_score = int(json_data.get("risk_score", 75 if risk_level == PolicyRiskLevel.DANGER.value else 25))
        is_safe = bool(json_data.get("is_safe", risk_score < 40))
        misleading_risk = json_data.get("misleading_metadata_risk", "Trung Bình")
        audience_status = json_data.get("audience_alignment_status", "Phù Hợp")
        policy_issues = json_data.get("policy_issues_found", [])
        if not isinstance(policy_issues, list):
            policy_issues = [str(policy_issues)]

        safe_titles = json_data.get("safe_title_recommendations", [])
        if not isinstance(safe_titles, list):
            safe_titles = [str(safe_titles)]

        detailed_analysis = json_data.get("detailed_analysis", "")

        clean_markdown = re.sub(r"```(?:json)?\s*\{.*?\}\s*```", "", response.text, flags=re.DOTALL).strip()
        icon = "🟢" if risk_level == PolicyRiskLevel.SAFE.value else ("🟡" if risk_level == PolicyRiskLevel.WARNING.value else "🔴")

        header = f"""# {icon} BÁO CÁO KIỂM DUYỆT CHÍNH SÁCH YOUTUBE
> **Tiêu đề kiểm tra**: *"{new_title}"*  
> **Mức độ rủi ro**: **{risk_level}** ({risk_score}/100)  
> **Nguy cơ Siêu dữ liệu gây hiểu lầm**: **{misleading_risk}**  
> **Mức độ phù hợp tệp người xem**: **{audience_status}**  
> **Kiểm duyệt bởi**: `{response.provider.upper()}` ({response.model}) | {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}

---
"""
        full_report = header + "\n" + clean_markdown

        return PolicyCheckResult(
            new_title=new_title,
            risk_level=risk_level,
            risk_score=risk_score,
            is_safe=is_safe,
            misleading_metadata_risk=misleading_risk,
            audience_alignment_status=audience_status,
            policy_issues_found=policy_issues,
            safe_title_recommendations=safe_titles,
            detailed_analysis=detailed_analysis,
            full_markdown_report=full_report,
            method_used=f"AI ({response.provider})",
            checked_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        )

    # -------------------------------------------------------------------------
    # Fallback Implementation (Offline / No API Key)
    # -------------------------------------------------------------------------

    def _create_fallback_result(
        self,
        new_title: str,
        past_titles: List[str],
        issues: List[str],
        risk_score: int,
        niche_topic: Optional[str],
    ) -> PolicyCheckResult:
        """Tạo kết quả đánh giá theo luật chuyên gia khi không có kết nối AI."""
        if risk_score >= 70:
            risk_level = PolicyRiskLevel.DANGER.value
            is_safe = False
            misleading_risk = "Cao"
        elif risk_score >= 35:
            risk_level = PolicyRiskLevel.WARNING.value
            is_safe = False
            misleading_risk = "Trung Bình"
        else:
            risk_level = PolicyRiskLevel.SAFE.value
            is_safe = True
            misleading_risk = "Thấp"

        audience_status = "Phù Hợp"
        if any("Lệch pha" in issue for issue in issues):
            audience_status = "Hơi Lệch Pha"

        if not issues:
            issues.append("✅ Không phát hiện cụm từ vi phạm chính sách hoặc clickbait lừa dối.")

        # Sinh các tiêu đề an toàn gợi ý theo thuật toán
        clean_base = re.sub(r"(!{2,}|\?{2,})", "", new_title).strip()
        safe_recommendations = [
            f"{clean_base} (Giải Mã Chi Tiết)",
            f"Sự Thật Về: {clean_base}",
            f"{clean_base} | Những Điều Bạn Chưa Biết",
        ]

        analysis = (
            f"Tiêu đề được đánh giá ở mức {risk_level} với điểm rủi ro {risk_score}/100. "
            f"Phát hiện {len(issues)} điểm cần lưu ý liên quan đến độ trung thực và tệp người xem."
        )

        icon = "🟢" if is_safe else ("🟡" if risk_level == PolicyRiskLevel.WARNING.value else "🔴")
        issues_formatted = "\n".join(f"- {iss}" for iss in issues)
        safe_formatted = "\n".join(f"{i}. \"{t}\"" for i, t in enumerate(safe_recommendations, 1))

        markdown_report = f"""# {icon} BÁO CÁO KIỂM DUYỆT CHÍNH SÁCH (RULE-BASED SCAN)
> **Tiêu đề kiểm tra**: *"{new_title}"*  
> **Mức độ rủi ro**: **{risk_level}** ({risk_score}/100)  
> **Nguy cơ Misleading Metadata**: **{misleading_risk}**  
> **Độ phù hợp khán giả**: **{audience_status}**  

---
### ⚠️ Các điểm nghi vấn phát hiện:
{issues_formatted}

---
### 💡 Gợi ý tiêu đề an toàn giữ nguyên CTR:
{safe_formatted}
"""

        return PolicyCheckResult(
            new_title=new_title,
            risk_level=risk_level,
            risk_score=risk_score,
            is_safe=is_safe,
            misleading_metadata_risk=misleading_risk,
            audience_alignment_status=audience_status,
            policy_issues_found=issues,
            safe_title_recommendations=safe_recommendations,
            detailed_analysis=analysis,
            full_markdown_report=markdown_report,
            method_used="Rule-Based Fallback",
            checked_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        )

    # -------------------------------------------------------------------------
    # Xuất Báo Cáo (.md / .txt)
    # -------------------------------------------------------------------------

    def export_report_to_markdown(
        self,
        result: PolicyCheckResult,
        output_path: Optional[Union[str, Path]] = None,
    ) -> Path:
        """Xuất báo cáo kiểm duyệt chính sách ra file Markdown (.md)."""
        if not output_path:
            clean_title = re.sub(r'[\\/*?:"<>|]', "", result.new_title)[:25].replace(" ", "_")
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = Path(f"Chinh_Sach_{clean_title}_{timestamp}.md")
        else:
            output_path = Path(output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(result.full_markdown_report)

        logger.info("Exported policy check report to markdown: %s", output_path)
        return output_path
