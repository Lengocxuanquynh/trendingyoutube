"""
Unit Tests for AI Manager (tests/test_ai_manager.py)
Tests multi-provider handling (Gemini, OpenAI, DeepSeek, Custom) and atomic config persistence.
"""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import requests

from services.ai_manager import (
    AIManager,
    AIProvider,
    AIResponse,
    DEFAULT_PROVIDER_SETTINGS,
    RECOMMENDED_MODELS,
    mask_api_key,
)


class TestAIManager(unittest.TestCase):
    def setUp(self):
        # Create a temporary directory for config tests
        self.temp_dir = tempfile.TemporaryDirectory()
        self.config_path = Path(self.temp_dir.name) / "config.json"
        self.manager = AIManager(config_path=self.config_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_default_initialization(self):
        """Test default values on fresh init."""
        self.assertEqual(self.manager.active_provider, AIProvider.GEMINI.value)
        self.assertIn("gemini", self.manager.providers)
        self.assertIn("openai", self.manager.providers)
        self.assertIn("deepseek", self.manager.providers)
        self.assertIn("custom", self.manager.providers)

        gemini_cfg = self.manager.get_provider_config("gemini")
        self.assertEqual(gemini_cfg.model, "gemini-3.5-flash")
        self.assertEqual(gemini_cfg.api_key, "")


        openai_cfg = self.manager.get_provider_config("openai")
        self.assertEqual(openai_cfg.model, "gpt-4o-mini")

        deepseek_cfg = self.manager.get_provider_config("deepseek")
        self.assertEqual(deepseek_cfg.model, "deepseek-chat")

    def test_mask_api_key(self):
        """Test API key masking logic for UI security."""
        self.assertEqual(mask_api_key(""), "")
        self.assertEqual(mask_api_key("short"), "***")
        self.assertEqual(mask_api_key("12345678"), "***")
        self.assertEqual(mask_api_key("AIzaSy1234567890XYZ"), "AIza...0XYZ")
        self.assertEqual(mask_api_key("sk-proj-abcde123456xyz"), "sk-p...6xyz")

    def test_save_and_load_config(self):
        """Test atomic saving and loading from config.json."""
        self.manager.set_active_provider("deepseek")
        self.manager.update_provider_config(
            "deepseek",
            api_key="sk-deepseek-secret-1234",
            model="deepseek-reasoner",
        )
        self.manager.update_provider_config(
            "gemini",
            api_key="AIzaSyGeminiKey9999",
            model="gemini-2.0-flash",
        )
        self.manager.youtube_api_keys = ["AIzaYTAKey1", "AIzaYTAKey2"]
        
        # Save to file
        success = self.manager.save_config()
        self.assertTrue(success)
        self.assertTrue(self.config_path.exists())

        # Verify JSON content on disk
        with open(self.config_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.assertEqual(data["active_ai_provider"], "deepseek")
        self.assertEqual(data["ai_providers"]["deepseek"]["api_key"], "sk-deepseek-secret-1234")
        self.assertEqual(data["ai_providers"]["deepseek"]["model"], "deepseek-reasoner")
        self.assertEqual(data["ai_providers"]["gemini"]["api_key"], "AIzaSyGeminiKey9999")
        self.assertEqual(data["youtube_api_keys"], ["AIzaYTAKey1", "AIzaYTAKey2"])

        # Create new manager and load from the same path
        new_manager = AIManager(config_path=self.config_path)
        self.assertEqual(new_manager.active_provider, "deepseek")
        self.assertEqual(new_manager.get_provider_config("deepseek").api_key, "sk-deepseek-secret-1234")
        self.assertEqual(new_manager.get_provider_config("gemini").model, "gemini-2.0-flash")
        self.assertEqual(new_manager.youtube_api_keys, ["AIzaYTAKey1", "AIzaYTAKey2"])

    def test_get_masked_config(self):
        """Test getting masked configuration for UI."""
        self.manager.update_provider_config("openai", api_key="sk-1234567890abcdef")
        masked = self.manager.get_masked_config()

        self.assertTrue(masked["ai_providers"]["openai"]["has_key"])
        self.assertEqual(masked["ai_providers"]["openai"]["api_key_masked"], "sk-1...cdef")
        self.assertFalse(masked["ai_providers"]["gemini"]["has_key"])

    def test_generate_text_missing_key(self):
        """Test error returned when no API key is configured."""
        self.manager.update_provider_config("gemini", api_key="")
        res = self.manager.generate_text("Hello", provider="gemini")
        self.assertFalse(res.success)
        self.assertIn("Chưa cấu hình API Key", res.error)

    @patch("requests.post")
    def test_call_gemini_success(self, mock_post):
        """Test successful Gemini API response."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [{"text": "Ngách này rất tiềm năng!"}],
                        "role": "model",
                    },
                    "finishReason": "STOP",
                }
            ],
            "usageMetadata": {
                "promptTokenCount": 25,
                "candidatesTokenCount": 10,
                "totalTokenCount": 35,
            },
        }
        mock_resp.raise_for_status = MagicMock()
        mock_post.return_value = mock_resp

        self.manager.update_provider_config("gemini", api_key="test-gemini-key")
        res = self.manager.generate_text(
            prompt="Phân tích ngách",
            system_prompt="Bạn là chuyên gia YouTube",
            provider="gemini",
        )

        self.assertTrue(res.success)
        self.assertEqual(res.text, "Ngách này rất tiềm năng!")
        self.assertEqual(res.provider, "gemini")
        self.assertEqual(res.prompt_tokens, 25)
        self.assertEqual(res.completion_tokens, 10)
        self.assertEqual(res.total_tokens, 35)

        # Verify call params
        mock_post.assert_called_once()
        args, kwargs = mock_post.call_args
        self.assertIn("key=test-gemini-key", args[0] + f"?key={kwargs['params']['key']}")
        self.assertIn("systemInstruction", kwargs["json"])

    @patch("requests.post")
    def test_call_openai_success(self, mock_post):
        """Test successful OpenAI response."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "Kênh này ĐÁNG SPY.",
                    }
                }
            ],
            "usage": {
                "prompt_tokens": 50,
                "completion_tokens": 12,
                "total_tokens": 62,
            },
        }
        mock_resp.raise_for_status = MagicMock()
        mock_post.return_value = mock_resp

        self.manager.update_provider_config("openai", api_key="sk-test-openai")
        res = self.manager.generate_text(
            prompt="Đánh giá kênh",
            provider="openai",
        )

        self.assertTrue(res.success)
        self.assertEqual(res.text, "Kênh này ĐÁNG SPY.")
        self.assertEqual(res.prompt_tokens, 50)
        self.assertEqual(res.total_tokens, 62)

        args, kwargs = mock_post.call_args
        self.assertTrue(args[0].startswith("https://api.openai.com/v1/chat/completions"))
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer sk-test-openai")

    @patch("requests.post")
    def test_call_deepseek_success(self, mock_post):
        """Test DeepSeek API call."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "choices": [
                {
                    "message": {
                        "role": "assistant",
                        "content": "DeepSeek analysis result.",
                    }
                }
            ],
            "usage": {
                "prompt_tokens": 30,
                "completion_tokens": 8,
                "total_tokens": 38,
            },
        }
        mock_resp.raise_for_status = MagicMock()
        mock_post.return_value = mock_resp

        self.manager.update_provider_config("deepseek", api_key="sk-deepseek-key")
        res = self.manager.generate_text(
            prompt="Kiểm tra chính sách",
            provider="deepseek",
        )

        self.assertTrue(res.success)
        self.assertEqual(res.text, "DeepSeek analysis result.")
        self.assertEqual(res.provider, "deepseek")

        args, kwargs = mock_post.call_args
        self.assertTrue(args[0].startswith("https://api.deepseek.com/chat/completions"))

    @patch("requests.post")
    def test_call_custom_base_url(self, mock_post):
        """Test Custom Base URL (OpenAI compatible like OpenRouter or ChiaSeGPU)."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "choices": [{"message": {"content": "Custom endpoint OK"}}],
            "usage": {"total_tokens": 15},
        }
        mock_resp.raise_for_status = MagicMock()
        mock_post.return_value = mock_resp

        self.manager.update_provider_config(
            "custom",
            api_key="sk-custom-key",
            base_url="https://api.openrouter.ai/v1",
            model="anthropic/claude-3.5-sonnet",
        )
        res = self.manager.generate_text("Hi", provider="custom")

        self.assertTrue(res.success)
        self.assertEqual(res.text, "Custom endpoint OK")

        args, _ = mock_post.call_args
        self.assertEqual(args[0], "https://api.openrouter.ai/v1/chat/completions")

    @patch("requests.post")
    def test_error_handling_401_unauthorized(self, mock_post):
        """Test 401 Unauthorized returns helpful message."""
        mock_resp = MagicMock()
        mock_resp.status_code = 401
        mock_resp.text = '{"error": {"message": "Incorrect API key provided"}}'
        mock_resp.json.return_value = {"error": {"message": "Incorrect API key provided"}}
        
        http_err = requests.exceptions.HTTPError(response=mock_resp)
        mock_resp.raise_for_status.side_effect = http_err
        mock_post.return_value = mock_resp

        self.manager.update_provider_config("openai", api_key="bad-key")
        res = self.manager.generate_text("test", provider="openai")

        self.assertFalse(res.success)
        self.assertIn("Lỗi 401", res.error)
        self.assertIn("API Key", res.error)

    @patch("requests.post")
    def test_test_connection_method(self, mock_post):
        """Test test_connection helper."""
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "choices": [{"message": {"content": "OK"}}],
        }
        mock_resp.raise_for_status = MagicMock()
        mock_post.return_value = mock_resp

        self.manager.update_provider_config("openai", api_key="valid-key")
        success, msg = self.manager.test_connection("openai")

        self.assertTrue(success)
        self.assertIn("Kết nối OPENAI thành công", msg)


if __name__ == "__main__":
    unittest.main()
