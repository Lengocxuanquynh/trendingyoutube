"""
Unit Tests for BKT Checker (tests/test_bkt_checker.py)
Tests monetization flag detection without login, player response extraction,
membership/super thanks recognition, and verdict scoring.
"""

import unittest
from unittest.mock import MagicMock, patch

from scrapers.bkt_checker import BKTChecker, BKTCheckResult, BKTStatus
from scrapers.channel_resolver import ChannelResolver


class TestBKTChecker(unittest.TestCase):
    def setUp(self):
        self.mock_resolver = MagicMock(spec=ChannelResolver)
        self.checker = BKTChecker(resolver=self.mock_resolver)

    def test_extract_video_id(self):
        """Test extraction of 11-char YouTube Video IDs from various URL formats."""
        self.assertEqual(
            self.checker._extract_video_id("0e3GPea1Tyg"),
            "0e3GPea1Tyg",
        )
        self.assertEqual(
            self.checker._extract_video_id("https://www.youtube.com/watch?v=0e3GPea1Tyg"),
            "0e3GPea1Tyg",
        )
        self.assertEqual(
            self.checker._extract_video_id("https://youtu.be/0e3GPea1Tyg?si=xyz123"),
            "0e3GPea1Tyg",
        )
        self.assertEqual(
            self.checker._extract_video_id("https://www.youtube.com/shorts/0e3GPea1Tyg"),
            "0e3GPea1Tyg",
        )
        self.assertEqual(
            self.checker._extract_video_id("https://www.youtube.com/embed/0e3GPea1Tyg"),
            "0e3GPea1Tyg",
        )
        self.assertIsNone(self.checker._extract_video_id("https://www.youtube.com/@MrBeast"))

    def test_inspect_player_ads(self):
        """Test detection of ad flags in ytInitialPlayerResponse data."""
        data_monetized = {
            "adPlacements": [{"adPlacementConfig": {}}],
            "playerAds": [{"adVideo": {}}],
            "adSlots": [{"slotId": "slot1"}],
            "interstitialAdPlacements": [{}],
            "monetizationDetails": {"adState": "ACTIVE"},
        }
        signals = self.checker._inspect_player_ads(data_monetized)
        self.assertGreaterEqual(len(signals), 4)
        self.assertTrue(any("adPlacements" in s for s in signals))
        self.assertTrue(any("playerAds" in s for s in signals))
        self.assertTrue(any("monetizationDetails" in s for s in signals))

        # Test non-monetized data
        data_clean = {"videoDetails": {"title": "Sample"}}
        self.assertEqual(len(self.checker._inspect_player_ads(data_clean)), 0)

    def test_inspect_html_signals(self):
        """Test HTML scanning for YPP signals (Memberships, Super Thanks, Merch)."""
        sample_html = """
        <html>
            <script>"isMonetized":true</script>
            <div>"sponsorButton"</div>
            <button class="yt-spec-button-shape-next--super-thanks">Thanks</button>
            <div id="merchandiseShelfRenderer">Store</div>
        </html>
        """
        signals, has_memberships, has_thanks, has_merch = self.checker._inspect_html_signals(sample_html)
        self.assertTrue(has_memberships)
        self.assertTrue(has_thanks)
        self.assertTrue(has_merch)
        self.assertGreaterEqual(len(signals), 3)

    def test_evaluate_verdict(self):
        """Test verdict calculation logic."""
        # 1. Monetized via Memberships
        is_m, status, conf = self.checker._evaluate_verdict(
            has_ads=False, has_memberships=True, has_super_thanks=False, has_merch=False, evidences=[]
        )
        self.assertTrue(is_m)
        self.assertEqual(status, BKTStatus.MONETIZED.value)
        self.assertEqual(conf, 0.99)

        # 2. Monetized via Ad Placements
        is_m, status, conf = self.checker._evaluate_verdict(
            has_ads=True, has_memberships=False, has_super_thanks=False, has_merch=False, evidences=[]
        )
        self.assertTrue(is_m)
        self.assertEqual(status, BKTStatus.MONETIZED.value)
        self.assertEqual(conf, 0.95)

        # 3. Not Monetized
        is_m, status, conf = self.checker._evaluate_verdict(
            has_ads=False, has_memberships=False, has_super_thanks=False, has_merch=False, evidences=[]
        )
        self.assertFalse(is_m)
        self.assertEqual(status, BKTStatus.NOT_MONETIZED.value)
        self.assertEqual(conf, 0.85)

    @patch("requests.Session.get")
    def test_check_video_monetized_mock(self, mock_get):
        """Test check_video with mocked HTML response containing adPlacements."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = """
        <html>
        <script>
        var ytInitialPlayerResponse = {
            "videoDetails": {
                "title": "Video Triệu View",
                "author": "Kênh Kiếm Tiền Khủng",
                "channelId": "UC1234567890ABC"
            },
            "adPlacements": [{"adSlot": "1"}]
        };
        </script>
        </html>
        """
        mock_get.return_value = mock_resp

        res: BKTCheckResult = self.checker.check_video("https://www.youtube.com/watch?v=0e3GPea1Tyg")

        self.assertTrue(res.is_monetized)
        self.assertEqual(res.status_text, BKTStatus.MONETIZED.value)
        self.assertTrue(res.has_ad_placements)
        self.assertEqual(res.channel_name, "Kênh Kiếm Tiền Khủng")
        self.assertEqual(res.checked_video_title, "Video Triệu View")
        self.assertGreaterEqual(res.confidence_score, 0.95)

    @patch("requests.Session.get")
    def test_check_channel_with_memberships_mock(self, mock_get):
        """Test check_channel with memberships button detected on channel page."""
        self.mock_resolver.resolve.return_value = "UCX6OQ3DkcsbYNE6H8uQQuVA"

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = """
        <html>
        <title>MrBeast - YouTube</title>
        <div id="sponsorButton">Tham gia</div>
        </html>
        """
        mock_get.return_value = mock_resp

        # Mock recent videos getter
        self.checker._get_recent_video_ids_from_channel = MagicMock(return_value=["vid1"])
        self.checker.check_video = MagicMock(return_value=BKTCheckResult(
            target_input="vid1",
            is_monetized=True,
            status_text=BKTStatus.MONETIZED.value,
            has_ad_placements=True,
            evidence_signals=["Phát hiện adPlacements"],
        ))

        res = self.checker.check_channel("https://www.youtube.com/@MrBeast")

        self.assertTrue(res.is_monetized)
        self.assertEqual(res.status_text, BKTStatus.MONETIZED.value)
        self.assertTrue(res.has_memberships)
        self.assertEqual(res.channel_id, "UCX6OQ3DkcsbYNE6H8uQQuVA")


if __name__ == "__main__":
    unittest.main()
