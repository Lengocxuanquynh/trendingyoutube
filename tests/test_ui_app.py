"""
Unit Tests cho UI Application và Desktop Server (tests/test_ui_app.py)
Kiểm thử toàn diện 100% các REST API endpoints của Flask UI và Server Launcher.
"""

import json
import unittest
from unittest.mock import MagicMock, patch

from ui.app import app
from ui.server import find_available_port, is_port_available


class TestUIApp(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_index_route(self):
        """Kiểm tra trang chủ '/' render HTML thành công."""
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"YouTube Niche & Analyze Pro", response.data)
        self.assertIn(b"NICHE PRO", response.data)

    @patch("ui.app.homepage_scraper.scrape_trending")
    @patch("ui.app.homepage_scraper.extract_hot_niche_keywords")
    def test_homepage_trending_api(self, mock_keywords, mock_scrape):
        """Kiểm tra API /api/homepage/trending."""
        mock_video = MagicMock()
        mock_video.to_dict.return_value = {
            "title": "Video Hot Test",
            "view_count": 100000,
            "channel_title": "Test Channel",
        }
        mock_scrape.return_value = [mock_video]
        mock_keywords.return_value = [("niche 1", 10), ("niche 2", 8)]

        response = self.client.get("/api/homepage/trending?region=VN&limit=10")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(data["region"], "VN")
        self.assertEqual(len(data["videos"]), 1)
        self.assertEqual(len(data["hot_keywords"]), 2)

    @patch("ui.app.keyword_suggester.get_basic_suggestions")
    def test_search_suggestions_api(self, mock_suggest):
        """Kiểm tra API /api/search/suggestions."""
        mock_suggest.return_value = ["faceless youtube", "faceless channel ideas"]
        response = self.client.get("/api/search/suggestions?q=faceless")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(len(data["suggestions"]), 2)

    @patch("ui.app.keyword_suggester.expand_niche_matrix")
    def test_deep_suggestions_api(self, mock_expand):
        """Kiểm tra API /api/search/deep-suggestions."""
        mock_expand.return_value = ["ai tools", "ai automation", "ai animation"]
        response = self.client.get("/api/search/deep-suggestions?q=ai")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(len(data["suggestions"]), 3)

    def test_hunter_status_initial(self):
        """Kiểm tra API /api/hunter/status khi chưa chạy."""
        response = self.client.get("/api/hunter/status")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIn("is_running", data)

    def test_hunter_stop_api(self):
        """Kiểm tra API /api/hunter/stop."""
        response = self.client.post("/api/hunter/stop")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])

    @patch("ui.app.spy_analyzer.analyze_channel")
    def test_spy_analyze_api(self, mock_spy):
        """Kiểm tra API /api/spy/analyze."""
        mock_report = MagicMock()
        mock_report.to_dict.return_value = {
            "channel_title": "Đối Thủ Pro",
            "video_frequency_days": 2.5,
            "avg_views_recent": 50000,
            "status_label": "🚀 Cực Ngon",
        }
        mock_spy.return_value = mock_report

        payload = {"channel_input": "@DoithuPro", "limit": 15}
        response = self.client.post(
            "/api/spy/analyze",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(data["report"]["channel_title"], "Đối Thủ Pro")

    @patch("ui.app.ai_evaluator.evaluate_channel")
    def test_ai_evaluate_channel_api(self, mock_eval):
        """Kiểm tra API /api/ai/evaluate-channel."""
        mock_report = MagicMock()
        mock_report.to_dict.return_value = {
            "channel_title": "AI Kênh Test",
            "overall_score": 9.0,
            "recommendation": "Kênh rất tiềm năng",
        }
        mock_eval.return_value = mock_report

        payload = {
            "report_data": {
                "channel_id": "UC_test_123",
                "channel_title": "AI Kênh Test",
                "subscribers": 10000,
            }
        }
        response = self.client.post(
            "/api/ai/evaluate-channel",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(data["evaluation"]["overall_score"], 9.0)

    @patch("ui.app.seo_cleaner.optimize_seo")
    def test_seo_optimize_api(self, mock_seo):
        """Kiểm tra API /api/seo/optimize."""
        mock_bundle = MagicMock()
        mock_bundle.to_dict.return_value = {
            "niche_topic": "Tài Chính Cá Nhân",
            "channel_keywords": ["tài chính", "đầu tư"],
            "default_tags": ["tiết kiệm", "chứng khoán"],
            "trend_hooks": ["bí quyết tự do tài chính"],
        }
        mock_seo.return_value = mock_bundle

        payload = {
            "niche_topic": "Tài Chính Cá Nhân",
            "raw_tags": ["tài chính", "tiết kiệm"],
            "video_titles": ["Cách đầu tư thông minh"],
        }
        response = self.client.post(
            "/api/seo/optimize",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(len(data["seo"]["channel_keywords"]), 2)

    def test_audio_presets_api(self):
        """Kiểm tra API /api/audio/presets trả về danh sách ngách âm thanh mẫu."""
        response = self.client.get("/api/audio/presets")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertIn("presets", data)
        self.assertTrue(len(data["presets"]) >= 7)

    @patch("ui.app.audio_scraper.get_trending_audio")
    def test_audio_trending_api(self, mock_scrape):
        """Kiểm tra API /api/audio/trending."""
        mock_sound = MagicMock()
        mock_sound.to_dict.return_value = {
            "title": "Nhạc Lofi Chill TikTok",
            "artist": "Lofi Artist",
            "view_count": 500000,
        }
        mock_scrape.return_value = [mock_sound]

        response = self.client.get("/api/audio/trending?niche=tiktok&region=VN&limit=10")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(len(data["audio_items"]), 1)

    @patch("ui.app.bkt_checker.check")
    def test_bkt_check_api(self, mock_bkt):
        """Kiểm tra API /api/bkt/check."""
        mock_res = MagicMock()
        mock_res.to_dict.return_value = {
            "target_input": "https://youtube.com/@MrBeast",
            "is_monetized": True,
            "status_text": "ĐÃ BẬT KIẾM TIỀN",
        }
        mock_bkt.return_value = mock_res

        payload = {"target": "https://youtube.com/@MrBeast"}
        response = self.client.post(
            "/api/bkt/check",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertTrue(data["result"]["is_monetized"])

    @patch("ui.app.policy_guard.check_title")
    def test_policy_check_api(self, mock_policy):
        """Kiểm tra API /api/policy/check."""
        mock_audit = MagicMock()
        mock_audit.to_dict.return_value = {
            "is_safe": True,
            "risk_score": 10,
            "status_label": "🟢 An Toàn",
            "safe_title_recommendations": ["Tiêu đề chuẩn SEO"],
        }
        mock_policy.return_value = mock_audit

        payload = {
            "new_title": "10 Bí Quyết Đầu Tư Đơn Giản",
            "channel_history": ["Video cũ 1", "Video cũ 2"],
            "channel_name": "Tài Chính 101",
        }
        response = self.client.post(
            "/api/policy/check",
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data["success"])
        self.assertEqual(data["result"]["status_label"], "🟢 An Toàn")

    def test_tracking_crud_apis(self):
        """Kiểm tra các APIs theo dõi đối thủ (Tracking DB)."""
        # 1. Lấy danh sách kênh ban đầu
        get_res = self.client.get("/api/tracking/channels")
        self.assertEqual(get_res.status_code, 200)
        data = get_res.get_json()
        self.assertTrue(data["success"])
        self.assertIsInstance(data["channels"], list)

        # 2. Thêm kênh mới
        with patch("ui.app.tracking_db.add_channel") as mock_add:
            mock_channel = MagicMock()
            mock_channel.to_dict.return_value = {
                "channel_id": "UC_new_tracked",
                "channel_title": "Kênh Mới Track",
                "niche_tag": "Công Nghệ",
            }
            mock_add.return_value = mock_channel

            add_payload = {
                "channel_input": "https://youtube.com/@KenhMoi",
                "niche_tag": "Công Nghệ",
                "notes": "Đối thủ mới nổi",
            }
            post_res = self.client.post(
                "/api/tracking/channels",
                data=json.dumps(add_payload),
                content_type="application/json",
            )
            self.assertEqual(post_res.status_code, 200)
            post_data = post_res.get_json()
            self.assertTrue(post_data["success"])
            self.assertEqual(post_data["channel"]["channel_id"], "UC_new_tracked")

        # 3. Xóa kênh
        with patch("ui.app.tracking_db.remove_channel", return_value=True):
            del_res = self.client.delete("/api/tracking/channels/UC_new_tracked")
            self.assertEqual(del_res.status_code, 200)
            self.assertTrue(del_res.get_json()["success"])

    def test_config_apis(self):
        """Kiểm tra API /api/config GET và POST."""
        # GET config
        get_res = self.client.get("/api/config")
        self.assertEqual(get_res.status_code, 200)
        data = get_res.get_json()
        self.assertTrue(data["success"])
        self.assertIn("config", data)

        # POST config
        post_payload = {
            "active_ai_provider": "gemini",
            "youtube_api_keys": ["AIzaSy_TEST_KEY_1"],
            "theme": "dark",
        }
        with patch("ui.app.ai_manager.save_config", return_value=True):
            post_res = self.client.post(
                "/api/config",
                data=json.dumps(post_payload),
                content_type="application/json",
            )
            self.assertEqual(post_res.status_code, 200)
            self.assertTrue(post_res.get_json()["success"])


    def test_server_port_discovery(self):
        """Kiểm tra hàm tìm port khả dụng trong ui/server.py."""
        port = find_available_port(start_port=5000, max_attempts=50)
        self.assertIsInstance(port, int)
        self.assertGreaterEqual(port, 5000)
        self.assertTrue(is_port_available(port))


if __name__ == "__main__":
    unittest.main()
