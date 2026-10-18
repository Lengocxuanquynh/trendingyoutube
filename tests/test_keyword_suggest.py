"""
Unit test kiểm thử module KeywordSuggester (scrapers/keyword_suggest.py).
Kiểm tra khả năng lấy gợi ý trực tiếp từ YouTube và mở rộng từ khóa ngách sâu (Deep Niche).
"""

import unittest
from scrapers.keyword_suggest import KeywordSuggester


class TestKeywordSuggester(unittest.TestCase):
    def setUp(self):
        self.suggester = KeywordSuggester(timeout=7)

    def test_basic_suggestions_vn(self):
        """Kiểm tra lấy từ khóa gợi ý tiếng Việt trực tiếp từ YouTube."""
        seed = "truyện ma"
        suggestions = self.suggester.get_suggestions(seed, country_code="VN", lang="vi")
        self.assertIsInstance(suggestions, list)
        self.assertGreater(len(suggestions), 5, "Cần lấy được ít nhất 5 gợi ý từ khóa")
        print(f"\n[Test Basic Suggestion VN] '{seed}' -> {len(suggestions)} gợi ý:")
        for s in suggestions[:5]:
            print(f"  - {s}")

    def test_basic_suggestions_en(self):
        """Kiểm tra lấy từ khóa gợi ý tiếng Anh cho thị trường quốc tế."""
        seed = "faceless youtube"
        suggestions = self.suggester.get_suggestions(seed, country_code="US", lang="en")
        self.assertIsInstance(suggestions, list)
        self.assertGreater(len(suggestions), 3)
        print(f"\n[Test Basic Suggestion EN] '{seed}' -> {len(suggestions)} gợi ý:")
        for s in suggestions[:5]:
            print(f"  - {s}")

    def test_empty_query(self):
        """Chuỗi rỗng trả về danh sách rỗng."""
        self.assertEqual(self.suggester.get_suggestions("   "), [])

    def test_caching(self):
        """Gọi lại cùng 1 từ khóa phải lấy từ cache mà không gọi mạng lại."""
        seed = "review phim"
        res1 = self.suggester.get_suggestions(seed)
        cache_key = f"{seed}_VN_vi"
        self.assertIn(cache_key, self.suggester._cache)
        res2 = self.suggester.get_suggestions(seed)
        self.assertEqual(res1, res2)

    def test_deep_niche_expansion(self):
        """Mở rộng từ khóa ngách sâu lên đến 30+ từ khóa độc nhất."""
        seed = "nhạc chill"
        deep_kws = self.suggester.get_deep_niche_keywords(
            seed_keyword=seed,
            country_code="VN",
            lang="vi",
            max_total=30
        )
        self.assertGreaterEqual(len(deep_kws), 20, "Cần mở rộng được ít nhất 20 từ khóa ngách")
        # Đảm bảo không trùng lặp
        self.assertEqual(len(deep_kws), len(set(k.lower() for k in deep_kws)))
        print(f"\n[Test Deep Expansion] '{seed}' mở rộng thành {len(deep_kws)} ngách sâu:")
        for kw in deep_kws[:7]:
            print(f"  * {kw}")

    def test_longtail_filter(self):
        """Lọc các từ khóa đuôi dài (>= 3 từ)."""
        sample_kws = [
            "nhạc",                     # 1 từ
            "nhạc chill",               # 2 từ
            "nhạc chill lofi buồn",     # 4 từ
            "nhạc chill ngủ ngon 2026", # 5 từ
            "lofi",                     # 1 từ
            "nhạc nhẹ thư giãn"         # 4 từ
        ]
        longtails = KeywordSuggester.filter_longtail_keywords(sample_kws, min_words=3)
        expected = [
            "nhạc chill lofi buồn",
            "nhạc chill ngủ ngon 2026",
            "nhạc nhẹ thư giãn"
        ]
        self.assertEqual(longtails, expected)


if __name__ == "__main__":
    unittest.main()
