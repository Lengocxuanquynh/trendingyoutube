"""
Kiểm thử thực tế (Live Test) bộ phân giải Channel ID với 10 định dạng/kênh thực tế trên YouTube.
Không cần cấu hình YouTube API Key (dùng cơ chế cào Web 0 Quota).
"""

import unittest
from scrapers.channel_resolver import ChannelResolver


class TestLiveChannelResolver(unittest.TestCase):
    def setUp(self):
        self.resolver = ChannelResolver()

    def test_live_resolution_10_formats(self):
        """Kiểm tra phân giải 10 liên kết YouTube thực tế sang Channel ID chuẩn (UC...)."""
        samples = [
            # 1. Channel ID trực tiếp
            ("UCX6OQ3DkcsbYNE6H8uQQuVA", "UCX6OQ3DkcsbYNE6H8uQQuVA"),
            # 2. Channel URL chuẩn
            ("https://www.youtube.com/channel/UCX6OQ3DkcsbYNE6H8uQQuVA", "UCX6OQ3DkcsbYNE6H8uQQuVA"),
            # 3. Handle quốc tế (@MrBeast)
            ("https://www.youtube.com/@MrBeast", "UCX6OQ3DkcsbYNE6H8uQQuVA"),
            # 4. Handle không có https (@MrBeast)
            ("@MrBeast", "UCX6OQ3DkcsbYNE6H8uQQuVA"),
            # 5. Handle viết thường
            ("youtube.com/@mrbeast", "UCX6OQ3DkcsbYNE6H8uQQuVA"),
            # 6. Video watch URL
            ("https://www.youtube.com/watch?v=0e3GPea1Tyg", "UCX6OQ3DkcsbYNE6H8uQQuVA"),
            # 7. Shortened Video URL youtu.be
            ("https://youtu.be/0e3GPea1Tyg", "UCX6OQ3DkcsbYNE6H8uQQuVA"),
            # 8. Video Shorts URL
            ("https://www.youtube.com/shorts/0e3GPea1Tyg", "UCX6OQ3DkcsbYNE6H8uQQuVA"),
            # 9. Handle kênh Việt Nam (@VieChannel)
            ("https://www.youtube.com/@VieChannel", "UC778BXsh-QBSVTXIdX0djUA"),
            # 10. Channel ID với query string phức tạp
            ("https://www.youtube.com/channel/UC778BXsh-QBSVTXIdX0djUA?sub_confirmation=1&feature=share", "UC778BXsh-QBSVTXIdX0djUA"),
        ]

        success_count = 0
        for idx, (raw_input, expected_cid) in enumerate(samples, 1):
            try:
                resolved_cid = self.resolver.resolve(raw_input)
                self.assertTrue(self.resolver.is_canonical_channel_id(resolved_cid))
                if expected_cid:
                    self.assertEqual(resolved_cid, expected_cid)
                print(f"[{idx}/10] ✅ Phân giải thành công: {raw_input} -> {resolved_cid}")
                success_count += 1
            except Exception as e:
                print(f"[{idx}/10] ❌ Thất bại: {raw_input} -> Lỗi: {e}")

        self.assertEqual(success_count, 10, "Cần phân giải thành công toàn bộ 10 mẫu link!")


if __name__ == "__main__":
    unittest.main()
