"""
Unit test kiểm thử dịch vụ AutoHunter (services/auto_hunter.py).
Kiểm tra khả năng tự động duyệt từ khóa ngách, gom kênh đạt tiêu chí lọc và tự dừng khi đủ số lượng.
"""

import unittest
from unittest.mock import MagicMock, patch
from core.filter_engine import FilterCriteria, ChannelStats
from services.auto_hunter import AutoHunter, AutoHunterProgress


class TestAutoHunter(unittest.TestCase):
    def test_auto_hunter_mock_flow(self):
        """Kiểm tra luồng hoạt động: Duyệt từ khóa -> lọc kênh -> dừng ngay khi đủ target_count."""
        mock_api_manager = MagicMock()
        mock_suggester = MagicMock()
        # Giả lập gợi ý được 3 từ khóa ngách
        mock_suggester.get_deep_niche_keywords.return_value = ["truyện ma mới", "truyện ma đêm khuya", "truyện ma đình soạn"]

        hunter = AutoHunter(api_manager=mock_api_manager, suggester=mock_suggester)

        # Mock phương thức tìm kiếm kênh và lấy thông tin
        # Từ khóa 1 trả về 2 kênh (1 kênh đạt chuẩn, 1 kênh không)
        # Từ khóa 2 trả về 2 kênh (cả 2 đều đạt chuẩn -> Tổng đủ 3 kênh mục tiêu -> Dừng!)
        fake_db = {
            "UC_GOOD_1": {"id": "UC_GOOD_1", "snippet": {"title": "Kênh Tốt 1", "publishedAt": "2023-01-01T00:00:00Z"}, "statistics": {"viewCount": "500000", "subscriberCount": "5000", "videoCount": "20"}},
            "UC_BAD_1":  {"id": "UC_BAD_1",  "snippet": {"title": "Kênh Kém 1", "publishedAt": "2020-01-01T00:00:00Z"}, "statistics": {"viewCount": "10000",  "subscriberCount": "50000", "videoCount": "100"}},
            "UC_GOOD_2": {"id": "UC_GOOD_2", "snippet": {"title": "Kênh Tốt 2", "publishedAt": "2023-06-01T00:00:00Z"}, "statistics": {"viewCount": "800000", "subscriberCount": "8000", "videoCount": "30"}},
            "UC_GOOD_3": {"id": "UC_GOOD_3", "snippet": {"title": "Kênh Tốt 3", "publishedAt": "2024-01-01T00:00:00Z"}, "statistics": {"viewCount": "300000", "subscriberCount": "3000", "videoCount": "15"}},
        }

        def mock_search(kw, max_results=15):
            if "mới" in kw:
                return ["UC_GOOD_1", "UC_BAD_1"]
            elif "đêm khuya" in kw:
                return ["UC_GOOD_2", "UC_GOOD_3"]
            return []

        hunter._search_channel_ids_for_keyword = MagicMock(side_effect=mock_search)
        hunter._fetch_channels_data = MagicMock(side_effect=lambda ids: [fake_db[i] for i in ids if i in fake_db])

        # Tiêu chí: Lọc các kênh có View/Sub ratio >= 50
        criteria = FilterCriteria(min_view_sub_ratio=50.0)

        progress_history = []
        def on_progress(p: AutoHunterProgress):
            progress_history.append(p.status_message)

        # Chạy Auto Hunter với target 3 kênh
        results = hunter.hunt(
            seed_keyword="truyện ma",
            criteria=criteria,
            target_count=3,
            progress_callback=on_progress
        )

        # 1. Kiểm tra đủ 3 kênh
        self.assertEqual(len(results), 3)
        self.assertEqual([c.channel_id for c in results], ["UC_GOOD_1", "UC_GOOD_2", "UC_GOOD_3"])

        # 2. Kiểm tra tiến trình có dừng đúng lúc
        # keywords_queue là: ["truyện ma", "truyện ma mới", "truyện ma đêm khuya", "truyện ma đình soạn"]
        # Sau khi duyệt 3 từ khóa đầu đã gom đủ 3 kênh -> từ khóa thứ 4 ("truyện ma đình soạn") không bị duyệt tới!
        self.assertEqual(hunter._search_channel_ids_for_keyword.call_count, 3)
        self.assertEqual(len(hunter._search_channel_ids_for_keyword.call_args_list), 3)
        # Kiểm tra từ khóa thứ 4 không hề bị gọi
        called_kws = [args[0][0] for args in hunter._search_channel_ids_for_keyword.call_args_list]
        self.assertNotIn("truyện ma đình soạn", called_kws)
        print(f"\n[Test AutoHunter Mock] Đã gom đủ 3/3 kênh đạt chuẩn. Tổng kênh tìm thấy: {len(results)}")

    def test_auto_hunter_stop_early(self):
        """Kiểm tra gọi stop() ngắt tiến trình săn kênh ngay lập tức."""
        hunter = AutoHunter()
        hunter.suggester.get_deep_niche_keywords = MagicMock(return_value=["kw1", "kw2", "kw3"])
        hunter._search_channel_ids_for_keyword = MagicMock(return_value=["UC1"])
        hunter._fetch_channels_data = MagicMock(return_value=[{
            "id": "UC1",
            "snippet": {"title": "Kênh Test"},
            "statistics": {"viewCount": "100", "subscriberCount": "10", "videoCount": "1"}
        }])

        # Giả lập gọi stop sau lượt đầu tiên
        def mock_matches(stats, criteria):
            hunter.stop()
            return True

        with patch("core.filter_engine.FilterEngine.matches", side_effect=mock_matches):
            results = hunter.hunt(
                seed_keyword="test",
                criteria=FilterCriteria(),
                target_count=10
            )

        self.assertTrue(hunter._is_stopped)
        self.assertLess(len(results), 10)
        print("[Test AutoHunter Stop] Tiến trình dừng khẩn cấp thành công khi nhận stop().")


if __name__ == "__main__":
    unittest.main()
