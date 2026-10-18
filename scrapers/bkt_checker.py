"""
BKT Checker Module (scrapers/bkt_checker.py)
Kiểm tra trạng thái Bật Kiếm Tiền (BKT) của kênh và video YouTube hoàn toàn miễn phí, không cần đăng nhập.

Nguyên lý hoạt động:
1. Bóc tách mã nguồn trang video và trang kênh của đối thủ.
2. Phân tích chuỗi dữ liệu nhúng `ytInitialPlayerResponse` và `ytInitialData`.
3. Nhận diện các cờ quảng cáo và chỉ số đối tác YouTube Partner Program (YPP):
   - Cờ quảng cáo video: `adPlacements`, `adSlots`, `playerAds`, `interstitialAdPlacements`.
   - Cờ kiếm tiền chi tiết: `monetizationDetails`, `isMonetized`.
   - Cờ tính năng chỉ kênh BKT mới có:
     + Nút Hội viên (Channel Memberships / Sponsor Button / Tham gia).
     + Nút Cảm ơn (Super Thanks / Super Chat).
     + Giá kệ bán hàng (Merchandise Shelf / Store).
4. Tính toán độ tin cậy (Confidence Score) và trả về kết quả chuẩn xác:
   - "ĐÃ BẬT KIẾM TIỀN" (Monetized)
   - "CHƯA BẬT (HOẶC TẮT)" (Not Monetized)
   - "KHÔNG XÁC ĐỊNH" (Unknown)
"""

import json
import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union

import requests
import yt_dlp

from scrapers.channel_resolver import ChannelResolver

logger = logging.getLogger(__name__)


class BKTStatus(str, Enum):
    """Trạng thái Bật Kiếm Tiền."""
    MONETIZED = "ĐÃ BẬT KIẾM TIỀN"
    NOT_MONETIZED = "CHƯA BẬT (HOẶC TẮT)"
    UNKNOWN = "KHÔNG XÁC ĐỊNH"


@dataclass
class BKTCheckResult:
    """Kết quả kiểm tra Bật Kiếm Tiền."""
    target_input: str
    is_monetized: bool
    status_text: str  # "ĐÃ BẬT KIẾM TIỀN" | "CHƯA BẬT (HOẶC TẮT)" | "KHÔNG XÁC ĐỊNH"
    confidence_score: float = 0.0  # 0.0 -> 1.0 (ví dụ: 0.95 = 95% tin cậy)

    # Các bằng chứng xác thực (Evidences)
    evidence_signals: List[str] = field(default_factory=list)
    has_ad_placements: bool = False
    has_memberships: bool = False
    has_super_thanks: bool = False
    has_merch_shelf: bool = False

    # Thông tin bổ trợ
    checked_video_id: Optional[str] = None
    checked_video_title: Optional[str] = None
    channel_id: Optional[str] = None
    channel_name: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)
    checked_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class BKTChecker:
    """
    Công cụ kiểm tra trạng thái Bật Kiếm Tiền của Kênh hoặc Video YouTube.
    Không yêu cầu đăng nhập tài khoản Google hay Quota API.
    """

    USER_AGENT = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/128.0.0.0 Safari/537.36"
    )

    def __init__(
        self,
        resolver: Optional[ChannelResolver] = None,
        timeout: int = 15,
    ):
        """
        Khởi tạo BKTChecker.
        :param resolver: Thể hiện ChannelResolver để phân giải link kênh.
        :param timeout: Thời gian chờ yêu cầu mạng (giây).
        """
        self.resolver = resolver or ChannelResolver()
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": self.USER_AGENT,
            "Accept-Language": "en-US,en;q=0.9,vi;q=0.8",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        })

    def check(self, target: str) -> BKTCheckResult:
        """
        Hàm kiểm tra vạn năng: Tự động phân loại xem target là link video hay link kênh.
        
        :param target: Link video (youtube.com/watch?v=...), short (youtube.com/shorts/...),
                       hoặc link kênh (@handle, /channel/UC...), hoặc ID.
        :return: BKTCheckResult.
        """
        target_str = str(target).strip()
        if not target_str:
            return BKTCheckResult(
                target_input=target_str,
                is_monetized=False,
                status_text=BKTStatus.UNKNOWN.value,
                confidence_score=0.0,
                evidence_signals=["Đầu vào trống."],
                checked_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            )

        # 1. Kiểm tra nếu là link Video hoặc Short
        video_id = self._extract_video_id(target_str)
        if video_id:
            logger.info("Target identified as Video ID: %s", video_id)
            return self.check_video(video_id)

        # 2. Ngược lại coi là link Kênh / Handle
        logger.info("Target identified as Channel: %s", target_str)
        return self.check_channel(target_str)

    def check_video(self, video_url_or_id: str) -> BKTCheckResult:
        """
        Kiểm tra trạng thái BKT trực tiếp từ một Video YouTube.
        
        :param video_url_or_id: ID video (11 ký tự) hoặc URL video.
        :return: BKTCheckResult.
        """
        video_id = self._extract_video_id(video_url_or_id) or video_url_or_id.strip()
        url = f"https://www.youtube.com/watch?v={video_id}"

        evidences: List[str] = []
        has_ads = False
        has_memberships = False
        has_super_thanks = False
        has_merch = False
        channel_name = None
        channel_id = None
        video_title = None

        try:
            resp = self.session.get(url, timeout=self.timeout)
            if resp.status_code == 200:
                html = resp.text
                
                # Bóc tách ytInitialPlayerResponse
                player_data = self._extract_player_response(html)
                
                # Kiểm tra thông tin video & kênh
                if player_data:
                    video_details = player_data.get("videoDetails", {})
                    video_title = video_details.get("title")
                    channel_name = video_details.get("author")
                    channel_id = video_details.get("channelId")

                    # Quét cờ quảng cáo trong player_data
                    ad_signals = self._inspect_player_ads(player_data)
                    if ad_signals:
                        has_ads = True
                        evidences.extend(ad_signals)

                # Quét cờ trong toàn bộ HTML trang
                html_signals, memberships_found, thanks_found, merch_found = self._inspect_html_signals(html)
                if html_signals:
                    evidences.extend(html_signals)
                if memberships_found:
                    has_memberships = True
                if thanks_found:
                    has_super_thanks = True
                if merch_found:
                    has_merch = True

        except Exception as exc:
            logger.warning("Error fetching watch page for %s: %s", video_id, exc)

        # Fallback kiểm tra qua yt-dlp nếu không lấy được bằng requests
        if not evidences:
            ytdl_evidences, ytdl_title, ytdl_author, ytdl_cid = self._check_via_ytdlp(url)
            if ytdl_evidences:
                evidences.extend(ytdl_evidences)
                has_ads = True
                video_title = video_title or ytdl_title
                channel_name = channel_name or ytdl_author
                channel_id = channel_id or ytdl_cid

        # Tính toán kết luận
        is_monetized, status_text, confidence = self._evaluate_verdict(
            has_ads=has_ads,
            has_memberships=has_memberships,
            has_super_thanks=has_super_thanks,
            has_merch=has_merch,
            evidences=evidences,
        )

        return BKTCheckResult(
            target_input=video_url_or_id,
            is_monetized=is_monetized,
            status_text=status_text,
            confidence_score=confidence,
            evidence_signals=evidences,
            has_ad_placements=has_ads,
            has_memberships=has_memberships,
            has_super_thanks=has_super_thanks,
            has_merch_shelf=has_merch,
            checked_video_id=video_id,
            checked_video_title=video_title,
            channel_id=channel_id,
            channel_name=channel_name,
            checked_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        )

    def check_channel(self, channel_input: str) -> BKTCheckResult:
        """
        Kiểm tra trạng thái BKT của một Kênh YouTube.
        Cơ chế:
        1. Phân giải link/handle về Channel ID chuẩn.
        2. Quét trang chủ kênh để tìm tính năng Hội viên (Join) / Cửa hàng.
        3. Lấy 1-2 video dài mới nhất của kênh để kiểm tra cờ quảng cáo `adPlacements`.
        
        :param channel_input: Link kênh (@handle, youtube.com/channel/UC...), hoặc Channel ID.
        :return: BKTCheckResult.
        """
        evidences: List[str] = []
        has_memberships = False
        has_merch = False
        channel_name = None

        # 1. Phân giải Channel ID
        if hasattr(self.resolver, "resolve"):
            channel_id = self.resolver.resolve(channel_input)
        elif hasattr(self.resolver, "resolve_channel_id"):
            channel_id = self.resolver.resolve_channel_id(channel_input)
        else:
            channel_id = None
        if not channel_id:
            return BKTCheckResult(
                target_input=channel_input,
                is_monetized=False,
                status_text=BKTStatus.UNKNOWN.value,
                confidence_score=0.0,
                evidence_signals=[f"Không thể phân giải Channel ID từ: '{channel_input}'"],
                checked_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
            )

        # 2. Quét trang kênh để tìm cờ Hội viên (Join / Sponsor)
        channel_url = f"https://www.youtube.com/channel/{channel_id}"
        try:
            resp = self.session.get(channel_url, timeout=self.timeout)
            if resp.status_code == 200:
                html = resp.text
                
                # Trích xuất tên kênh từ title
                m_title = re.search(r"<title>(.*?) - YouTube</title>", html)
                if m_title:
                    channel_name = m_title.group(1).strip()

                # Kiểm tra nút Hội viên trên trang kênh
                if any(x in html for x in [
                    "\"sponsorButton\"",
                    "\"browseEndpoint\":{\"browseId\":\"" + channel_id + "/membership\"",
                    "\"text\":{\"runs\":[{\"text\":\"Tham gia\"}]}",
                    "\"text\":{\"runs\":[{\"text\":\"Join\"}]}",
                ]):
                    has_memberships = True
                    evidences.append("✅ Phát hiện Nút Hội viên (Channel Memberships/Join) trên trang kênh.")

                # Kiểm tra kệ hàng hóa
                if "merchandiseShelfRenderer" in html or "\"title\":{\"runs\":[{\"text\":\"Cửa hàng\"}]}" in html:
                    has_merch = True
                    evidences.append("✅ Phát hiện Giá kệ hàng hóa (Merchandise Store) trên kênh.")

        except Exception as e:
            logger.warning("Could not fetch channel page for %s: %s", channel_id, e)

        # 3. Lấy 1-2 video mới nhất của kênh để kiểm tra cờ quảng cáo
        latest_video_ids = self._get_recent_video_ids_from_channel(channel_id, max_count=2)
        
        checked_vid_id = None
        checked_vid_title = None
        has_ads = False
        has_super_thanks = False

        if latest_video_ids:
            for v_id in latest_video_ids:
                v_res = self.check_video(v_id)
                if not checked_vid_id:
                    checked_vid_id = v_res.checked_video_id
                    checked_vid_title = v_res.checked_video_title
                    channel_name = channel_name or v_res.channel_name

                if v_res.has_ad_placements:
                    has_ads = True
                    for ev in v_res.evidence_signals:
                        if ev not in evidences:
                            evidences.append(f"Video [{v_id}]: {ev}")

                if v_res.has_memberships and not has_memberships:
                    has_memberships = True
                    evidences.append("✅ Phát hiện Nút Hội viên (Join) trên trang video.")

                if v_res.has_super_thanks and not has_super_thanks:
                    has_super_thanks = True
                    evidences.append("✅ Phát hiện Nút Cảm ơn (Super Thanks) trên video.")

                # Nếu đã chắc chắn có quảng cáo và có nút thành viên thì không cần check thêm
                if has_ads and (has_memberships or has_super_thanks):
                    break
        else:
            evidences.append("⚠️ Không tìm thấy video công khai nào của kênh để quét thẻ quảng cáo.")

        # 4. Tính toán kết luận
        is_monetized, status_text, confidence = self._evaluate_verdict(
            has_ads=has_ads,
            has_memberships=has_memberships,
            has_super_thanks=has_super_thanks,
            has_merch=has_merch,
            evidences=evidences,
        )

        return BKTCheckResult(
            target_input=channel_input,
            is_monetized=is_monetized,
            status_text=status_text,
            confidence_score=confidence,
            evidence_signals=evidences,
            has_ad_placements=has_ads,
            has_memberships=has_memberships,
            has_super_thanks=has_super_thanks,
            has_merch_shelf=has_merch,
            checked_video_id=checked_vid_id,
            checked_video_title=checked_vid_title,
            channel_id=channel_id,
            channel_name=channel_name,
            checked_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        )

    # -------------------------------------------------------------------------
    # Internal Inspections & Parsing Helpers
    # -------------------------------------------------------------------------

    def _extract_video_id(self, text: str) -> Optional[str]:
        """Trích xuất Video ID (11 ký tự) từ chuỗi URL hoặc ID trần."""
        if not text:
            return None
        text = text.strip()
        # Direct 11 char ID
        if re.fullmatch(r"[A-Za-z0-9_-]{11}", text):
            return text
        # Watch URL
        m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", text)
        if m:
            return m.group(1)
        return None

    def _extract_player_response(self, html: str) -> Optional[Dict[str, Any]]:
        """Bóc tách chuỗi JSON ytInitialPlayerResponse từ mã nguồn HTML."""
        patterns = [
            r"var\s+ytInitialPlayerResponse\s*=\s*(\{.*?\});(?:\s*var\s+|\s*</script>)",
            r"ytInitialPlayerResponse\s*=\s*(\{.*?\});",
            r"window\[\"ytInitialPlayerResponse\"\]\s*=\s*(\{.*?\});",
        ]
        for pat in patterns:
            match = re.search(pat, html, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(1))
                except Exception:
                    continue
        return None

    def _inspect_player_ads(self, data: Dict[str, Any]) -> List[str]:
        """Kiểm tra các cờ quảng cáo trong ytInitialPlayerResponse."""
        signals = []

        # 1. adPlacements
        ad_placements = data.get("adPlacements")
        if ad_placements and isinstance(ad_placements, list) and len(ad_placements) > 0:
            signals.append(f"✅ Phát hiện cờ `adPlacements` ({len(ad_placements)} vị trí quảng cáo).")

        # 2. playerAds
        player_ads = data.get("playerAds")
        if player_ads and isinstance(player_ads, list) and len(player_ads) > 0:
            signals.append(f"✅ Phát hiện cờ `playerAds` ({len(player_ads)} quảng cáo video).")

        # 3. adSlots
        ad_slots = data.get("adSlots")
        if ad_slots and isinstance(ad_slots, list) and len(ad_slots) > 0:
            signals.append(f"✅ Phát hiện cờ `adSlots` ({len(ad_slots)} khe quảng cáo).")

        # 4. interstitialAdPlacements
        interstitial = data.get("interstitialAdPlacements")
        if interstitial and isinstance(interstitial, list) and len(interstitial) > 0:
            signals.append("✅ Phát hiện cờ `interstitialAdPlacements` (Quảng cáo xen kẽ).")

        # 5. monetizationDetails
        monetization = data.get("monetizationDetails")
        if monetization and isinstance(monetization, dict):
            signals.append("✅ Phát hiện khối dữ liệu `monetizationDetails` của YouTube Partner.")

        return signals

    def _inspect_html_signals(self, html: str) -> Tuple[List[str], bool, bool, bool]:
        """Kiểm tra các cờ kiếm tiền trong mã nguồn HTML thô."""
        signals = []
        has_memberships = False
        has_super_thanks = False
        has_merch = False

        # Cờ isMonetized trong HTML
        if "\"isMonetized\":true" in html or "\"is_monetized\":true" in html or "\"monetized\":true" in html:
            signals.append("✅ Tìm thấy cờ `\"isMonetized\": true` trong mã nguồn trang.")

        # Thẻ meta hoặc script quảng cáo
        if "yt:monetized" in html:
            signals.append("✅ Tìm thấy thẻ meta `yt:monetized`.")

        # Nút Hội viên (Memberships / Sponsor)
        if any(x in html for x in ["\"sponsorButton\"", "browseEndpoint\":{\"browseId\":\"membership\""]):
            has_memberships = True
            signals.append("✅ Phát hiện Nút Hội viên (Memberships).")

        # Super Thanks
        if any(x in html for x in ["\"type\":\"SUPER_THANKS\"", "\"superThanksRenderer\"", "yt-spec-button-shape-next--super-thanks"]):
            has_super_thanks = True
            signals.append("✅ Phát hiện Nút Cảm ơn (Super Thanks).")

        # Merchandise Shelf
        if "merchandiseShelfRenderer" in html:
            has_merch = True
            signals.append("✅ Phát hiện Kệ sản phẩm bán hàng (Merchandise Shelf).")

        return signals, has_memberships, has_super_thanks, has_merch

    def _check_via_ytdlp(
        self, video_url: str
    ) -> Tuple[List[str], Optional[str], Optional[str], Optional[str]]:
        """Dùng yt-dlp để quét thông tin bổ trợ nếu requests bị hạn chế."""
        evidences = []
        title = None
        uploader = None
        channel_id = None

        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "extract_flat": True,
            "extractor_args": {"youtube": {"player_client": ["android", "ios"]}},
        }
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(video_url, download=False)
                if info:
                    title = info.get("title")
                    uploader = info.get("uploader")
                    channel_id = info.get("channel_id")
                    # Một số trường metadata của yt-dlp có chứa thông tin monetization
                    if info.get("is_monetized"):
                        evidences.append("✅ yt-dlp trích xuất cờ `is_monetized: True`.")
        except Exception as e:
            logger.debug("yt-dlp check fallback skipped: %s", e)

        return evidences, title, uploader, channel_id

    def _get_recent_video_ids_from_channel(
        self, channel_id: str, max_count: int = 2
    ) -> List[str]:
        """Kéo 1-2 video ID mới nhất của kênh bằng yt-dlp mà không tốn quota."""
        channel_url = f"https://www.youtube.com/channel/{channel_id}/videos"
        video_ids: List[str] = []

        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": "in_playlist",
            "playlistend": max_count,
            "skip_download": True,
            "extractor_args": {"youtube": {"player_client": ["android", "ios"]}},
        }
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(channel_url, download=False)
                if info and "entries" in info:
                    for entry in info["entries"]:
                        if entry and entry.get("id"):
                            video_ids.append(entry["id"])
                            if len(video_ids) >= max_count:
                                break
        except Exception as exc:
            logger.warning("Could not fetch recent video IDs for channel %s: %s", channel_id, exc)

        return video_ids

    def _evaluate_verdict(
        self,
        has_ads: bool,
        has_memberships: bool,
        has_super_thanks: bool,
        has_merch: bool,
        evidences: List[str],
    ) -> Tuple[bool, str, float]:
        """
        Tổng hợp các bằng chứng và đưa ra kết luận dứt khoát:
        - ĐÃ BẬT KIẾM TIỀN (Monetized)
        - CHƯA BẬT (HOẶC TẮT) (Not Monetized)
        - KHÔNG XÁC ĐỊNH (Unknown)
        """
        # 1. Bằng chứng thép 100%: Nút Hội viên hoặc Super Thanks (Chỉ YPP mới có quyền bật)
        if has_memberships or has_super_thanks:
            confidence = 0.99
            return True, BKTStatus.MONETIZED.value, confidence

        # 2. Bằng chứng cờ quảng cáo video (adPlacements / playerAds)
        if has_ads:
            confidence = 0.95
            return True, BKTStatus.MONETIZED.value, confidence

        # 3. Kệ sản phẩm bán hàng
        if has_merch:
            confidence = 0.90
            return True, BKTStatus.MONETIZED.value, confidence

        # 4. Nếu không có bất kỳ bằng chứng nào
        if evidences and any("Không thể phân giải" in ev or "Đầu vào trống" in ev for ev in evidences):
            return False, BKTStatus.UNKNOWN.value, 0.0

        # Nếu quét thành công nhưng hoàn toàn không có dấu vết quảng cáo hay YPP
        confidence = 0.85
        return False, BKTStatus.NOT_MONETIZED.value, confidence
