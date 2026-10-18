"""
Unit Tests for Tracking Database (tests/test_tracking_db.py)
Tests SQLite local persistence, adding/removing channels, computing delta growth (ΔSub, ΔView),
growth status labeling, and JSON/CSV exporting.
"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from scrapers.channel_resolver import ChannelResolver
from storage.tracking_db import ChannelSnapshot, TrackedChannel, TrackingDatabase


class TestTrackingDatabase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test_tracking.db"
        self.mock_resolver = MagicMock(spec=ChannelResolver)
        self.db = TrackingDatabase(
            db_path=self.db_path,
            resolver=self.mock_resolver,
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_add_and_get_channel(self):
        """Test adding a channel and retrieving it from database."""
        self.mock_resolver.resolve.return_value = "UC1111111111111111111111"
        self.db._fetch_live_stats = MagicMock(return_value={
            "channel_name": "Kênh Bí Ẩn Số 1",
            "subscribers": 100000,
            "views": 20000000,
            "videos_count": 50,
            "avatar_url": "https://img.youtube.com/avatar.jpg",
            "custom_url": "@kenhbian",
        })

        channel = self.db.add_channel(
            channel_input="https://www.youtube.com/@kenhbian",
            niche_tag="Kỳ Bí",
            notes="Kênh tiềm năng cần spy kịch bản",
        )

        self.assertIsNotNone(channel)
        self.assertEqual(channel.channel_id, "UC1111111111111111111111")
        self.assertEqual(channel.channel_name, "Kênh Bí Ẩn Số 1")
        self.assertEqual(channel.current_subscribers, 100000)
        self.assertEqual(channel.current_views, 20000000)
        self.assertEqual(channel.niche_tag, "Kỳ Bí")

        # Verify get_channel
        retrieved = self.db.get_channel("UC1111111111111111111111")
        self.assertIsNotNone(retrieved)
        self.assertEqual(retrieved.channel_name, "Kênh Bí Ẩn Số 1")

    def test_update_metadata_and_remove(self):
        """Test updating notes/niche_tag and removing channel."""
        self.mock_resolver.resolve.return_value = "UC2222222222222222222222"
        self.db._fetch_live_stats = MagicMock(return_value={
            "channel_name": "Kênh Test Xóa",
            "subscribers": 5000,
            "views": 100000,
            "videos_count": 10,
        })

        self.db.add_channel("UC2222222222222222222222")
        self.db.update_channel_metadata("UC2222222222222222222222", niche_tag="Vlog", notes="Ghi chú mới")

        updated = self.db.get_channel("UC2222222222222222222222")
        self.assertEqual(updated.niche_tag, "Vlog")
        self.assertEqual(updated.notes, "Ghi chú mới")

        # Remove channel
        deleted = self.db.remove_channel("UC2222222222222222222222")
        self.assertTrue(deleted)
        self.assertIsNone(self.db.get_channel("UC2222222222222222222222"))

    def test_update_today_delta_computation(self):
        """Test delta computation: ΔSub = Sub_hôm nay - Sub_hôm trước."""
        cid = "UC3333333333333333333333"
        self.mock_resolver.resolve.return_value = cid

        # Ban đầu (Hôm qua): 100,000 subs, 1,000,000 views
        self.db._fetch_live_stats = MagicMock(return_value={
            "channel_name": "Kênh Tăng Trưởng",
            "subscribers": 100000,
            "views": 1000000,
            "videos_count": 40,
        })
        self.db.add_channel(cid, niche_tag="AI News")

        # Giả lập snapshot hôm qua (2026-10-17)
        with self.db._get_connection() as conn:
            conn.cursor().execute("""
            INSERT OR REPLACE INTO channel_snapshots (
                channel_id, snapshot_date, subscribers, views, videos_count, delta_sub, delta_view
            ) VALUES (?, '2026-10-17', 100000, 1000000, 40, 0, 0)
            """, (cid,))
            conn.commit()

        # Hôm nay (2026-10-18): 101,200 subs (+1,200), 1,080,000 views (+80,000)
        self.db._fetch_live_stats = MagicMock(return_value={
            "channel_name": "Kênh Tăng Trưởng",
            "subscribers": 101200,
            "views": 1080000,
            "videos_count": 41,
        })

        summary = self.db.update_today()
        self.assertEqual(summary["updated"], 1)

        channel = self.db.get_channel(cid)
        self.assertEqual(channel.current_subscribers, 101200)
        self.assertEqual(channel.delta_sub_today, 1200)
        self.assertEqual(channel.delta_view_today, 80000)
        self.assertEqual(channel.growth_status, "🚀 TĂNG TRƯỞNG MẠNH")
        self.assertEqual(channel.status_color, "#22c55e")

    def test_determine_growth_status(self):
        """Test growth status classification rules."""
        # Tăng mạnh
        st, col = TrackingDatabase._determine_growth_status(delta_sub=600, delta_view=10000)
        self.assertEqual(st, "🚀 TĂNG TRƯỞNG MẠNH")
        self.assertEqual(col, "#22c55e")

        # Tăng đều
        st, col = TrackingDatabase._determine_growth_status(delta_sub=50, delta_view=6000)
        self.assertEqual(st, "⭐ TĂNG ĐỀU")
        self.assertEqual(col, "#3b82f6")

        # Đi ngang
        st, col = TrackingDatabase._determine_growth_status(delta_sub=0, delta_view=500)
        self.assertEqual(st, "⚠️ ĐI NGANG")
        self.assertEqual(col, "#f59e0b")

        # Giảm sub
        st, col = TrackingDatabase._determine_growth_status(delta_sub=-20, delta_view=1000)
        self.assertEqual(st, "💀 GIẢM SUB")
        self.assertEqual(col, "#ef4444")

        # Đóng băng
        st, col = TrackingDatabase._determine_growth_status(delta_sub=0, delta_view=0)
        self.assertEqual(st, "💀 ĐÓNG BĂNG")
        self.assertEqual(col, "#ef4444")

    def test_export_to_json_and_csv(self):
        """Test exporting tracked channels to JSON and UTF-8-sig CSV."""
        self.mock_resolver.resolve.return_value = "UC4444444444444444444444"
        self.db._fetch_live_stats = MagicMock(return_value={
            "channel_name": "Kênh Export Tiếng Việt Có Dấu",
            "subscribers": 250000,
            "views": 50000000,
            "videos_count": 120,
        })
        self.db.add_channel("UC4444444444444444444444", niche_tag="Truyện Ma")

        # Export JSON
        json_file = Path(self.temp_dir.name) / "test_export.json"
        saved_json = self.db.export_to_json(output_path=json_file)
        self.assertTrue(saved_json.is_file())

        with open(saved_json, "r", encoding="utf-8") as f:
            import json
            data = json.load(f)
            self.assertEqual(len(data), 1)
            self.assertEqual(data[0]["channel_name"], "Kênh Export Tiếng Việt Có Dấu")

        # Export CSV
        csv_file = Path(self.temp_dir.name) / "test_export.csv"
        saved_csv = self.db.export_to_csv(output_path=csv_file)
        self.assertTrue(saved_csv.is_file())

        with open(saved_csv, "rb") as f:
            raw_bytes = f.read()
            # Must start with UTF-8 BOM \xef\xbb\xbf for Excel compatibility
            self.assertTrue(raw_bytes.startswith(b"\xef\xbb\xbf"))


if __name__ == "__main__":
    unittest.main()
