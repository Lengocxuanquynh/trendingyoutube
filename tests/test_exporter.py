"""
Unit test kiểm thử module DataExporter (storage/exporter.py).
Kiểm tra khả năng xuất file CSV chuẩn UTF-8-SIG (có BOM), không bị lỗi font tiếng Việt khi mở trên Excel.
"""

import unittest
import os
from pathlib import Path
from core.filter_engine import ChannelStats
from services.spy_analyzer import SpyAnalysisReport, RecentVideoInfo
from storage.exporter import DataExporter


class TestDataExporter(unittest.TestCase):
    def setUp(self):
        self.test_export_dir = Path("test_exports")
        self.test_export_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        # Dọn dẹp thư mục test
        if self.test_export_dir.exists():
            for f in self.test_export_dir.glob("*.csv"):
                f.unlink()
            self.test_export_dir.rmdir()

    def test_export_channels_utf8_sig_bom(self):
        """Kiểm tra file CSV tạo ra có chứa BOM UTF-8-SIG và hiển thị tiếng Việt hoàn mỹ."""
        c1 = ChannelStats(
            channel_id="UC_VN_1",
            title="Truyện Ma Đêm Khuya Đình Soạn",
            total_subs=50000,
            total_views=2500000,
            total_videos=120,
            view_to_sub_ratio=50.0,
            views_per_day=3500.0,
            subs_per_day=70.0,
            channel_age_days=714,
            published_at="2022-05-01T00:00:00Z",
            status_label="🚀 Cực Ngon (Cắn Đề Xuất)",
            country="VN"
        )

        target_file = self.test_export_dir / "test_channels.csv"
        saved_path = DataExporter.export_channels_to_csv([c1], file_path=str(target_file))

        self.assertTrue(os.path.exists(saved_path))

        # Kiểm tra 3 byte đầu tiên là UTF-8 BOM: 0xEF, 0xBB, 0xBF
        with open(saved_path, "rb") as f:
            first_3_bytes = f.read(3)
            self.assertEqual(first_3_bytes, b"\xef\xbb\xbf", "File CSV phải bắt đầu bằng UTF-8 BOM để Excel không lỗi font!")

        # Đọc lại bằng utf-8-sig và kiểm tra nội dung tiếng Việt
        with open(saved_path, "r", encoding="utf-8-sig") as f:
            content = f.read()
            self.assertIn("Truyện Ma Đêm Khuya Đình Soạn", content)
            self.assertIn("🚀 Cực Ngon (Cắn Đề Xuất)", content)
            self.assertIn("Lượt Đăng Ký (Subs)", content)
            print("\n[Test Exporter] Xuất file CSV thành công kèm UTF-8 BOM chuẩn Excel.")

    def test_export_spy_report(self):
        """Kiểm tra xuất báo cáo phân tích đối thủ kèm danh sách video gần nhất."""
        v1 = RecentVideoInfo(
            video_id="vid_1",
            title="Tập 1: Tiếng Cười Trong Đêm Thanh Vắng",
            view_count=85000,
            published_date_formatted="2024-05-10",
            duration_seconds=3600,
            video_url="https://www.youtube.com/watch?v=vid_1",
            tags=["truyện ma", "đình soạn", "kinh dị"]
        )

        report = SpyAnalysisReport(
            channel_id="UC_SPY_TEST",
            channel_name="Góc Kể Chuyện Ma",
            total_subscribers=20000,
            total_views=1200000,
            total_videos=45,
            recent_videos=[v1],
            avg_recent_views_5=75000.0,
            avg_views_all=60000.0,
            publishing_frequency_days=2.5,
            days_since_last_upload=3,
            top_video_title="Tập 1: Tiếng Cười Trong Đêm Thanh Vắng",
            top_video_views=85000,
            status_label="🚀 Cực Ngon",
            status_reason="View gần đây cao gấp 4 lần lượng Sub."
        )

        target_file = self.test_export_dir / "test_spy_report.csv"
        saved_path = DataExporter.export_spy_report_to_csv(report, file_path=str(target_file))

        self.assertTrue(os.path.exists(saved_path))
        with open(saved_path, "r", encoding="utf-8-sig") as f:
            content = f.read()
            self.assertIn("=== BÁO CÁO PHÂN TÍCH ĐỐI THỦ CHUYÊN SÂU ===", content)
            self.assertIn("Góc Kể Chuyện Ma", content)
            self.assertIn("Tập 1: Tiếng Cười Trong Đêm Thanh Vắng", content)
            self.assertIn("truyện ma, đình soạn, kinh dị", content)

    def test_export_keywords(self):
        """Kiểm tra xuất danh sách từ khóa SEO."""
        kws = ["truyện ma có thật", "truyện ma đình soạn mới nhất", "podcast kinh dị"]
        target_file = self.test_export_dir / "test_keywords.csv"
        saved_path = DataExporter.export_keywords_to_csv(kws, file_path=str(target_file))

        self.assertTrue(os.path.exists(saved_path))
        with open(saved_path, "r", encoding="utf-8-sig") as f:
            content = f.read()
            self.assertIn("truyện ma đình soạn mới nhất", content)


if __name__ == "__main__":
    unittest.main()
