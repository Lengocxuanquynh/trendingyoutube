"""
Unit Tests for Policy Guard (tests/test_policy_guard.py)
Tests Misleading Metadata detection, audience misalignment alerts, AI policy checks,
heuristic scanning, and safe title suggestions.
"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from services.ai_manager import AIManager, AIResponse
from services.policy_guard import PolicyCheckResult, PolicyGuard, PolicyRiskLevel
from services.spy_analyzer import RecentVideoInfo, SpyAnalysisReport


class TestPolicyGuard(unittest.TestCase):
    def setUp(self):
        self.mock_ai_manager = MagicMock(spec=AIManager)
        self.guard = PolicyGuard(ai_manager=self.mock_ai_manager)
        self.temp_dir = tempfile.TemporaryDirectory()

        self.sample_history = [
            "10 Bí Ẩn Về Kim Tự Tháp Ai Cập",
            "Sự Thật Lăng Mộ Tần Thủy Hoàng",
            "Khai Quật Thành Phố Cổ Bị Chôn Vùi",
            "Bí Mật Nền Văn Minh Maya",
            "Những Lời Nguyền Cổ Xưa Có Thật",
        ]

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_empty_title_handling(self):
        """Test behavior when user submits empty title."""
        res = self.guard.check_title("")
        self.assertEqual(res.risk_level, PolicyRiskLevel.DANGER.value)
        self.assertEqual(res.risk_score, 100)
        self.assertFalse(res.is_safe)

    def test_rule_based_scan_red_flags(self):
        """Test detection of high-risk scams, medical claims, and caps spam."""
        # 1. Financial/hack scam
        issues, score = self.guard._rule_based_scan(
            "CÁCH HACK 1 TRIỆU KIM CƯƠNG FREE MỚI NHẤT", []
        )
        self.assertTrue(any("lừa đảo" in i.lower() or "gian lận" in i.lower() for i in issues))
        self.assertGreaterEqual(score, 50)

        # 2. Medical fraud
        issues, score = self.guard._rule_based_scan(
            "Uống nước này là thần dược đặc trị ung thư giai đoạn cuối", []
        )
        self.assertTrue(any("y tế" in i.lower() or "sai lệch" in i.lower() for i in issues))
        self.assertGreaterEqual(score, 50)

        # 3. Excessive punctuation spam
        issues, score = self.guard._rule_based_scan(
            "Tin chấn động thế giới hôm nay???!!!", []
        )
        self.assertTrue(any("dấu câu" in i.lower() for i in issues))

    def test_audience_misalignment_detection(self):
        """Test detection of sudden topic shift (lệch pha khán giả)."""
        # Historical niche: Khảo cổ học / Lịch sử cổ đại
        # Mismatched title: Hack game / Kèo bóng đá
        mismatched_title = "Soi kèo bóng đá Ngoại Hạng Anh hôm nay"
        issues, score = self.guard._rule_based_scan(mismatched_title, self.sample_history)
        
        self.assertTrue(any("lệch pha" in i.lower() for i in issues))

    def test_ai_policy_check_safe_result(self):
        """Test AI policy check returning SAFE result."""
        ai_reply = """```json
{
  "risk_level": "AN TOÀN",
  "risk_score": 15,
  "is_safe": true,
  "misleading_metadata_risk": "Thấp",
  "audience_alignment_status": "Phù Hợp",
  "policy_issues_found": [
    "Không phát hiện vi phạm chính sách"
  ],
  "safe_title_recommendations": [
    "Bí Mật Đền Angkor Wat Chưa Từng Tiết Lộ",
    "Sự Thật Lịch Sử Về Đền Angkor Wat",
    "Khám Phá Di Tích Cổ Angkor Wat"
  ],
  "detailed_analysis": "Tiêu đề hoàn toàn phù hợp với ngách khảo cổ lịch sử của kênh, kích thích tò mò lành mạnh."
}
```

Báo cáo chi tiết...
"""
        self.mock_ai_manager.generate_text.return_value = AIResponse(
            text=ai_reply,
            provider="gemini",
            model="gemini-1.5-flash",
            success=True,
        )

        res: PolicyCheckResult = self.guard.check_title(
            new_title="Giải Mã Bí Ẩn Đền Angkor Wat",
            channel_history=self.sample_history,
            niche_topic="Lịch Sử & Bí Ẩn",
        )

        self.assertEqual(res.risk_level, PolicyRiskLevel.SAFE.value)
        self.assertTrue(res.is_safe)
        self.assertEqual(res.misleading_metadata_risk, "Thấp")
        self.assertEqual(res.audience_alignment_status, "Phù Hợp")
        self.assertEqual(len(res.safe_title_recommendations), 3)
        self.assertIn("BÁO CÁO KIỂM DUYỆT CHÍNH SÁCH YOUTUBE", res.full_markdown_report)

    def test_ai_policy_check_danger_result(self):
        """Test AI policy check returning DANGER result for deceptive clickbait."""
        ai_reply = """```json
{
  "risk_level": "NGUY HIỂM",
  "risk_score": 85,
  "is_safe": false,
  "misleading_metadata_risk": "Cao",
  "audience_alignment_status": "Lệch Pha Hoàn Toàn",
  "policy_issues_found": [
    "Clickbait sai sự thật: Tuyên bố đã tìm thấy người ngoài hành tinh mà không có căn cứ",
    "Nguy cơ bị khán giả report gắn cờ gian lận / lừa dối"
  ],
  "safe_title_recommendations": [
    "Tín Hiệu Lạ Từ Vũ Trụ: Các Nhà Khoa Học Đang Điều Tra Điều Gì?",
    "Giải Mã Giả Thuyết Về Sự Sống Ngoài Trái Đất",
    "Những Phát Hiện Bí Ẩn Nhất Của NASA Về Không Gian"
  ],
  "detailed_analysis": "Tiêu đề giật gân quá đà, hứa hẹn thông tin giật gân gây sốc nhưng sai thực tế."
}
```
"""
        self.mock_ai_manager.generate_text.return_value = AIResponse(
            text=ai_reply,
            provider="openai",
            model="gpt-4o-mini",
            success=True,
        )

        res = self.guard.check_title(
            new_title="NASA ĐÃ TÌM THẤY NGƯỜI NGOÀI HÀNH TINH SỐNG TẠI HÀ NỘI???!!!",
            channel_history=self.sample_history,
        )

        self.assertEqual(res.risk_level, PolicyRiskLevel.DANGER.value)
        self.assertFalse(res.is_safe)
        self.assertEqual(res.misleading_metadata_risk, "Cao")
        self.assertGreaterEqual(res.risk_score, 80)

    def test_fallback_when_ai_offline(self):
        """Test fallback rule-based execution when AI fails."""
        self.mock_ai_manager.generate_text.return_value = AIResponse(
            text="",
            provider="gemini",
            model="gemini-1.5-flash",
            success=False,
            error="Connection refused",
        )

        res = self.guard.check_title(
            new_title="Khám phá lăng mộ Ai Cập cổ đại",
            channel_history=self.sample_history,
        )

        self.assertEqual(res.method_used, "Rule-Based Fallback")
        self.assertEqual(res.risk_level, PolicyRiskLevel.SAFE.value)
        self.assertTrue(res.is_safe)
        self.assertGreater(len(res.safe_title_recommendations), 0)

    def test_export_report_to_markdown(self):
        """Test exporting policy check report to .md file."""
        res = PolicyCheckResult(
            new_title="Test Title Export",
            risk_level="AN TOÀN",
            risk_score=10,
            is_safe=True,
            misleading_metadata_risk="Thấp",
            audience_alignment_status="Phù Hợp",
            full_markdown_report="# Báo Cáo Kiểm Duyệt Chính Sách\n\nNội dung an toàn.",
        )

        out_path = Path(self.temp_dir.name) / "test_policy.md"
        saved = self.guard.export_report_to_markdown(res, output_path=out_path)

        self.assertTrue(saved.is_file())
        with open(saved, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("# Báo Cáo Kiểm Duyệt Chính Sách", content)


if __name__ == "__main__":
    unittest.main()
