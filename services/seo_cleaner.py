"""
SEO Cleaner Service Module (services/seo_cleaner.py)
Bộ lọc rác từ khóa & Gom nhóm SEO 3 tầng chuẩn thuật toán YouTube Studio.

Chức năng chính:
- Thu thập và tổng hợp toàn bộ thẻ tags, từ khóa tiêu đề từ một hoặc nhiều kênh đối thủ.
- Bộ lọc thô quy tắc (Rule-based Pre-cleaner): Loại bỏ ký tự vỡ font, emoji rác, số view giả, từ nối thừa.
- AI Optimizer: Phân loại thông minh thành 3 tầng metadata chuẩn YouTube:
  1. Mục 1 - Channel Keywords (15 từ khóa bao quát định vị kênh).
  2. Mục 2 - Default Video Tags (10 thẻ cốt lõi gắn cho mọi video).
  3. Mục 3 - Trend Hooks (Bộ từ khóa giật tít, kích thích click chuột CTR cao cho Tiêu đề & Thumbnail).
- Thuật toán Fallback xác định: Đảm bảo vẫn tạo ra 3 nhóm SEO chuẩn ngay cả khi không có kết nối AI.
- Hỗ trợ xuất ra dạng CSV/Text copy 1-click và Markdown báo cáo.
"""

import json
import logging
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from services.ai_manager import AIManager, AIResponse
from services.spy_analyzer import RecentVideoInfo, SpyAnalysisReport

logger = logging.getLogger(__name__)

# Danh sách từ dừng (Stop words) & từ rác thường gặp trong tags/tiêu đề YouTube
DEFAULT_STOP_WORDS: Set[str] = {
    "và", "của", "là", "cho", "với", "các", "những", "được", "trong", "một",
    "khi", "đã", "sẽ", "đang", "thì", "mà", "bị", "ở", "tại", "từ", "ra",
    "vào", "lại", "gì", "ai", "sao", "thế", "nào", "này", "đó", "kia",
    "the", "and", "or", "to", "in", "of", "for", "with", "a", "an", "on",
    "at", "by", "from", "up", "about", "into", "over", "after", "is", "are",
    "was", "were", "be", "been", "being", "have", "has", "had", "do", "does",
    "did", "but", "if", "then", "else", "when", "where", "why", "how", "all",
    # Từ rác view / độ phân giải
    "1080p", "4k", "720p", "hd", "full hd", "official", "video", "clip",
    "shorts", "short", "tiktok", "reels", "2020", "2021", "2022", "2023",
    "2024", "2025", "2026", "new", "mới", "hay nhất", "tập", "full",
}

# Các từ khóa kích thích tò mò (Curiosity / Emotional Hook Words)
COMMON_HOOK_WORDS: Set[str] = {
    "bí mật", "sự thật", "kinh hoàng", "rùng rợn", "không ngờ", "tử thần",
    "cấm kỵ", "kỳ lạ", "đáng sợ", "chưa từng biết", "tiết lộ", "bi kịch",
    "sốc", "nguy hiểm", "bị ẩn", "thảm họa", "lừa đảo", "giải mã", "cảnh báo",
    "secret", "shocking", "truth", "mystery", "forbidden", "unbelievable",
    "dark", "terrifying", "warning", "exposed", "deadly", "danger",
}


@dataclass
class SEOCleanResult:
    """Kết quả lọc rác và gom nhóm SEO 3 tầng."""
    niche_topic: str
    channel_keywords: List[str]  # ~15 từ khóa bao quát định danh kênh
    default_tags: List[str]      # ~10 thẻ mặc định gắn cho video
    trend_hooks: List[str]       # Các cụm từ giật tít, tăng CTR

    # Chỉ số thống kê
    raw_tags_count: int = 0
    cleaned_tags_count: int = 0

    # Chuỗi phân cách bởi dấu phẩy để 1-click copy vào YouTube Studio
    channel_keywords_csv: str = ""
    default_tags_csv: str = ""
    trend_hooks_csv: str = ""

    full_markdown_report: str = ""
    method_used: str = "AI"  # "AI" hoặc "Rule-Based Fallback"
    created_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class SEOCleaner:
    """
    Dịch vụ lọc rác và tối ưu hóa SEO 3 tầng từ đối thủ.
    """

    SYSTEM_PROMPT = """Bạn là một chuyên gia YouTube SEO & Metadata Algorithm hàng đầu thế giới.
Nhiệm vụ của bạn là tiếp nhận danh sách từ khóa, thẻ tags và tiêu đề được cào từ các kênh đối thủ trong một ngách cụ thể, sau đó:
1. LOẠI BỎ TRIỆT ĐỂ:
   - Các từ vô nghĩa, từ nối rác (the, and, of, và, của, là...), lỗi font, ký tự lạ.
   - Tên riêng thương hiệu cá nhân của đối thủ (trừ khi là tên chủ đề chung).
   - Các từ số lượng rác (1080p, 4k, tập 1, full hd, 2024, 2025...).
2. PHÂN NHÓM CHUẨN XÁC THÀNH 3 MỤC:
   - Mục 1: Channel Keywords (Đúng 15 từ khóa): Từ khóa lớn, bao quát toàn bộ ngách, dùng để dán vào Cài đặt Kênh (Channel Settings) giúp thuật toán YouTube định vị ngách.
   - Mục 2: Default Video Tags (Đúng 10 thẻ): Các thẻ tag cốt lõi, áp dụng mặc định cho mọi video khi tải lên.
   - Mục 3: Trend Hooks (Khoảng 10-15 cụm từ): Bộ từ khóa giật tít, kích thích tò mò, đẩy tỷ lệ nhấp chuột CTR cao (để lồng vào Tiêu đề và Thumbnail).

YÊU CẦU: Trả về JSON chuẩn trong khối ```json ... ``` theo cấu trúc định sẵn."""

    def __init__(self, ai_manager: Optional[AIManager] = None):
        """
        Khởi tạo SEOCleaner.
        :param ai_manager: Thể hiện AIManager (nếu None sẽ tự tạo mặc định).
        """
        self.ai_manager = ai_manager or AIManager()

    def optimize_seo(
        self,
        raw_tags: Optional[List[str]] = None,
        video_titles: Optional[List[str]] = None,
        competitor_reports: Optional[List[Union[SpyAnalysisReport, Dict[str, Any]]]] = None,
        niche_topic: str = "YouTube Niche",
        provider: Optional[str] = None,
        model: Optional[str] = None,
    ) -> SEOCleanResult:
        """
        Lọc rác và gom nhóm SEO 3 tầng từ danh sách tags/tiêu đề hoặc báo cáo kênh đối thủ.
        
        :param raw_tags: Danh sách thẻ tag thô.
        :param video_titles: Danh sách tiêu đề video thô.
        :param competitor_reports: Danh sách báo cáo phân tích đối thủ (SpyAnalysisReport).
        :param niche_topic: Tên chủ đề ngách (ví dụ: "Truyện ma audio", "Bí ẩn đại dương").
        :param provider: Tùy chọn override nhà cung cấp AI.
        :param model: Tùy chọn override model AI.
        :return: SEOCleanResult chứa 3 nhóm từ khóa tối ưu.
        """
        all_tags: List[str] = list(raw_tags or [])
        all_titles: List[str] = list(video_titles or [])

        # Trích xuất dữ liệu từ danh sách báo cáo đối thủ (nếu có)
        if competitor_reports:
            for rep in competitor_reports:
                if isinstance(rep, SpyAnalysisReport):
                    for vid in rep.recent_videos:
                        if vid.title:
                            all_titles.append(vid.title)
                        if vid.tags:
                            all_tags.extend(vid.tags)
                elif isinstance(rep, dict):
                    for vid in rep.get("recent_videos", []):
                        if isinstance(vid, dict):
                            t = vid.get("title")
                            if t:
                                all_titles.append(t)
                            tags = vid.get("tags")
                            if isinstance(tags, list):
                                all_tags.extend(tags)

        raw_count = len(all_tags) + len(all_titles)

        # 1. Tiền xử lý lọc thô (Rule-based Pre-clean)
        pre_cleaned_tags, tag_frequencies = self._pre_clean_data(all_tags, all_titles)
        cleaned_count = len(pre_cleaned_tags)

        # 2. Thử gọi AI để phân loại 3 tầng
        ai_result = self._optimize_with_ai(
            niche_topic=niche_topic,
            tags=pre_cleaned_tags,
            titles=all_titles[:30],
            tag_frequencies=tag_frequencies,
            provider=provider,
            model=model,
        )

        if ai_result:
            channel_kw, default_tags, trend_hooks, md_report, p_used = ai_result
            method = f"AI ({p_used})"
        else:
            # 3. Fallback xác định (Rule-based Fallback) khi AI không khả dụng
            logger.info("Using Rule-based Fallback for SEO optimization.")
            channel_kw, default_tags, trend_hooks = self._rule_based_fallback(
                pre_cleaned_tags, all_titles, tag_frequencies, niche_topic
            )
            md_report = self._generate_fallback_markdown(
                niche_topic, channel_kw, default_tags, trend_hooks
            )
            method = "Rule-Based Fallback"

        # Chuẩn hóa chuỗi CSV ngăn cách bằng dấu phẩy
        channel_csv = ", ".join(channel_kw)
        default_csv = ", ".join(default_tags)
        hooks_csv = ", ".join(trend_hooks)

        return SEOCleanResult(
            niche_topic=niche_topic,
            channel_keywords=channel_kw,
            default_tags=default_tags,
            trend_hooks=trend_hooks,
            raw_tags_count=raw_count,
            cleaned_tags_count=cleaned_count,
            channel_keywords_csv=channel_csv,
            default_tags_csv=default_csv,
            trend_hooks_csv=hooks_csv,
            full_markdown_report=md_report,
            method_used=method,
            created_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        )

    # -------------------------------------------------------------------------
    # Rule-Based Pre-Cleaning Engine
    # -------------------------------------------------------------------------

    def _pre_clean_data(
        self, tags: List[str], titles: List[str]
    ) -> Tuple[List[str], Counter]:
        """
        Tiền xử lý làm sạch dữ liệu:
        - Xóa emoji, biểu tượng rác, ký tự vỡ font.
        - Xóa thẻ quá ngắn (< 2 ký tự) hoặc quá dài (> 50 ký tự).
        - Đếm tần suất xuất hiện.
        """
        cleaned_counter: Counter = Counter()

        # Xử lý tags
        for t in tags:
            clean = self._clean_single_string(t)
            if clean and clean.lower() not in DEFAULT_STOP_WORDS:
                cleaned_counter[clean] += 1

        # Xử lý trích cụm từ từ tiêu đề
        for title in titles:
            # Tách tiêu đề theo dấu gạch đứng, dấu gạch ngang, dấu hai chấm
            parts = re.split(r"[|\-–—:•\(\)\[\]]", title)
            for part in parts:
                clean = self._clean_single_string(part)
                if clean and len(clean.split()) <= 5 and clean.lower() not in DEFAULT_STOP_WORDS:
                    cleaned_counter[clean] += 1

        # Danh sách thẻ đã làm sạch sắp xếp theo tần suất xuất hiện nhiều nhất
        sorted_tags = [item for item, _ in cleaned_counter.most_common(150)]
        return sorted_tags, cleaned_counter

    def _clean_single_string(self, text: str) -> str:
        """Làm sạch một chuỗi đơn lẻ."""
        if not text:
            return ""
        # Loại bỏ emoji và ký tự điều khiển
        text = re.sub(r"[^\w\s\u00C0-\u1EF9]", " ", text)
        # Loại bỏ khoảng trắng thừa
        text = re.sub(r"\s+", " ", text).strip()
        # Loại bỏ nếu chuỗi chỉ toàn số
        if text.isdigit() or len(text) < 2 or len(text) > 55:
            return ""
        return text

    # -------------------------------------------------------------------------
    # AI Optimization Engine
    # -------------------------------------------------------------------------

    def _optimize_with_ai(
        self,
        niche_topic: str,
        tags: List[str],
        titles: List[str],
        tag_frequencies: Counter,
        provider: Optional[str] = None,
        model: Optional[str] = None,
    ) -> Optional[Tuple[List[str], List[str], List[str], str, str]]:
        """Gửi dữ liệu đã tiền xử lý tới AI để phân nhóm 3 tầng chuẩn SEO."""
        top_tags_str = ", ".join(tags[:80]) if tags else "Không có thẻ tag cụ thể"
        titles_sample = "\n".join(f"- {t}" for t in titles[:15]) if titles else "Không có tiêu đề mẫu"

        prompt = f"""Dưới đây là dữ liệu tổng hợp các từ khóa, tags và tiêu đề từ các kênh đối thủ trong ngách: "{niche_topic}".

---
DANH SÁCH THẺ TAGS THU THẬP ĐƯỢC (ĐÃ SẮP XẾP THEO TẦN SUẤT):
{top_tags_str}

MẪU TIÊU ĐỀ VIDEO ĐỐI THỦ:
{titles_sample}
---

YÊU CẦU:
Hãy phân loại và làm sạch thành 3 nhóm từ khóa chuẩn YouTube Studio.
Trả về định dạng JSON ở đầu trong khối ```json ... ```:

```json
{{
  "channel_keywords": [
    "từ khóa 1", "từ khóa 2", "từ khóa 3", "từ khóa 4", "từ khóa 5",
    "từ khóa 6", "từ khóa 7", "từ khóa 8", "từ khóa 9", "từ khóa 10",
    "từ khóa 11", "từ khóa 12", "từ khóa 13", "từ khóa 14", "từ khóa 15"
  ],
  "default_tags": [
    "thẻ mặc định 1", "thẻ mặc định 2", "thẻ mặc định 3", "thẻ mặc định 4", "thẻ mặc định 5",
    "thẻ mặc định 6", "thẻ mặc định 7", "thẻ mặc định 8", "thẻ mặc định 9", "thẻ mặc định 10"
  ],
  "trend_hooks": [
    "hook 1", "hook 2", "hook 3", "hook 4", "hook 5",
    "hook 6", "hook 7", "hook 8", "hook 9", "hook 10"
  ]
}}
```

Sau khối JSON, hãy viết phần **BÁO CÁO PHÂN TÍCH SEO NGÁCH (MARKDOWN)** giải thích ngắn gọn lý do chọn bộ từ khóa và hướng dẫn cách chèn vào YouTube Studio.
"""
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
            bracket_match = re.search(r"(\{\s*\"channel_keywords\".*?\})", response.text, re.DOTALL)
            if bracket_match:
                try:
                    json_data = json.loads(bracket_match.group(1))
                except Exception:
                    pass

        channel_kw = json_data.get("channel_keywords", [])
        default_tags = json_data.get("default_tags", [])
        trend_hooks = json_data.get("trend_hooks", [])

        # Kiểm tra nếu kết quả parse hợp lệ
        if not channel_kw or not default_tags:
            return None

        # Làm sạch các phần tử
        channel_kw = [str(k).strip() for k in channel_kw if str(k).strip()][:15]
        default_tags = [str(k).strip() for k in default_tags if str(k).strip()][:10]
        trend_hooks = [str(k).strip() for k in trend_hooks if str(k).strip()][:15]

        # Chuẩn bị báo cáo Markdown
        clean_markdown = re.sub(r"```(?:json)?\s*\{.*?\}\s*```", "", response.text, flags=re.DOTALL).strip()
        header = f"""# 🚀 BỘ TỪ KHÓA TỐI ƯU SEO 3 TẦNG: {niche_topic.upper()}
> **Công cụ**: AI Engine (`{response.provider.upper()}` - {response.model})  
> **Thời gian tạo**: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}

---
### 📌 1. Channel Keywords (Từ khóa chính của kênh - 15 từ)
*Dán vào: YouTube Studio > Cài đặt (Settings) > Kênh (Channel) > Thông tin cơ bản (Basic info) > Từ khóa (Keywords)*
```text
{', '.join(channel_kw)}
```

---
### 🏷️ 2. Default Video Tags (Thẻ mặc định video - 10 thẻ)
*Dán vào: YouTube Studio > Cài đặt (Settings) > Chế độ mặc định cho video tải lên (Upload defaults) > Thẻ (Tags)*
```text
{', '.join(default_tags)}
```

---
### ⚡ 3. Trend Hooks (Từ khóa kích thích click / Giật tít)
*Sử dụng trong Tiêu đề video hoặc Text nổi bật trên Thumbnail:*
```text
{', '.join(trend_hooks)}
```

---
### 📊 Báo cáo phân tích chuyên sâu:
"""
        full_md = header + "\n" + clean_markdown
        return channel_kw, default_tags, trend_hooks, full_md, response.provider

    # -------------------------------------------------------------------------
    # Rule-Based Fallback Engine
    # -------------------------------------------------------------------------

    def _rule_based_fallback(
        self,
        tags: List[str],
        titles: List[str],
        tag_frequencies: Counter,
        niche_topic: str,
    ) -> Tuple[List[str], List[str], List[str]]:
        """
        Thuật toán phân loại theo quy tắc thống kê khi không có kết nối AI.
        Đảm bảo tool luôn hoạt động 100% trong mọi điều kiện offline/hết quota.
        """
        # Phân bổ linh hoạt giữa Channel Keywords và Default Tags
        channel_keywords: List[str] = []
        default_tags: List[str] = []

        if niche_topic:
            channel_keywords.append(niche_topic)
            default_tags.append(f"{niche_topic} mới nhất")

        # Duyệt qua các tag đã lọc
        for idx, t in enumerate(tags):
            if t.lower() == niche_topic.lower():
                continue
            # Chia sẻ luân phiên để cả 2 nhóm đều có dữ liệu
            if len(channel_keywords) < 15 and (idx % 2 == 0 or len(default_tags) >= 10):
                if t not in channel_keywords:
                    channel_keywords.append(t)
            elif len(default_tags) < 10:
                if t not in default_tags:
                    default_tags.append(t)

        # Nếu Default Tags vẫn chưa đủ 10, lấy thêm từ tags (dù đã có ở channel keywords)
        for t in tags:
            if len(default_tags) >= 10:
                break
            if t not in default_tags:
                default_tags.append(t)

        # Nếu Channel Keywords chưa đủ 15, lấy thêm
        for t in tags:
            if len(channel_keywords) >= 15:
                break
            if t not in channel_keywords:
                channel_keywords.append(t)

        # Nếu dữ liệu đầu vào quá ít, tự động tạo các biến thể đuôi phổ biến của ngách
        if len(default_tags) < 10 and niche_topic:
            suffixes = ["mới nhất", "hay nhất", "tổng hợp", "đầy đủ", "khám phá", "audio", "full"]
            for s in suffixes:
                candidate = f"{niche_topic} {s}"
                if candidate not in default_tags:
                    default_tags.append(candidate)
                if len(default_tags) >= 10:
                    break

        # Nhóm 3: Trend Hooks - Trích xuất các cụm từ chứa Hook Words từ Tiêu đề
        found_hooks: List[str] = []
        for title in titles:
            for hw in COMMON_HOOK_WORDS:
                if hw in title.lower():
                    # Trích xuất vế chứa hook word
                    matches = re.findall(rf"([^|\-–—:•\(\)\[\]]*{re.escape(hw)}[^|\-–—:•\(\)\[\]]*)", title, re.IGNORECASE)
                    for m in matches:
                        clean_hook = self._clean_single_string(m)
                        if clean_hook and clean_hook not in found_hooks:
                            found_hooks.append(clean_hook)

        # Bổ sung các cụm từ hook tiêu chuẩn nếu chưa đủ
        default_base_hooks = [
            f"Bí mật {niche_topic}",
            f"Sự thật về {niche_topic}",
            f"Những điều kỳ lạ về {niche_topic}",
            f"Khám phá {niche_topic} kinh hoàng",
            f"Giải mã {niche_topic} ít ai biết",
            f"Cảnh báo trước khi xem {niche_topic}",
            f"Top bí ẩn {niche_topic}",
            f"Không ngờ {niche_topic} lại như vậy",
        ]
        for dh in default_base_hooks:
            if dh not in found_hooks:
                found_hooks.append(dh)

        trend_hooks = found_hooks[:12]
        return channel_keywords, default_tags, trend_hooks

    def _generate_fallback_markdown(
        self,
        niche_topic: str,
        channel_kw: List[str],
        default_tags: List[str],
        trend_hooks: List[str],
    ) -> str:
        """Tạo báo cáo Markdown cho chế độ Rule-based Fallback."""
        return f"""# 🚀 BỘ TỪ KHÓA TỐI ƯU SEO 3 TẦNG: {niche_topic.upper()}
> **Phương pháp tối ưu**: Phân tích tần suất thống kê n-gram (Rule-Based Fallback)  
> **Thời gian tạo**: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}

---
### 📌 1. Channel Keywords (Từ khóa chính của kênh - {len(channel_kw)} từ)
*Dán vào: YouTube Studio > Cài đặt (Settings) > Kênh (Channel) > Thông tin cơ bản (Basic info) > Từ khóa (Keywords)*
```text
{', '.join(channel_kw)}
```

---
### 🏷️ 2. Default Video Tags (Thẻ mặc định video - {len(default_tags)} thẻ)
*Dán vào: YouTube Studio > Cài đặt (Settings) > Chế độ mặc định cho video tải lên (Upload defaults) > Thẻ (Tags)*
```text
{', '.join(default_tags)}
```

---
### ⚡ 3. Trend Hooks (Từ khóa kích thích click / Giật tít - {len(trend_hooks)} cụm từ)
*Sử dụng trong Tiêu đề video hoặc Text nổi bật trên Thumbnail để tăng CTR:*
```text
{', '.join(trend_hooks)}
```
"""

    # -------------------------------------------------------------------------
    # Xuất báo cáo ra file (.txt / .md)
    # -------------------------------------------------------------------------

    def export_to_txt(
        self,
        result: SEOCleanResult,
        output_path: Optional[Union[str, Path]] = None,
    ) -> Path:
        """Xuất bộ từ khóa 3 tầng ra file Text định dạng 1-click copy tiện lợi."""
        if not output_path:
            clean_topic = re.sub(r'[\\/*?:"<>|]', "", result.niche_topic).replace(" ", "_")
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = Path(f"SEO_3_Tang_{clean_topic}_{timestamp}.txt")
        else:
            output_path = Path(output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        content = f"""======================================================================
BỘ TỪ KHÓA TỐI ƯU SEO YOUTUBE 3 TẦNG (1-CLICK COPY)
Ngách: {result.niche_topic} | Phương pháp: {result.method_used}
Ngày tạo: {result.created_at}
======================================================================

[MỤC 1] TỪ KHÓA CHÍNH CỦA KÊNH (CHANNEL KEYWORDS - 15 TỪ)
(Copy toàn bộ dòng dưới và dán vào Cài đặt Kênh trong YouTube Studio):
{result.channel_keywords_csv}

----------------------------------------------------------------------
[MỤC 2] THẺ MẶC ĐỊNH VIDEO (DEFAULT VIDEO TAGS - 10 THẺ)
(Copy toàn bộ dòng dưới và dán vào Cài đặt Tải lên Mặc định):
{result.default_tags_csv}

----------------------------------------------------------------------
[MỤC 3] TỪ KHÓA TREND GIẬT TÍT & THUMBNAIL HOOKS
(Sử dụng để lồng ghép vào Tiêu đề và Thumbnail kích thích CTR):
{result.trend_hooks_csv}

======================================================================
"""
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(content)

        logger.info("Exported SEO keywords to text file: %s", output_path)
        return output_path
