"""
Unit Tests for SEO Cleaner (tests/test_seo_cleaner.py)
Tests rule-based pre-cleaning, 3-tier categorization (Channel Keywords, Default Tags, Trend Hooks),
AI optimization, fallback logic, and text report export.
"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from services.ai_manager import AIManager, AIResponse
from services.seo_cleaner import SEOCleaner, SEOCleanResult
from services.spy_analyzer import RecentVideoInfo, SpyAnalysisReport


class TestSEOCleaner(unittest.TestCase):
    def setUp(self):
        self.mock_ai_manager = MagicMock(spec=AIManager)
        self.cleaner = SEOCleaner(ai_manager=self.mock_ai_manager)
        self.temp_dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_pre_clean_data(self):
        """Test rule-based cleaning of noise, emojis, stop words, and numbers."""
        dirty_tags = [
            "truyện ma",
            "TRUYỆN MA",  # duplicate
            "🔥 cực hay 1080p 🔥",  # emoji & resolution noise
            "và",  # stop word
            "12345",  # pure numbers
            "nguyễn ngọc ngạn",
            "kinh dị đêm khuya",
            "a",  # too short
        ]
        dirty_titles = [
            "Truyện Ma Cực Hay - Bí Mật Ngôi Nhà Hoang | Tập 1 (Full HD)",
        ]

        cleaned, freq = self.cleaner._pre_clean_data(dirty_tags, dirty_titles)

        self.assertIn("truyện ma", [c.lower() for c in cleaned])
        self.assertIn("nguyễn ngọc ngạn", [c.lower() for c in cleaned])
        self.assertIn("kinh dị đêm khuya", [c.lower() for c in cleaned])
        # Stop words and numbers must be filtered out
        self.assertNotIn("và", cleaned)
        self.assertNotIn("12345", cleaned)
        self.assertNotIn("a", cleaned)

    def test_ai_optimization_success(self):
        """Test AI categorization into 3 tiers."""
        ai_reply = """```json
{
  "channel_keywords": [
    "truyện ma", "truyện ma có thật", "truyện ma làng quê", "truyện ma đình soạn",
    "nghe đọc truyện ma", "truyện kinh dị", "tâm linh việt nam", "truyện ma ban đêm",
    "bóng đè", "cõi âm", "chuyện lạ", "bí ẩn tâm linh", "ác mộng", "quỷ nhập tràng", "hồn ma"
  ],
  "default_tags": [
    "truyện ma audio", "truyện ma mới nhất", "truyện ma rùng rợn", "nghe truyện đêm khuya",
    "truyện ma dân gian", "chuyện tâm linh", "kể chuyện ma", "truyện kinh dị ngắn",
    "podcast truyện ma", "truyện ma audio 2026"
  ],
  "trend_hooks": [
    "Bí mật kinh hoàng", "Sự thật rùng rợn", "Không ngờ lại có thật",
    "Cảnh báo trước khi nghe", "Tiết lộ cõi âm", "Cấm kỵ ban đêm"
  ]
}
```

Báo cáo phân tích SEO ngách...
"""
        self.mock_ai_manager.generate_text.return_value = AIResponse(
            text=ai_reply,
            provider="gemini",
            model="gemini-1.5-flash",
            success=True,
        )

        sample_tags = ["truyện ma", "kinh dị", "audio", "tâm linh"]
        sample_titles = ["Truyện ma có thật đêm khuya"]

        res: SEOCleanResult = self.cleaner.optimize_seo(
            raw_tags=sample_tags,
            video_titles=sample_titles,
            niche_topic="Truyện Ma Audio",
        )

        self.assertEqual(len(res.channel_keywords), 15)
        self.assertEqual(len(res.default_tags), 10)
        self.assertGreaterEqual(len(res.trend_hooks), 6)
        self.assertIn("truyện ma", res.channel_keywords)
        self.assertIn("truyện ma audio", res.default_tags)
        self.assertIn("Bí mật kinh hoàng", res.trend_hooks)
        self.assertTrue(res.channel_keywords_csv.startswith("truyện ma,"))
        self.assertIn("AI (gemini)", res.method_used)
        self.assertIn("BỘ TỪ KHÓA TỐI ƯU SEO 3 TẦNG: TRUYỆN MA AUDIO", res.full_markdown_report)

    def test_rule_based_fallback_when_ai_offline(self):
        """Test rule-based fallback when AI call fails."""
        self.mock_ai_manager.generate_text.return_value = AIResponse(
            text="",
            provider="openai",
            model="gpt-4o-mini",
            success=False,
            error="Connection timeout",
        )

        sample_tags = [
            "khám phá đại dương", "sinh vật biển", "cá mập", "biển sâu",
            "vực mariana", "bí ẩn đại dương", "quái vật biển", "hố đen biển",
            "thế giới động vật", "thiên nhiên kỳ thú", "đáy biển sâu", "hải dương học"
        ]
        sample_titles = [
            "Bí mật kinh hoàng dưới đáy vực Mariana",
            "10 sinh vật đáng sợ nhất đại dương",
            "Sự thật rùng rợn về quái vật biển",
        ]

        res = self.cleaner.optimize_seo(
            raw_tags=sample_tags,
            video_titles=sample_titles,
            niche_topic="Khám Phá Đại Dương",
        )

        self.assertEqual(res.method_used, "Rule-Based Fallback")
        self.assertGreaterEqual(len(res.channel_keywords), 5)
        self.assertGreaterEqual(len(res.default_tags), 3)
        self.assertGreaterEqual(len(res.trend_hooks), 3)
        # Should detect hook word from titles
        hooks_text = " ".join(res.trend_hooks).lower()
        self.assertTrue("bí mật" in hooks_text or "sự thật" in hooks_text or "đại dương" in hooks_text)

    def test_optimize_with_competitor_reports(self):
        """Test ingesting tags and titles directly from SpyAnalysisReport objects."""
        rep = SpyAnalysisReport(
            channel_id="UC001",
            channel_name="Kênh Đối Thủ 1",
            recent_videos=[
                RecentVideoInfo(
                    video_id="v1",
                    title="Khám phá vũ trụ bao la",
                    tags=["vũ trụ", "thiên văn", "hố đen"],
                ),
                RecentVideoInfo(
                    video_id="v2",
                    title="Bí ẩn sao Hỏa chưa từng tiết lộ",
                    tags=["sao hỏa", "vũ trụ", "nasa"],
                ),
            ],
        )

        # AI mock failure to verify extraction flow works through fallback
        self.mock_ai_manager.generate_text.return_value = AIResponse(
            text="",
            provider="gemini",
            model="gemini-1.5-flash",
            success=False,
        )

        res = self.cleaner.optimize_seo(
            competitor_reports=[rep],
            niche_topic="Khám Phá Vũ Trụ",
        )

        self.assertGreater(res.raw_tags_count, 0)
        self.assertTrue(any("vũ trụ" in k.lower() for k in res.channel_keywords))

    def test_export_to_txt(self):
        """Test exporting 3-tier keywords to txt for 1-click copy."""
        res = SEOCleanResult(
            niche_topic="Top Bí Ẩn",
            channel_keywords=["bí ẩn", "kỳ lạ", "vũ trụ"],
            default_tags=["top bí ẩn", "khám phá"],
            trend_hooks=["Bí mật kinh hoàng", "Sự thật không ngờ"],
            channel_keywords_csv="bí ẩn, kỳ lạ, vũ trụ",
            default_tags_csv="top bí ẩn, khám phá",
            trend_hooks_csv="Bí mật kinh hoàng, Sự thật không ngờ",
            method_used="AI (gemini)",
            created_at="2026-10-17 12:00:00 UTC",
        )

        out_path = Path(self.temp_dir.name) / "test_seo.txt"
        saved = self.cleaner.export_to_txt(res, output_path=out_path)

        self.assertTrue(saved.is_file())
        with open(saved, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("[MỤC 1] TỪ KHÓA CHÍNH CỦA KÊNH", content)
        self.assertIn("bí ẩn, kỳ lạ, vũ trụ", content)
        self.assertIn("[MỤC 2] THẺ MẶC ĐỊNH VIDEO", content)
        self.assertIn("top bí ẩn, khám phá", content)
        self.assertIn("[MỤC 3] TỪ KHÓA TREND GIẬT TÍT", content)
        self.assertIn("Bí mật kinh hoàng, Sự thật không ngờ", content)


if __name__ == "__main__":
    unittest.main()
