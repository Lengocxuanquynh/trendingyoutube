"""
Unit Tests for AI Evaluator (tests/test_ai_evaluator.py)
Tests Faceless channel evaluation, prompt generation, parsing, and report exporting.
"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from services.ai_evaluator import AIEvaluationResult, AIEvaluator
from services.ai_manager import AIManager, AIResponse
from services.spy_analyzer import RecentVideoInfo, SpyAnalysisReport


class TestAIEvaluator(unittest.TestCase):
    def setUp(self):
        self.mock_ai_manager = MagicMock(spec=AIManager)
        self.evaluator = AIEvaluator(ai_manager=self.mock_ai_manager)
        self.temp_dir = tempfile.TemporaryDirectory()

        # Sample SpyAnalysisReport
        self.sample_report = SpyAnalysisReport(
            channel_id="UC1234567890ABCDEF",
            channel_name="Top Bí Ẩn Lạ Lùng",
            total_subscribers=150000,
            total_views=25000000,
            total_videos=85,
            channel_created_at="2023-01-15T00:00:00Z",
            avg_recent_views_5=85000.0,
            publishing_frequency_days=3.5,
            days_since_last_upload=2,
            top_video_title="10 Bí Ẩn Rùng Rợn Dưới Đáy Biển",
            top_video_views=950000,
            status_label="🚀 Cực Ngon",
            status_reason="View gần đây gấp 3 lần sub",
            recent_videos=[
                RecentVideoInfo(
                    video_id="vid001",
                    title="10 Bí Ẩn Rùng Rợn Dưới Đáy Biển",
                    view_count=950000,
                    published_date_formatted="2026-10-15",
                    duration_seconds=640,
                    tags=["bí ẩn", "đại dương", "khám phá"],
                ),
                RecentVideoInfo(
                    video_id="vid002",
                    title="Hồ Nước Tử Thần Không Ai Dám Đến",
                    view_count=120000,
                    published_date_formatted="2026-10-12",
                    duration_seconds=580,
                    tags=["kỳ lạ", "thiên nhiên"],
                ),
            ],
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_evaluate_channel_dang_spy(self):
        """Test evaluation returning 'ĐÁNG SPY' with valid JSON block."""
        ai_reply = """```json
{
  "verdict": "ĐÁNG SPY",
  "health_score": 9,
  "is_healthy": true,
  "faceless_score": 9,
  "faceless_feasibility": "Rất Dễ",
  "is_faceless_friendly": true,
  "health_analysis": "Kênh có chỉ số tăng trưởng cực kỳ khỏe mạnh, view 5 video gần đây đều cao.",
  "faceless_analysis": "Chủ đề khám phá bí ẩn 100% làm bằng AI: kịch bản ChatGPT, giọng đọc ElevenLabs, hình ảnh Midjourney.",
  "recommended_tools": ["ChatGPT", "ElevenLabs", "Midjourney", "CapCut"],
  "breakout_formats": "Top list khám phá bí ẩn từ 8 đến 12 phút",
  "actionable_advice": "Nên spy ngay kịch bản và cách đặt thumbnail của kênh này để sao chép cấu trúc sang ngách tiếng Anh."
}
```

## BÁO CÁO CHI TIẾT
### 1. Sức khỏe kênh
Kênh đang trong giai đoạn bùng nổ đề xuất...
"""
        self.mock_ai_manager.generate_text.return_value = AIResponse(
            text=ai_reply,
            provider="gemini",
            model="gemini-1.5-flash",
            success=True,
        )

        result: AIEvaluationResult = self.evaluator.evaluate_channel(self.sample_report)

        self.assertEqual(result.channel_name, "Top Bí Ẩn Lạ Lùng")
        self.assertEqual(result.verdict, "ĐÁNG SPY")
        self.assertEqual(result.health_score, 9)
        self.assertTrue(result.is_healthy)
        self.assertEqual(result.faceless_score, 9)
        self.assertEqual(result.faceless_feasibility, "Rất Dễ")
        self.assertTrue(result.is_faceless_friendly)
        self.assertIn("ChatGPT", result.recommended_tools)
        self.assertIn("ElevenLabs", result.recommended_tools)
        self.assertIn("BÁO CÁO THẨM ĐỊNH KÊNH: Top Bí Ẩn Lạ Lùng", result.full_markdown_report)

    def test_evaluate_channel_bo_qua(self):
        """Test evaluation returning 'BỎ QUA' for personal vlog/dead channel."""
        ai_reply = """```json
{
  "verdict": "BỎ QUA",
  "health_score": 3,
  "is_healthy": false,
  "faceless_score": 2,
  "faceless_feasibility": "Khó / Cần Người Thật",
  "is_faceless_friendly": false,
  "health_analysis": "Kênh bị sụt giảm view nghiêm trọng, hơn 90 ngày chưa đăng video mới.",
  "faceless_analysis": "Nội dung gắn liền với khuôn mặt vlogger cá nhân, không thể tự động hóa.",
  "recommended_tools": [],
  "breakout_formats": "Vlog đời sống",
  "actionable_advice": "Không nên theo đuổi vì phụ thuộc vào thương hiệu cá nhân."
}
```
"""
        self.mock_ai_manager.generate_text.return_value = AIResponse(
            text=ai_reply,
            provider="openai",
            model="gpt-4o-mini",
            success=True,
        )

        result = self.evaluator.evaluate_channel(self.sample_report)

        self.assertEqual(result.verdict, "BỎ QUA")
        self.assertEqual(result.health_score, 3)
        self.assertFalse(result.is_healthy)
        self.assertFalse(result.is_faceless_friendly)
        self.assertEqual(result.faceless_feasibility, "Khó / Cần Người Thật")

    def test_evaluate_channel_fallback_text(self):
        """Test fallback heuristic when AI does not provide strict JSON."""
        ai_reply = """
Kênh này có nội dung cực kỳ xuất sắc.
Kết luận của tôi là: ĐÁNG SPY!
Chủ đề hoàn toàn phù hợp để làm Faceless video.
"""
        self.mock_ai_manager.generate_text.return_value = AIResponse(
            text=ai_reply,
            provider="deepseek",
            model="deepseek-chat",
            success=True,
        )

        result = self.evaluator.evaluate_channel(self.sample_report)

        self.assertEqual(result.verdict, "ĐÁNG SPY")
        self.assertTrue(result.is_healthy)
        self.assertIn("BÁO CÁO THẨM ĐỊNH KÊNH", result.full_markdown_report)

    def test_evaluate_channel_api_error(self):
        """Test graceful handling when AI service encounters an error."""
        self.mock_ai_manager.generate_text.return_value = AIResponse(
            text="",
            provider="gemini",
            model="gemini-1.5-flash",
            success=False,
            error="Quota limit reached for today",
        )

        result = self.evaluator.evaluate_channel(self.sample_report)

        self.assertEqual(result.verdict, "CHƯA ĐÁNH GIÁ ĐƯỢC")
        self.assertFalse(result.is_healthy)
        self.assertIn("Quota limit reached", result.health_analysis)

    def test_export_report_markdown(self):
        """Test exporting evaluation report to .md file."""
        res = AIEvaluationResult(
            channel_name="Kênh Test Markdown",
            channel_id="UC999",
            verdict="ĐÁNG SPY",
            health_score=8,
            full_markdown_report="# Báo Cáo Test Markdown\n\nNội dung chi tiết ở đây.",
        )
        md_path = Path(self.temp_dir.name) / "test_report.md"
        saved_path = self.evaluator.export_report_to_markdown(res, output_path=md_path)

        self.assertTrue(saved_path.is_file())
        with open(saved_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("# Báo Cáo Test Markdown", content)

    def test_export_report_text(self):
        """Test exporting evaluation summary to .txt file."""
        res = AIEvaluationResult(
            channel_name="Kênh Test Text",
            channel_id="UC888",
            verdict="BỎ QUA",
            health_score=4,
            faceless_feasibility="Khó",
            health_analysis="View sụt giảm.",
            faceless_analysis="Khó làm AI.",
            recommended_tools=["CapCut"],
        )
        txt_path = Path(self.temp_dir.name) / "test_report.txt"
        saved_path = self.evaluator.export_report_to_text(res, output_path=txt_path)

        self.assertTrue(saved_path.is_file())
        with open(saved_path, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("KẾT LUẬN CHIẾN LƯỢC: BỎ QUA", content)
        self.assertIn("Kênh: Kênh Test Text", content)


if __name__ == "__main__":
    unittest.main()
