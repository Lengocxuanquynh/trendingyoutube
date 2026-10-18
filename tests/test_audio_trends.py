"""
Unit Tests for Audio Trends Scraper (tests/test_audio_trends.py)
Tests audio trend extraction, preset definitions, title cleaning, popularity tagging, and yt-dlp mocking.
"""

import unittest
from unittest.mock import MagicMock, patch

from scrapers.audio_trends import (
    AUDIO_NICHE_PRESETS,
    AudioTrendItem,
    AudioTrendsScraper,
)


class TestAudioTrendsScraper(unittest.TestCase):
    def setUp(self):
        self.scraper = AudioTrendsScraper()

    def test_presets_availability(self):
        """Test preset niches are available for UI dropdowns."""
        presets = self.scraper.get_available_presets()
        self.assertIn("tiktok", presets)
        self.assertIn("lofi", presets)
        self.assertIn("horror", presets)
        self.assertIn("motivation", presets)
        self.assertIn("recap", presets)
        self.assertIn("funny", presets)
        self.assertIn("podcast", presets)
        self.assertGreaterEqual(len(presets), 7)

    def test_clean_audio_title(self):
        """Test cleaning of redundant tags from audio title."""
        dirty_title_1 = "See Tình - Hoàng Thùy Linh [Official Music Video]"
        cleaned_1 = self.scraper._clean_audio_title(dirty_title_1)
        self.assertNotIn("[Official Music Video]", cleaned_1)
        self.assertIn("See Tình", cleaned_1)

        dirty_title_2 = "Nhạc Lofi Chill Buồn (Full Audio Lyric 4K)"
        cleaned_2 = self.scraper._clean_audio_title(dirty_title_2)
        self.assertNotIn("Full Audio Lyric 4K", cleaned_2)

    def test_tag_popularity(self):
        """Test assigning popularity tags based on rank and views."""
        items = [
            AudioTrendItem(title="Track 1", artist="A", url="", video_id="1", view_count=10000000),
            AudioTrendItem(title="Track 2", artist="B", url="", video_id="2", view_count=2000000),
            AudioTrendItem(title="Track 3", artist="C", url="", video_id="3", view_count=500000),
            AudioTrendItem(title="Track 4", artist="D", url="", video_id="4", view_count=50000),
        ]
        self.scraper._tag_popularity(items)

        self.assertEqual(items[0].popularity_tag, "🚀 Siêu Hot Trend")
        self.assertIn("Hot Trend", items[0].popularity_tag)
        self.assertIn("Phổ Biến", items[1].popularity_tag)
        self.assertIn("Đang Lên", items[2].popularity_tag)
        self.assertIn("Tiềm Năng", items[3].popularity_tag)

    @patch("yt_dlp.YoutubeDL")
    def test_get_trending_audio_mock(self, mock_ydl_class):
        """Test get_trending_audio using mocked yt-dlp search."""
        mock_ydl = MagicMock()
        mock_ydl.extract_info.return_value = {
            "entries": [
                {
                    "id": "vid001",
                    "title": "Nhạc Nền Chill Buồn Không Lời [Official]",
                    "uploader": "Lofi Chill Channel",
                    "view_count": 1500000,
                    "duration": 180,
                    "thumbnail": "https://img.youtube.com/vi/vid001/hqdefault.jpg",
                    "upload_date": "20261010",
                },
                {
                    "id": "vid002",
                    "title": "Beat Nhẹ Nhàng Học Bài (Remix)",
                    "uploader": "Relax Music Studio",
                    "view_count": 800000,
                    "duration": 240,
                    "thumbnail": "https://img.youtube.com/vi/vid002/hqdefault.jpg",
                    "upload_date": "20261005",
                },
            ]
        }
        mock_ydl_class.return_value.__enter__.return_value = mock_ydl

        items = self.scraper.get_trending_audio(niche="lofi", region="VN", limit=2)

        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].video_id, "vid001")
        self.assertEqual(items[0].artist, "Lofi Chill Channel")
        self.assertEqual(items[0].view_count, 1500000)
        self.assertEqual(items[0].duration_seconds, 180)
        self.assertIn("Phổ Biến", items[0].popularity_tag)
        self.assertTrue(items[0].url.startswith("https://www.youtube.com/watch?v=vid001"))

    @patch("yt_dlp.YoutubeDL")
    def test_custom_query_override(self, mock_ydl_class):
        """Test custom query overrides preset search string."""
        mock_ydl = MagicMock()
        mock_ydl.extract_info.return_value = {"entries": []}
        mock_ydl_class.return_value.__enter__.return_value = mock_ydl

        self.scraper.get_trending_audio(
            custom_query="nhạc thiền tịnh tâm tĩnh lặng",
            limit=5,
        )

        args, _ = mock_ydl.extract_info.call_args
        self.assertIn("nhạc thiền tịnh tâm tĩnh lặng", args[0])


if __name__ == "__main__":
    unittest.main()
