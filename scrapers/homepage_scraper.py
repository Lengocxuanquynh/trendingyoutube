"""
Homepage Scraper Module
Cào danh sách video thịnh hành / trang chủ YouTube theo quốc gia (0 Quota API qua yt-dlp hoặc 1 Quota API qua chart=mostPopular).
Hỗ trợ đa quốc gia: VN, US, UK, JP, KR, IN, FR, v.v.
Tự động trích xuất các cụm từ khóa nổi bật (Hot Niches) từ tiêu đề video thịnh hành.
"""

from typing import List, Dict, Any, Optional
import logging
import re
from datetime import datetime, timezone
from collections import Counter
from dataclasses import dataclass, asdict
import requests
import yt_dlp

logger = logging.getLogger(__name__)

# Bảng cấu hình tìm kiếm trending theo quốc gia
COUNTRY_QUERY_MAP = {
    "VN": "thịnh hành việt nam 2026",
    "US": "trending united states 2026",
    "GB": "trending united kingdom",
    "JP": "trending japan 日本",
    "KR": "trending korea 한국",
    "IN": "trending india",
    "FR": "trending france",
    "DE": "trending germany",
    "TH": "trending thailand",
    "GLOBAL": "trending world viral",
}

# Các từ rác / dừng (stopwords) cần loại bỏ khi phân tích ngách hot
STOP_WORDS = {
    "official", "video", "mv", "music", "lyrics", "audio", "full", "hd", "4k", 
    "live", "tập", "tap", "phim", "nhạc", "song", "remix", "cover", "teaser",
    "trailer", "shorts", "the", "and", "của", "và", "trong", "cho", "với", "là"
}


def format_relative_date(date_str: str) -> str:
    """Đổi chuỗi ngày tháng sang dạng thân thiện (vd: 2 giờ trước, 1 ngày trước)."""
    if not date_str:
        return "Mới"
    try:
        if "T" in date_str:
            dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
        elif len(date_str) == 8 and date_str.isdigit():
            dt = datetime.strptime(date_str, "%Y%m%d").replace(tzinfo=timezone.utc)
        else:
            return "Mới"
        now = datetime.now(timezone.utc)
        diff = now - dt
        hours = int(diff.total_seconds() // 3600)
        days = int(diff.total_seconds() // 86400)
        if hours < 1:
            return "Vừa xong"
        if hours < 24:
            return f"{hours} giờ trước"
        if days == 1:
            return "Hôm qua"
        if days < 7:
            return f"{days} ngày trước"
        if days < 30:
            return f"{days // 7} tuần trước"
        return f"{days // 30} tháng trước"
    except Exception:
        return "Mới"


@dataclass
class VideoSummary:
    video_id: str
    title: str
    channel_name: str
    channel_id: Optional[str] = None
    channel_url: Optional[str] = None
    view_count: int = 0
    duration: int = 0  # Giây
    thumbnail_url: str = ""
    published_date: str = ""
    video_url: str = ""
    upload_date_formatted: str = ""

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        if not d.get("upload_date_formatted"):
            d["upload_date_formatted"] = format_relative_date(self.published_date)
        return d


class HomepageScraper:
    """
    Cào video trang chủ / thịnh hành của YouTube theo vùng địa lý.
    Tự động ưu tiên bảng xếp hạng Live Trending (chart=mostPopular) của YouTube để đảm bảo
    video là MỚI NHẤT VỪA PHÁT HÀNH và CÓ VIEW CAO NHẤT.
    """

    def __init__(self, api_manager: Optional[Any] = None, request_timeout: int = 15):
        self.api_manager = api_manager
        self.request_timeout = request_timeout

    def _build_ydl_opts(self, country_code: str = "US", max_videos: int = 30) -> Dict[str, Any]:
        """Cấu hình các tham số yt-dlp tối ưu cho việc lấy metadata nhanh."""
        lang = "vi" if country_code == "VN" else "en"
        return {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": True,
            "skip_download": True,
            "playlistend": max_videos,
            "socket_timeout": self.request_timeout,
            "http_headers": {
                "Accept-Language": f"{lang}-{country_code},{lang};q=0.9,en;q=0.8",
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
            },
        }

    def fetch_trending_api(self, country_code: str = "VN", max_videos: int = 20) -> List[VideoSummary]:
        """
        Lấy trực tiếp bảng xếp hạng Live Trending của YouTube (chart=mostPopular).
        Chỉ tốn 1 Quota API, trả về các video mới phát hành trong vài ngày gần nhất đang dẫn đầu về lượt view.
        """
        if not self.api_manager:
            return []

        try:
            api_key = self.api_manager.get_active_key() if hasattr(self.api_manager, "get_active_key") else None
            if not api_key and hasattr(self.api_manager, "keys") and self.api_manager.keys:
                api_key = self.api_manager.keys[0]

            if not api_key:
                return []

            clean_country = country_code.upper().strip()
            url = (
                f"https://www.googleapis.com/youtube/v3/videos"
                f"?part=snippet,statistics"
                f"&chart=mostPopular"
                f"&regionCode={clean_country}"
                f"&maxResults={min(50, max(max_videos, 15))}"
                f"&key={api_key}"
            )
            resp = requests.get(url, timeout=self.request_timeout)
            if resp.status_code != 200:
                logger.warning(f"YouTube mostPopular API returned status {resp.status_code}")
                return []

            data = resp.json()
            items = data.get("items", [])
            results: List[VideoSummary] = []

            for item in items:
                vid_id = item.get("id")
                snippet = item.get("snippet", {})
                stats = item.get("statistics", {})
                if not vid_id:
                    continue

                title = snippet.get("title", "Không có tiêu đề")
                channel_name = snippet.get("channelTitle", "Chưa rõ")
                channel_id = snippet.get("channelId")
                channel_url = f"https://www.youtube.com/channel/{channel_id}" if channel_id else ""
                pub_date = snippet.get("publishedAt", "")
                views = int(stats.get("viewCount", 0))

                thumbs = snippet.get("thumbnails", {})
                thumb_url = (
                    thumbs.get("maxres", {}).get("url")
                    or thumbs.get("standard", {}).get("url")
                    or thumbs.get("high", {}).get("url")
                    or thumbs.get("medium", {}).get("url")
                    or f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg"
                )

                summary = VideoSummary(
                    video_id=vid_id,
                    title=title,
                    channel_name=channel_name,
                    channel_id=channel_id,
                    channel_url=channel_url,
                    view_count=views,
                    duration=0,
                    thumbnail_url=thumb_url,
                    published_date=pub_date,
                    video_url=f"https://www.youtube.com/watch?v={vid_id}",
                    upload_date_formatted=format_relative_date(pub_date),
                )
                results.append(summary)

            # Luôn sắp xếp video có lượt view cao nhất lên đầu tiên
            results.sort(key=lambda x: x.view_count, reverse=True)
            return results[:max_videos]
        except Exception as exc:
            logger.warning(f"Failed to fetch mostPopular via API: {exc}")
            return []

    def _enrich_with_api(self, videos: List[VideoSummary]) -> List[VideoSummary]:
        """
        Làm giàu siêu dữ liệu (published_date chính xác, view_count cập nhật, thumbnail chất lượng cao)
        bằng YouTube API (videos.list) với chi phí chỉ 1 Quota cho tối đa 50 video.
        """
        if not self.api_manager or not videos:
            return videos

        api_key = self.api_manager.get_active_key() if hasattr(self.api_manager, "get_active_key") else None
        if not api_key and hasattr(self.api_manager, "keys") and self.api_manager.keys:
            api_key = self.api_manager.keys[0]

        if not api_key:
            return videos

        try:
            vid_ids = [v.video_id for v in videos if v.video_id]
            if not vid_ids:
                return videos

            chunk_ids = vid_ids[:50]
            url = (
                f"https://www.googleapis.com/youtube/v3/videos"
                f"?part=snippet,statistics"
                f"&id={','.join(chunk_ids)}"
                f"&key={api_key}"
            )
            resp = requests.get(url, timeout=self.request_timeout)
            if resp.status_code != 200:
                logger.warning(f"YouTube videos API enrichment failed with status {resp.status_code}")
                return videos

            items = resp.json().get("items", [])
            item_map = {item["id"]: item for item in items if "id" in item}

            for v in videos:
                if v.video_id in item_map:
                    it = item_map[v.video_id]
                    snippet = it.get("snippet", {})
                    stats = it.get("statistics", {})

                    pub_date = snippet.get("publishedAt", "")
                    if pub_date:
                        v.published_date = pub_date
                        v.upload_date_formatted = format_relative_date(pub_date)

                    if "viewCount" in stats:
                        try:
                            v.view_count = int(stats["viewCount"])
                        except (ValueError, TypeError):
                            pass

                    if snippet.get("channelId"):
                        v.channel_id = snippet.get("channelId")
                        v.channel_url = f"https://www.youtube.com/channel/{v.channel_id}"

                    if snippet.get("channelTitle"):
                        v.channel_name = snippet.get("channelTitle")

                    thumbs = snippet.get("thumbnails", {})
                    best_thumb = (
                        thumbs.get("maxres", {}).get("url")
                        or thumbs.get("standard", {}).get("url")
                        or thumbs.get("high", {}).get("url")
                        or thumbs.get("medium", {}).get("url")
                    )
                    if best_thumb:
                        v.thumbnail_url = best_thumb

            return videos
        except Exception as exc:
            logger.warning(f"Failed to enrich videos with YouTube API: {exc}")
            return videos

    def fetch_trending(
        self,
        country_code: str = "VN",
        max_videos: int = 20,
        query: Optional[str] = None,
    ) -> List[VideoSummary]:
        """
        Cào danh sách video Trending hoặc theo từ khóa tìm kiếm theo quốc gia.
        Ưu tiên chart=mostPopular để đảm bảo video MỚI NHẤT và VIEW CAO NHẤT.
        """
        clean_country = country_code.upper().strip()

        # 1. Nếu không tìm kiếm từ khóa ngách cụ thể, ưu tiên lấy bảng xếp hạng Live Trending thật của YouTube
        if not query and self.api_manager:
            api_videos = self.fetch_trending_api(country_code=clean_country, max_videos=max_videos)
            if api_videos:
                return api_videos

        # 2. Sử dụng yt-dlp khi tìm kiếm từ khóa ngách hoặc khi không có API key
        if query and query.strip():
            search_query = query.strip()
        else:
            search_query = COUNTRY_QUERY_MAP.get(clean_country, f"thịnh hành {clean_country}")
        yt_search_url = f"ytsearch{max_videos * 2}:{search_query}"

        opts = self._build_ydl_opts(clean_country, max_videos=max_videos * 2)
        results: List[VideoSummary] = []

        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(yt_search_url, download=False)
                if not info:
                    logger.warning(f"Không nhận được dữ liệu từ search trending cho {clean_country}")
                    return []

                entries = info.get("entries") or []
                for item in entries:
                    if not item:
                        continue

                    vid_id = item.get("id") or item.get("url", "").replace("https://www.youtube.com/watch?v=", "")
                    if not vid_id or len(vid_id) < 5:
                        continue

                    title = item.get("title") or "Không có tiêu đề"
                    channel_name = item.get("uploader") or item.get("channel") or "Chưa rõ"
                    channel_id = item.get("channel_id") or item.get("uploader_id") or None
                    channel_url = item.get("channel_url") or item.get("uploader_url") or (
                        f"https://www.youtube.com/channel/{channel_id}" if channel_id else ""
                    )

                    # Thumbnail
                    thumbnails = item.get("thumbnails") or []
                    thumb = thumbnails[-1].get("url") if thumbnails else f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg"

                    views = item.get("view_count") or 0
                    duration = item.get("duration") or 0
                    pub_date = item.get("upload_date") or ""

                    summary = VideoSummary(
                        video_id=vid_id,
                        title=title,
                        channel_name=channel_name,
                        channel_id=channel_id,
                        channel_url=channel_url,
                        view_count=int(views),
                        duration=int(duration),
                        thumbnail_url=thumb,
                        published_date=pub_date,
                        video_url=f"https://www.youtube.com/watch?v={vid_id}",
                        upload_date_formatted=format_relative_date(pub_date),
                    )
                    results.append(summary)

        except Exception as e:
            logger.error(f"Lỗi khi cào video thịnh hành {clean_country}: {e}")
            if not results:
                raise e

        # Làm giàu siêu dữ liệu (published_date chuẩn ISO, lượt view thực tế) bằng 1 Quota API
        if results:
            results = self._enrich_with_api(results)

        # Luôn sắp xếp video có lượt view cao nhất lên đầu tiên
        results.sort(key=lambda x: x.view_count, reverse=True)
        return results[:max_videos]

    def scrape_trending(self, region: str = "VN", limit: int = 20, query: Optional[str] = None) -> List[VideoSummary]:
        """Alias cho fetch_trending để tương thích API."""
        return self.fetch_trending(country_code=region, max_videos=limit, query=query)

    @staticmethod
    def extract_hot_niche_keywords(videos: List[VideoSummary], top_n: int = 15) -> List[tuple]:
        """
        Phân tích tiêu đề các video thịnh hành để bóc tách các từ khóa / ngách nổi bật nhất.
        """
        words_list = []
        for v in videos:
            cleaned = re.sub(r"[^\w\sÀ-ỹ]", " ", v.title.lower())
            tokens = cleaned.split()
            for token in tokens:
                token = token.strip()
                if len(token) >= 3 and token not in STOP_WORDS and not token.isdigit():
                    words_list.append(token)

        counter = Counter(words_list)
        return counter.most_common(top_n)
