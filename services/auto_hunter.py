"""
Auto Hunter Service Module
Chế độ "Auto Săn Ngách":
- Nhận từ khóa hạt giống và mục tiêu số lượng kênh cần gom (vd: 10 kênh).
- Tự động mở rộng từ khóa ngách liên quan (qua KeywordSuggester).
- Tự động duyệt qua từng từ khóa, tìm kiếm kênh, bóc tách chỉ số và lọc theo FilterCriteria.
- Tự động dừng ngay khi gom đủ số lượng kênh mục tiêu để tiết kiệm tối đa Quota API và thời gian.
"""

from typing import List, Dict, Any, Optional, Callable, Set
import logging
import time
from dataclasses import dataclass, field

from core.api_rotary import APIRotaryManager, AllKeysExhaustedError
from core.filter_engine import FilterEngine, FilterCriteria, ChannelStats
from scrapers.keyword_suggest import KeywordSuggester
import yt_dlp
import re
import requests

logger = logging.getLogger(__name__)


@dataclass
class AutoHunterProgress:
    """Thông tin trạng thái tiến trình của Auto Hunter để cập nhật UI."""
    current_keyword: str = ""
    channels_found: int = 0
    target_count: int = 10
    keywords_checked: int = 0
    total_keywords_in_queue: int = 0
    status_message: str = "Đang khởi động..."
    is_completed: bool = False
    is_stopped: bool = False
    current_results: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def progress_percent(self) -> float:
        if self.target_count <= 0:
            return 0.0
        return min(100.0, round((self.channels_found / self.target_count) * 100, 1))

    def to_dict(self) -> Dict[str, Any]:
        return {
            "current_keyword": self.current_keyword,
            "channels_found": self.channels_found,
            "found_channels": self.channels_found,
            "target_count": self.target_count,
            "target_channels": self.target_count,
            "keywords_checked": self.keywords_checked,
            "total_keywords_in_queue": self.total_keywords_in_queue,
            "status_message": self.status_message,
            "message": self.status_message,
            "is_completed": self.is_completed,
            "is_stopped": self.is_stopped,
            "progress_percent": self.progress_percent,
            "percent": self.progress_percent,
            "results": self.current_results,
        }



class AutoHunter:
    """
    Dịch vụ Auto Săn Ngách tự động duyệt từ khóa và gom kênh đạt chuẩn.
    """

    def __init__(
        self,
        api_manager: Optional[APIRotaryManager] = None,
        suggester: Optional[KeywordSuggester] = None,
        **kwargs
    ):
        self.api_manager = api_manager
        self.suggester = suggester or kwargs.get("keyword_suggester") or KeywordSuggester()
        self.channel_resolver = kwargs.get("channel_resolver")
        self.filter_engine = kwargs.get("filter_engine")
        self._is_stopped = False

    def stop(self) -> None:
        """Yêu cầu dừng tiến trình săn kênh ngay lập tức."""
        self._is_stopped = True
        logger.info("Đã nhận lệnh dừng Auto Hunter.")

    def hunt(
        self,
        seed_keyword: str,
        criteria: FilterCriteria,
        target_count: int = 10,
        target_channel_count: Optional[int] = None,
        country_code: str = "VN",
        lang: str = "vi",
        max_keywords_to_try: int = 25,
        progress_callback: Optional[Callable[[AutoHunterProgress], None]] = None
    ) -> List[ChannelStats]:
        if target_channel_count is not None:
            target_count = target_channel_count
        """
        Khởi chạy chu trình Auto Săn Ngách.

        Args:
            seed_keyword: Từ khóa ban đầu (ví dụ: "truyện ma", "crypto", "recap phim")
            criteria: Bộ tiêu chí lọc (Sub, View, Ratio, Views/day...)
            target_count: Số lượng kênh cần gom đủ (mặc định 10 kênh)
            country_code: Mã quốc gia (VN, US, JP, ...)
            lang: Mã ngôn ngữ (vi, en, ...)
            max_keywords_to_try: Số lượng từ khóa tối đa sẽ duyệt nếu chưa đủ kênh
            progress_callback: Hàm nhận callback cập nhật tiến độ cho UI

        Returns:
            Danh sách các kênh ChannelStats đã được lọc đạt chuẩn.
        """
        self._is_stopped = False
        collected_channels: List[ChannelStats] = []
        seen_channel_ids: Set[str] = set()

        keywords_checked = 0
        keywords_queue: List[str] = []

        def _notify(msg: str, current_kw: str = "", completed: bool = False):
            if progress_callback:
                progress = AutoHunterProgress(
                    current_keyword=current_kw,
                    channels_found=len(collected_channels),
                    target_count=target_count,
                    keywords_checked=keywords_checked,
                    total_keywords_in_queue=len(keywords_queue),
                    status_message=msg,
                    is_completed=completed,
                    is_stopped=self._is_stopped,
                    current_results=[c.to_dict() for c in collected_channels],
                )
                progress_callback(progress)

        _notify("Đang mở rộng danh sách từ khóa ngách...", seed_keyword)

        # 1. Mở rộng từ khóa ngách sâu từ seed keyword
        keywords_queue = self.suggester.get_deep_niche_keywords(
            seed_keyword=seed_keyword,
            country_code=country_code,
            lang=lang,
            use_modifiers=True,
            use_alphabet=True,
            max_total=max_keywords_to_try
        )

        # Đảm bảo seed keyword luôn ở vị trí đầu tiên
        if seed_keyword not in keywords_queue:
            keywords_queue.insert(0, seed_keyword)

        logger.info(f"Đã chuẩn bị {len(keywords_queue)} từ khóa ngách để săn kênh: {keywords_queue[:5]}...")

        # 2. Duyệt qua từng từ khóa cho đến khi gom đủ số lượng kênh
        for kw in keywords_queue:
            if self._is_stopped:
                _notify("🛑 Đã dừng quét theo yêu cầu của người dùng.", kw)
                break

            if len(collected_channels) >= target_count:
                _notify(f"🎉 ĐÃ GOM ĐỦ {target_count} KÊNH ĐẠT CHUẨN! Tự động dừng để tiết kiệm Quota.", kw, completed=True)
                break

            keywords_checked += 1
            _notify(f"🎯 Đang săn từ khóa: '{kw}' ({len(collected_channels)}/{target_count} kênh)...", kw)

            # 3. Tìm danh sách kênh cho từ khóa hiện tại
            candidate_ids = self._search_channel_ids_for_keyword(kw, max_results=15)
            # Lọc bỏ các kênh đã từng quét để tránh trùng lặp
            new_candidate_ids = [cid for cid in candidate_ids if cid not in seen_channel_ids]

            if not new_candidate_ids:
                continue

            for cid in new_candidate_ids:
                seen_channel_ids.add(cid)

            # 4. Lấy thông tin thống kê chi tiết của các kênh
            channels_data = self._fetch_channels_data(new_candidate_ids)

            # 5. Phân tích chỉ số vàng và lọc theo tiêu chuẩn
            for raw_ch in channels_data:
                if self._is_stopped:
                    break

                stats = FilterEngine.calculate_metrics(raw_ch)

                if FilterEngine.matches(stats, criteria):
                    collected_channels.append(stats)
                    logger.info(
                        f"✅ Tìm thấy kênh chuẩn [{len(collected_channels)}/{target_count}]: "
                        f"{stats.title} | Ratio: {stats.view_to_sub_ratio} | Views/Day: {stats.views_per_day:,.0f}"
                    )
                    _notify(f"Đã gom thêm: {stats.title} ({stats.status_label})", kw)

                    if len(collected_channels) >= target_count:
                        break

            # Tạm nghỉ nhẹ 0.3s để tránh bị YouTube throttle
            time.sleep(0.3)

        if not self._is_stopped:
            if len(collected_channels) >= target_count:
                _notify(f"🎉 ĐÃ GOM ĐỦ {target_count} KÊNH ĐẠT CHUẨN!", completed=True)
            else:
                _notify(f"Đã quét hết danh sách từ khóa. Gom được {len(collected_channels)}/{target_count} kênh thỏa mãn bộ lọc.", completed=True)

        return collected_channels[:target_count]

    def _search_channel_ids_for_keyword(self, keyword: str, max_results: int = 15) -> List[str]:
        """
        Tìm kiếm danh sách Channel IDs theo từ khóa.
        Ưu tiên dùng YouTube API Rotary (nếu có key), fallback sang yt-dlp.
        """
        channel_ids: List[str] = []

        # 1. Thử dùng YouTube Data API v3
        if self.api_manager and self.api_manager.available_keys_count > 0:
            try:
                def _api_call(client):
                    return client.search().list(
                        part="id",
                        q=keyword,
                        type="channel",
                        maxResults=max_results
                    ).execute()

                res = self.api_manager.execute_with_retry(_api_call)
                for item in res.get("items", []):
                    cid = item.get("id", {}).get("channelId")
                    if cid and cid.startswith("UC"):
                        channel_ids.append(cid)

                if channel_ids:
                    return channel_ids
            except Exception as e:
                logger.warning(f"Lỗi khi search kênh bằng API cho từ khóa '{keyword}': {e}. Đang fallback sang yt-dlp...")

        # 2. Fast direct YouTube search via requests (0.8s)
        try:
            import urllib.parse
            q = urllib.parse.quote(keyword)
            url = f"https://www.youtube.com/results?search_query={q}"
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
                "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
            }
            resp = requests.get(url, headers=headers, timeout=5)
            if resp.status_code == 200:
                raw_cids = re.findall(r'"(?:channelId|browseId)":"(UC[a-zA-Z0-9_-]{22})"', resp.text)
                for cid in raw_cids:
                    if cid not in channel_ids:
                        channel_ids.append(cid)
                    if len(channel_ids) >= max_results:
                        break
                if channel_ids:
                    return channel_ids
        except Exception as e:
            logger.debug(f"Direct search error: {e}")

        # 3. Fallback sang yt-dlp search (0 Quota API)
        try:
            ydl_opts = {
                "quiet": True,
                "no_warnings": True,
                "extract_flat": True,
                "skip_download": True,
                "playlistend": max_results,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(f"ytsearch{max_results}:{keyword}", download=False)
                for entry in info.get("entries") or []:
                    cid = entry.get("channel_id") or entry.get("uploader_id")
                    if cid and cid.startswith("UC") and cid not in channel_ids:
                        channel_ids.append(cid)
        except Exception as e:
            logger.warning(f"Lỗi khi search bằng yt-dlp cho từ khóa '{keyword}': {e}")

        return channel_ids

    def _fetch_channels_data(self, channel_ids: List[str]) -> List[Dict[str, Any]]:
        """
        Lấy thông tin statistics và snippet cho danh sách Channel IDs.
        """
        if not channel_ids:
            return []

        # 1. Nếu có API Key: batch request 50 channels cùng lúc (siêu tiết kiệm Quota)
        if self.api_manager and self.api_manager.available_keys_count > 0:
            results = []
            # Chia thành từng batch 50 IDs
            for i in range(0, len(channel_ids), 50):
                batch = channel_ids[i:i + 50]
                try:
                    def _api_call(client):
                        return client.channels().list(
                            part="snippet,statistics",
                            id=",".join(batch)
                        ).execute()

                    res = self.api_manager.execute_with_retry(_api_call)
                    results.extend(res.get("items", []))
                except Exception as e:
                    logger.warning(f"Lỗi khi batch fetch kênh qua API: {e}")
                    break

            if results:
                return results

        # 2. Fallback siêu tốc: Cào trực tiếp trang /about qua HTTP requests (0.4s/kênh)
        fallback_results = []
        for cid in channel_ids[:8]:
            if self._is_stopped:
                break
            ch_data = self._scrape_channel_fast_html(cid)
            if ch_data:
                fallback_results.append(ch_data)
            else:
                # Fallback nhẹ sang yt-dlp nếu không parse được qua HTML
                try:
                    ydl_opts = {"quiet": True, "no_warnings": True, "extract_flat": True, "skip_download": True}
                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        info = ydl.extract_info(f"https://www.youtube.com/channel/{cid}", download=False)
                        if info:
                            fallback_results.append({
                                "id": cid,
                                "snippet": {
                                    "title": info.get("channel") or info.get("uploader") or cid,
                                    "description": info.get("description") or "",
                                    "publishedAt": "",
                                },
                                "statistics": {
                                    "viewCount": info.get("view_count") or 0,
                                    "subscriberCount": info.get("channel_follower_count") or info.get("subscriber_count") or 0,
                                    "videoCount": info.get("playlist_count") or 0,
                                },
                            })
                except Exception:
                    pass

        return fallback_results

    @staticmethod
    def _parse_subscribers_text(text: str) -> int:
        """Parse chuỗi số lượng người đăng ký tiếng Việt hoặc tiếng Anh thành số nguyên."""
        if not text:
            return 0
        t = text.lower().replace(",", ".")
        m = re.search(r"([\d\.]+)\s*(?:triệu|tr|m)\b", t)
        if m:
            return int(float(m.group(1)) * 1_000_000)
        m = re.search(r"([\d\.]+)\s*(?:nghìn|ngàn|n|k)\b", t)
        if m:
            return int(float(m.group(1)) * 1_000)
        m = re.search(r"([\d\.]+)", t)
        if m:
            cleaned = m.group(1).replace(".", "")
            return int(cleaned) if cleaned.isdigit() else 0
        return 0

    @staticmethod
    def _parse_views_text(text: str) -> int:
        """Parse chuỗi tổng số lượt xem kênh thành số nguyên."""
        if not text:
            return 0
        m = re.search(r"([\d\.,]+)", text)
        if m:
            digits = re.sub(r"[^\d]", "", m.group(1))
            return int(digits) if digits else 0
        return 0

    def _scrape_channel_fast_html(self, cid: str) -> Optional[Dict[str, Any]]:
        """Cào siêu tốc thông tin kênh YouTube qua web scraping nhẹ (~0.4s)."""
        url = f"https://www.youtube.com/channel/{cid}/about"
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
        }
        try:
            resp = requests.get(url, headers=headers, timeout=4)
            if resp.status_code != 200:
                return None
            html = resp.text

            # Tên kênh
            title_m = re.search(r'<meta property="og:title" content="([^"]+)"', html)
            title = title_m.group(1) if title_m else cid

            # Mô tả
            desc_m = re.search(r'<meta property="og:description" content="([^"]+)"', html)
            desc = desc_m.group(1) if desc_m else ""

            # Avatar / Thumbnail
            img_m = re.search(r'<meta property="og:image" content="([^"]+)"', html)
            avatar_url = img_m.group(1) if img_m else ""

            # Subscribers (hỗ trợ cả chuỗi trực tiếp và đối tượng lồng)
            subs_m = re.search(r'"subscriberCountText":(?:\s*"([^"]+)"|\{[^}]*"label":"([^"]+)"|\{[^}]*"simpleText":"([^"]+)")', html)
            subs_str = ""
            if subs_m:
                subs_str = subs_m.group(1) or subs_m.group(2) or subs_m.group(3) or ""
            subs = self._parse_subscribers_text(subs_str)

            # Views (hỗ trợ cả chuỗi trực tiếp và đối tượng lồng)
            views_m = re.search(r'"viewCountText":(?:\s*"([^"]+)"|\{[^}]*"label":"([^"]+)"|\{[^}]*"simpleText":"([^"]+)")', html)
            views_str = ""
            if views_m:
                views_str = views_m.group(1) or views_m.group(2) or views_m.group(3) or ""
            views = self._parse_views_text(views_str)

            # Ngày tạo
            joined_m = re.search(r'"joinedDateText":(?:\s*"([^"]+)"|\{[^}]*"text":"([^"]+)"|\{[^}]*"content":"([^"]+)")', html)
            published_at = ""
            if joined_m:
                published_at = joined_m.group(1) or joined_m.group(2) or joined_m.group(3) or ""

            return {
                "id": cid,
                "snippet": {
                    "title": title,
                    "description": desc,
                    "publishedAt": published_at,
                    "thumbnails": {
                        "default": {"url": avatar_url},
                        "high": {"url": avatar_url},
                    },
                },
                "statistics": {
                    "viewCount": views,
                    "subscriberCount": subs,
                    "videoCount": 0,
                },
            }
        except Exception:
            return None

