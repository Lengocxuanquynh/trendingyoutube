"""
Unit test kiểm thử module SpyAnalyzer (services/spy_analyzer.py).
Kiểm tra khả năng bóc tách lịch sử video, tính toán tần suất ra video, view 5 video và gắn nhãn đối thủ.
"""

import unittest
from unittest.mock import MagicMock
from datetime import datetime, timezone, timedelta
from services.spy_analyzer import SpyAnalyzer, RecentVideoInfo, SpyAnalysisReport, parse_iso8601_duration


class TestSpyAnalyzer(unittest.TestCase):
    def test_duration_parser(self):
        """Kiểm tra parser thời lượng video ISO 8601 thuần Python."""
        self.assertEqual(parse_iso8601_duration("PT15M30S"), 930)
        self.assertEqual(parse_iso8601_duration("PT1H2M3S"), 3723)
        self.assertEqual(parse_iso8601_duration("PT45S"), 45)
        self.assertEqual(parse_iso8601_duration("P1DT2H"), 93600)
        self.assertEqual(parse_iso8601_duration(""), 0)

    def test_status_classification_rules(self):
        """Kiểm tra chính xác 4 nhãn trạng thái đối thủ."""
        # 1. 🚀 Cực Ngon: View 5 video gần nhất gấp > 3 lần Sub, ra video gần đây
        label1, color1, reason1 = SpyAnalyzer._classify_status(
            total_subs=10000,
            avg_recent_views_5=35000,  # 3.5x sub
            days_since_last=3,
            freq_days=2.5,
            recent_videos_count=15
        )
        self.assertIn("Cực Ngon", label1)

        # 2. ⚠️ Ngáp Ruồi: View quá thấp so với lượng Sub (< 5%)
        label2, color2, reason2 = SpyAnalyzer._classify_status(
            total_subs=100000,
            avg_recent_views_5=2000,   # 2% sub
            days_since_last=7,
            freq_days=3.0,
            recent_videos_count=20
        )
        self.assertIn("Ngáp Ruồi", label2)

        # 3. 💀 Kênh Xác Ướp: Đóng băng > 90 ngày không đăng video
        label3, color3, reason3 = SpyAnalyzer._classify_status(
            total_subs=50000,
            avg_recent_views_5=500,
            days_since_last=120,       # 120 ngày không ra video
            freq_days=10.0,
            recent_videos_count=10
        )
        self.assertIn("Xác Ướp", label3)

        # 4. ⭐ Tiềm Năng: Kênh hoạt động đều, view ổn định (~50% sub)
        label4, color4, reason4 = SpyAnalyzer._classify_status(
            total_subs=20000,
            avg_recent_views_5=8000,   # 40% sub
            days_since_last=4,
            freq_days=3.0,
            recent_videos_count=15
        )
        self.assertIn("Tiềm Năng", label4)

    def test_compute_report_deep_metrics(self):
        """Kiểm tra tính toán view trung bình 5 video, top video và tần suất xuất bản."""
        analyzer = SpyAnalyzer()
        now = datetime.now(timezone.utc)

        # Giả lập 6 video được đăng cách nhau 2 ngày
        vids = []
        views_data = [50000, 40000, 30000, 20000, 10000, 8000]
        for i, views in enumerate(views_data):
            pub_date = (now - timedelta(days=i * 2)).strftime("%Y-%m-%dT%H:%M:%SZ")
            vids.append(RecentVideoInfo(
                video_id=f"vid_{i}",
                title=f"Video Số {i} - View {views:,}",
                view_count=views,
                published_at=pub_date,
                video_url=f"https://www.youtube.com/watch?v=vid_{i}"
            ))

        report = analyzer._compute_report(
            channel_id="UC_TEST_SPY",
            channel_name="Kênh Săn Ngách Pro",
            custom_url="@sanngach",
            total_subs=10000,
            total_views=158000,
            total_videos=6,
            created_at="2024-01-01T00:00:00Z",
            recent_videos=vids
        )

        # View trung bình 5 video đầu = (50k + 40k + 30k + 20k + 10k) / 5 = 30,000
        self.assertEqual(report.avg_recent_views_5, 30000.0)

        # View trung bình toàn bộ 6 video = 158k / 6 = 26,333.3
        self.assertAlmostEqual(report.avg_views_all, 26333.3, delta=1.0)

        # Top video
        self.assertEqual(report.top_video_title, "Video Số 0 - View 50,000")
        self.assertEqual(report.top_video_views, 50000)

        # Tần suất ra video: 6 video trải dài 10 ngày -> 10 / 5 = 2.0 ngày/video
        self.assertAlmostEqual(report.publishing_frequency_days, 2.0, delta=0.5)

        # Gắn nhãn: 30k views / 10k subs = 3.0x -> Cực Ngon!
        self.assertIn("Cực Ngon", report.status_label)
        print(f"\n[Test Spy Report] Kênh: {report.channel_name} | Avg 5 vids: {report.avg_recent_views_5:,.0f} | Freq: {report.publishing_frequency_days} ngày/video | Nhãn: {report.status_label}")

    def test_mock_api_full_pipeline(self):
        """Kiểm tra toàn bộ luồng bóc tách khi gọi qua YouTube API mock."""
        mock_api = MagicMock()
        mock_api.available_keys_count = 1
        mock_resolver = MagicMock()
        mock_resolver.resolve.return_value = "UC_SPY_MOCK"

        # Mock API responses
        mock_api.execute_with_retry.side_effect = [
            # 1. channels list
            {"items": [{
                "snippet": {"title": "Test Channel", "customUrl": "@test", "publishedAt": "2023-01-01T00:00:00Z"},
                "statistics": {"subscriberCount": "10000", "viewCount": "500000", "videoCount": "30"},
                "contentDetails": {"relatedPlaylists": {"uploads": "UU_SPY_MOCK"}}
            }]},
            # 2. playlistItems list
            {"items": [
                {"contentDetails": {"videoId": "v1"}},
                {"contentDetails": {"videoId": "v2"}}
            ]},
            # 3. videos list
            {"items": [
                {"id": "v1", "snippet": {"title": "V1", "publishedAt": "2024-05-01T00:00:00Z", "tags": ["tag1"]}, "statistics": {"viewCount": "10000"}, "contentDetails": {"duration": "PT5M"}},
                {"id": "v2", "snippet": {"title": "V2", "publishedAt": "2024-04-28T00:00:00Z", "tags": ["tag2"]}, "statistics": {"viewCount": "20000"}, "contentDetails": {"duration": "PT10M"}}
            ]}
        ]

        analyzer = SpyAnalyzer(api_manager=mock_api, channel_resolver=mock_resolver)
        report = analyzer.analyze_channel("https://youtube.com/@test", max_videos=2)

        self.assertEqual(report.channel_id, "UC_SPY_MOCK")
        self.assertEqual(report.channel_name, "Test Channel")
        self.assertEqual(len(report.recent_videos), 2)
        self.assertEqual(report.top_video_views, 20000)
        self.assertEqual(report.recent_videos[0].duration_seconds, 300)


if __name__ == "__main__":
    unittest.main()
