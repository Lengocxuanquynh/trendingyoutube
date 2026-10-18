"""
Unit test kiểm thử module FilterEngine (core/filter_engine.py).
Kiểm tra tính toán chỉ số vàng (View/Sub, Views/Ngày, Tuổi kênh) và bộ lọc đa tiêu chí.
"""

import unittest
from datetime import datetime, timezone, timedelta
from core.filter_engine import FilterEngine, FilterCriteria, ChannelStats


class TestFilterEngine(unittest.TestCase):
    def test_golden_metrics_calculation(self):
        """Kiểm tra tính toán chính xác Tỷ lệ View/Sub, Views/Ngày và Subs/Ngày."""
        # Giả lập kênh tạo cách đây 100 ngày
        created_date = (datetime.now(timezone.utc) - timedelta(days=100)).strftime("%Y-%m-%dT%H:%M:%SZ")

        raw_channel = {
            "id": "UC_TEST_12345",
            "snippet": {
                "title": "Kênh Đột Phá AI",
                "customUrl": "@dotpha_ai",
                "publishedAt": created_date,
                "country": "VN"
            },
            "statistics": {
                "viewCount": "1000000",      # 1 triệu view
                "subscriberCount": "10000",   # 10k sub
                "videoCount": "25"            # 25 video
            }
        }

        stats = FilterEngine.calculate_metrics(raw_channel)

        self.assertEqual(stats.channel_id, "UC_TEST_12345")
        self.assertEqual(stats.title, "Kênh Đột Phá AI")
        self.assertEqual(stats.total_views, 1000000)
        self.assertEqual(stats.total_subs, 10000)
        self.assertEqual(stats.total_videos, 25)

        # Kiểm tra Tuổi kênh ~ 100 ngày
        self.assertAlmostEqual(stats.channel_age_days, 100, delta=1)

        # Kiểm tra Tỷ lệ View/Sub = 1,000,000 / 10,000 = 100.0
        self.assertEqual(stats.view_to_sub_ratio, 100.0)

        # Kiểm tra Views/Ngày = 1,000,000 / 100 = 10,000 views/ngày
        self.assertAlmostEqual(stats.views_per_day, 10000.0, delta=100)

        # Kiểm tra Subs/Ngày = 10,000 / 100 = 100 subs/ngày
        self.assertAlmostEqual(stats.subs_per_day, 100.0, delta=5)

        # Kiểm tra nhãn đánh giá: Cực Ngon
        self.assertIn("Cực Ngon", stats.status_label)
        print(f"\n[Test Metrics] Kênh: {stats.title} | Ratio: {stats.view_to_sub_ratio} | Views/Day: {stats.views_per_day:,.0f} | Status: {stats.status_label}")

    def test_zero_subs_and_edge_cases(self):
        """Đảm bảo không bị lỗi ZeroDivisionError khi kênh có 0 sub hoặc mới tạo hôm nay."""
        today_str = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        raw_channel = {
            "id": "UC_NEW_ZERO",
            "snippet": {
                "title": "Kênh Mới Tạo",
                "publishedAt": today_str
            },
            "statistics": {
                "viewCount": "0",
                "subscriberCount": "0",
                "videoCount": "0"
            }
        }

        stats = FilterEngine.calculate_metrics(raw_channel)
        self.assertEqual(stats.view_to_sub_ratio, 0.0)
        self.assertGreaterEqual(stats.channel_age_days, 1)
        self.assertIn("Xác Ướp", stats.status_label)

    def test_filter_criteria_matching(self):
        """Kiểm tra bộ lọc đa tiêu chí lọc đúng các kênh thỏa mãn."""
        c1 = ChannelStats(
            channel_id="UC1",
            title="Kênh Nhỏ Đề Xuất Mạnh",
            total_subs=5000,
            total_views=500000,
            total_videos=15,
            channel_age_days=50,
            view_to_sub_ratio=100.0,
            views_per_day=10000.0
        )

        c2 = ChannelStats(
            channel_id="UC2",
            title="Kênh Lớn Bão Hòa",
            total_subs=500000,
            total_views=2000000,
            total_videos=300,
            channel_age_days=1000,
            view_to_sub_ratio=4.0,
            views_per_day=2000.0
        )

        c3 = ChannelStats(
            channel_id="UC3",
            title="Kênh Trung Bình Đều View",
            total_subs=30000,
            total_views=1500000,
            total_videos=50,
            channel_age_days=300,
            view_to_sub_ratio=50.0,
            views_per_day=5000.0
        )

        channels = [c1, c2, c3]

        # Tiêu chí: Săn kênh nhỏ (< 50k sub) có tỷ lệ View/Sub > 40
        criteria_faceless = FilterCriteria(
            max_subs=50000,
            min_view_sub_ratio=40.0
        )
        filtered = FilterEngine.filter_channels(channels, criteria_faceless)

        # Kỳ vọng chỉ có c1 và c3 thỏa mãn (c2 bị loại vì sub quá lớn và ratio quá thấp)
        self.assertEqual(len(filtered), 2)
        self.assertIn(c1, filtered)
        self.assertIn(c3, filtered)
        self.assertNotIn(c2, filtered)

    def test_sorting_channels(self):
        """Kiểm tra sắp xếp theo tỷ lệ View/Sub giảm dần."""
        c1 = ChannelStats(channel_id="1", title="A", view_to_sub_ratio=10.0)
        c2 = ChannelStats(channel_id="2", title="B", view_to_sub_ratio=120.0)
        c3 = ChannelStats(channel_id="3", title="C", view_to_sub_ratio=50.0)

        sorted_list = FilterEngine.sort_channels([c1, c2, c3], sort_by="ratio", ascending=False)
        self.assertEqual([c.channel_id for c in sorted_list], ["2", "3", "1"])


if __name__ == "__main__":
    unittest.main()
