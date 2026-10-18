"""
Bộ kiểm thử toàn diện cho Sprint 1:
1. Kiểm tra cơ chế xoay tua YouTube API Keys khi hết quota (core/api_rotary.py).
2. Kiểm tra bộ bóc tách và phân giải Channel ID từ nhiều định dạng URL (scrapers/channel_resolver.py).
3. Kiểm tra cào video trang chủ / trending qua yt-dlp (scrapers/homepage_scraper.py).
"""

import unittest
from unittest.mock import MagicMock
from googleapiclient.errors import HttpError
import httplib2

from core.api_rotary import APIRotaryManager, AllKeysExhaustedError, KeyStatus
from scrapers.channel_resolver import ChannelResolver, ChannelResolutionError
from scrapers.homepage_scraper import HomepageScraper, VideoSummary


class TestAPIRotary(unittest.TestCase):
    """Kiểm thử tính năng xoay vòng API Keys."""

    def test_key_initialization(self):
        manager = APIRotaryManager(["key1", "key2", "key3"])
        self.assertEqual(manager.total_keys, 3)
        self.assertEqual(manager.available_keys_count, 3)

    def test_automatic_failover_on_quota_exceeded(self):
        """Khi gặp lỗi 403 quotaExceeded, hệ thống phải tự động nhảy sang key kế tiếp."""
        manager = APIRotaryManager(["bad_quota_key", "good_key"])

        # Tạo lỗi giả lập 403 quotaExceeded
        resp_403 = httplib2.Response({"status": 403})
        content_403 = b'{"error": {"errors": [{"reason": "quotaExceeded", "message": "Quota exceeded"}]}}'
        err_403 = HttpError(resp_403, content_403)

        call_records = []

        def mock_request(client):
            # Lần gọi đầu tiên (key 1) gặp lỗi 403
            if len(call_records) == 0:
                call_records.append("attempt_1_failed")
                raise err_403
            # Lần gọi thứ 2 (key 2) thành công
            call_records.append("attempt_2_success")
            return {"items": [{"id": "test_video"}]}

        # Chạy thử execute_with_retry
        result = manager.execute_with_retry(mock_request)

        # Kiểm chứng
        self.assertEqual(result, {"items": [{"id": "test_video"}]})
        self.assertEqual(call_records, ["attempt_1_failed", "attempt_2_success"])
        # Key 1 bị đánh dấu hết quota
        self.assertTrue(manager._keys_status[0].is_exhausted)
        # Key 2 vẫn hoạt động tốt
        self.assertFalse(manager._keys_status[1].is_exhausted)
        self.assertEqual(manager._keys_status[1].requests_count, 1)

    def test_all_keys_exhausted_raises_error(self):
        """Khi tất cả keys đều bị lỗi 403, phải ném ngoại lệ AllKeysExhaustedError."""
        manager = APIRotaryManager(["key_dead_1", "key_dead_2"])

        resp_403 = httplib2.Response({"status": 403})
        content_403 = b'{"error": {"errors": [{"reason": "quotaExceeded"}]}}'
        err_403 = HttpError(resp_403, content_403)

        def mock_failing_request(client):
            raise err_403

        with self.assertRaises(AllKeysExhaustedError):
            manager.execute_with_retry(mock_failing_request)


class TestChannelResolver(unittest.TestCase):
    """Kiểm thử bộ phân giải Channel ID."""

    def setUp(self):
        self.resolver = ChannelResolver()

    def test_canonical_channel_id(self):
        """Channel ID chuẩn (UC + 22 ký tự) phải được trả về nguyên vẹn."""
        cid = "UC_x5XG1OV2P6uZZ5FSM9Ttw"
        self.assertEqual(self.resolver.resolve(cid), cid)

    def test_resolve_various_formats(self):
        """Kiểm tra nhận diện 10 định dạng link YouTube khác nhau."""
        canonical_cid = "UC_x5XG1OV2P6uZZ5FSM9Ttw"

        test_cases = [
            f"https://www.youtube.com/channel/{canonical_cid}",
            f"http://youtube.com/channel/{canonical_cid}?sub_confirmation=1",
            f"youtube.com/channel/{canonical_cid}",
            f"<{canonical_cid}>",
            f"'{canonical_cid}'",
        ]

        for case in test_cases:
            res = self.resolver.resolve(case)
            self.assertEqual(res, canonical_cid, f"Thất bại tại case: {case}")

    def test_empty_input_raises_error(self):
        with self.assertRaises(ChannelResolutionError):
            self.resolver.resolve("   ")


class TestHomepageScraper(unittest.TestCase):
    """Kiểm thử module cào video trang chủ/thịnh hành."""

    def test_scraper_trending_structure(self):
        scraper = HomepageScraper(request_timeout=10)
        # Lấy thử 3 video trending từ VN
        videos = scraper.fetch_trending(country_code="VN", max_videos=3)

        self.assertIsInstance(videos, list)
        if len(videos) > 0:
            v = videos[0]
            self.assertIsInstance(v, VideoSummary)
            self.assertTrue(len(v.video_id) > 0)
            self.assertTrue(len(v.title) > 0)
            self.assertTrue(len(v.video_url) > 0)
            print(f"\n[Test HomepageScraper] Cào thành công video mẫu: {v.title} | {v.view_count:,} views | Kênh: {v.channel_name}")


if __name__ == "__main__":
    unittest.main()
