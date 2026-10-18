"""
YouTube Keyword Suggestion Module
Gọi API gợi ý trực tiếp của YouTube (suggestqueries.google.com) để lấy hàng chục/hàng trăm từ khóa ngách liên quan.
Hoàn toàn miễn phí, 0 tốn Quota Google Data API, tốc độ phản hồi cực nhanh.
Hỗ trợ mở rộng từ khóa đuôi dài (Long-tail keywords) và mở rộng ma trận Alphabet / Modifier.
"""

from typing import List, Dict, Any, Optional, Set
import logging
import string
from urllib.parse import quote
import requests

logger = logging.getLogger(__name__)

SUGGEST_URL = "http://suggestqueries.google.com/complete/search"

# Header chuẩn giả lập trình duyệt
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "vi,en-US;q=0.9,en;q=0.8",
}

# Các modifier phổ biến để mở rộng ngách theo ý định tìm kiếm
COMMON_MODIFIERS_VN = [
    "mới nhất", "hay nhất", "tổng hợp", "hướng dẫn", "review", 
    "cho người mới", "full", "ngắn", "viral", "top"
]

COMMON_MODIFIERS_EN = [
    "best", "top", "tutorial", "review", "for beginners", 
    "summary", "explained", "compilation", "viral", "tips"
]


class KeywordSuggester:
    """
    Bộ công cụ cào và mở rộng từ khóa ngách từ hệ thống gợi ý tìm kiếm của YouTube.
    """

    def __init__(self, timeout: int = 5):
        self.timeout = timeout
        self._cache: Dict[str, List[str]] = {}

    def get_suggestions(
        self, 
        query: str, 
        country_code: str = "VN", 
        lang: str = "vi"
    ) -> List[str]:
        """
        Lấy danh sách từ khóa gợi ý trực tiếp từ YouTube khi người dùng gõ từ khóa.

        Args:
            query: Từ khóa gốc (ví dụ: "truyện ma", "recap phim", "crypto")
            country_code: Mã quốc gia (VN, US, GB, JP, ...)
            lang: Mã ngôn ngữ (vi, en, ja, ...)

        Returns:
            Danh sách các chuỗi từ khóa gợi ý (khoảng 10-15 từ).
        """
        clean_q = query.strip()
        if not clean_q:
            return []

        cache_key = f"{clean_q.lower()}_{country_code}_{lang}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        params = {
            "client": "firefox",
            "ds": "yt",  # ds=yt: Nguồn từ khóa chuyên biệt của YouTube
            "q": clean_q,
            "hl": lang.lower(),
            "gl": country_code.upper()
        }

        try:
            resp = requests.get(SUGGEST_URL, params=params, headers=HEADERS, timeout=self.timeout)
            if resp.status_code == 200:
                data = resp.json()
                # Định dạng trả về: [query, [sug1, sug2, ...], ...]
                if len(data) >= 2 and isinstance(data[1], list):
                    raw_suggestions = data[1]
                    # Loại bỏ khoảng trắng thừa và ký tự rác
                    cleaned = [s.strip() for s in raw_suggestions if s and s.strip()]
                    self._cache[cache_key] = cleaned
                    return cleaned
        except Exception as e:
            logger.warning(f"Lỗi khi lấy YouTube suggestions cho '{clean_q}': {e}")

        return []

    def get_deep_niche_keywords(
        self,
        seed_keyword: str,
        country_code: str = "VN",
        lang: str = "vi",
        use_modifiers: bool = True,
        use_alphabet: bool = True,
        max_total: int = 60
    ) -> List[str]:
        """
        Mở rộng từ khóa ngách sâu (Deep Niche Expansion) bằng cách kết hợp:
        1. Gợi ý cấp 1 từ keyword gốc.
        2. Mở rộng theo các tiền tố/hậu tố xu hướng (Modifiers).
        3. Mở rộng theo bảng chữ cái A-Z (Alphabet matrix).

        Args:
            seed_keyword: Từ khóa hạt giống (Seed Keyword).
            country_code: Mã quốc gia.
            lang: Ngôn ngữ.
            use_modifiers: Có thêm các từ mở rộng ý định tìm kiếm không.
            use_alphabet: Có quét A-Z không.
            max_total: Số lượng từ khóa tối đa cần gom.

        Returns:
            Danh sách từ khóa ngách đã được lọc trùng lặp và sắp xếp tối ưu.
        """
        clean_seed = seed_keyword.strip()
        if not clean_seed:
            return []

        seen: Set[str] = set()
        results: List[str] = []

        def _add(kws: List[str]):
            for kw in kws:
                kw_clean = kw.strip().lower()
                if kw_clean and kw_clean not in seen:
                    seen.add(kw_clean)
                    results.append(kw.strip())
                    if len(results) >= max_total:
                        return True
            return False

        # 1. Gợi ý trực tiếp cấp 1
        base_suggestions = self.get_suggestions(clean_seed, country_code=country_code, lang=lang)
        if _add(base_suggestions):
            return results

        # 2. Mở rộng với Modifiers
        if use_modifiers:
            modifiers = COMMON_MODIFIERS_VN if country_code.upper() == "VN" else COMMON_MODIFIERS_EN
            for mod in modifiers:
                query_mod = f"{clean_seed} {mod}"
                sugs = self.get_suggestions(query_mod, country_code=country_code, lang=lang)
                if _add(sugs):
                    return results

        # 3. Mở rộng qua ma trận Alphabet A-Z (hậu tố)
        if use_alphabet and len(results) < max_total:
            # Chọn các chữ cái phổ biến để quét nhanh
            scan_chars = string.ascii_lowercase[:15]  # a -> o
            for ch in scan_chars:
                query_char = f"{clean_seed} {ch}"
                sugs = self.get_suggestions(query_char, country_code=country_code, lang=lang)
                if _add(sugs):
                    return results

        # 4. Gợi ý cấp 2 từ top 3 từ khóa đầu tiên
        for sub_seed in base_suggestions[:3]:
            if sub_seed.lower() != clean_seed.lower():
                sugs = self.get_suggestions(sub_seed, country_code=country_code, lang=lang)
                if _add(sugs):
                    return results

        return results

    def get_basic_suggestions(self, query: str, country_code: str = "VN", lang: str = "vi") -> List[str]:
        """Alias cho get_suggestions."""
        return self.get_suggestions(query=query, country_code=country_code, lang=lang)

    def expand_niche_matrix(self, seed_keyword: str, country_code: str = "VN", lang: str = "vi", max_results: int = 30) -> List[str]:
        """Alias cho get_deep_niche_keywords."""
        return self.get_deep_niche_keywords(seed_keyword=seed_keyword, country_code=country_code, lang=lang, max_total=max_results)


    @staticmethod
    def filter_longtail_keywords(keywords: List[str], min_words: int = 3) -> List[str]:
        """
        Lọc ra các từ khóa đuôi dài (Long-tail keywords) có độ cạnh tranh thấp,
        thích hợp nhất cho các kênh mới làm Faceless / ngách ngách nhỏ.

        Args:
            keywords: Danh sách từ khóa
            min_words: Số lượng từ tối thiểu (mặc định >= 3 từ)

        Returns:
            Danh sách từ khóa đuôi dài.
        """
        longtails = []
        for kw in keywords:
            words = kw.strip().split()
            if len(words) >= min_words:
                longtails.append(kw)
        return longtails
