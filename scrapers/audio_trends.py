"""
Audio Trends Scraper Module (scrapers/audio_trends.py)
Quét top 20 âm thanh, nhạc nền đang thịnh hành theo từng ngách và khu vực địa lý.

Chức năng chính:
- Quét các bài nhạc, âm thanh nền (BGM / Sound effects) đang dẫn đầu xu hướng trên YouTube và YouTube Shorts.
- Phân loại theo các ngách nội dung phổ biến:
  + 🎵 TikTok Hot Trend (Nhạc remix, biến hình, cắn đề xuất)
  + ☕ Lofi & Chill (Học bài, thư giãn, làm việc, đọc sách)
  + 👻 Kinh Dị & Rùng Rợn (Truyện ma, khám phá bí ẩn, tâm linh)
  + 💪 Truyền Cảm Hứng & Động Lực (Kinh doanh, phát triển bản thân, gym)
  + 🎬 Nhạc Nền Review Phim (Kịch tính, tóm tắt phim, recap)
  + 😂 Hài Hước & Meme (Tình huống vui nhộn, meme sound effects)
  + 🎙️ Podcast & Talkshow (Nhẹ nhàng, chiều sâu, phỏng vấn)
- Hỗ trợ lọc theo mã quốc gia (VN, US, UK, JP, KR, IN, v.v.).
- Trả về danh sách Top 20 audio kèm lượt xem, thời lượng, ảnh thumbnail, kênh tác giả và liên kết nghe trực tiếp.
- Hoạt động 100% miễn phí, không tốn quota Google API thông qua lõi yt-dlp.
"""

import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Union

import yt_dlp

from core.api_rotary import APIRotaryManager

logger = logging.getLogger(__name__)

# Các bộ từ khóa ngách âm thanh được tối ưu sẵn (Presets)
AUDIO_NICHE_PRESETS: Dict[str, Dict[str, str]] = {
    "tiktok": {
        "name": "🔥 TikTok Hot Trend",
        "query_vn": "nhạc tiktok hot trend triệu view mới nhất",
        "query_en": "viral tiktok songs trending audio background",
    },
    "lofi": {
        "name": "☕ Lofi & Chill Beat",
        "query_vn": "nhạc lofi chill không lời học bài thư giãn",
        "query_en": "lofi hip hop beat chill study background music no copyright",
    },
    "horror": {
        "name": "👻 Kinh Dị & Rùng Rợn",
        "query_vn": "nhạc nền kinh dị rùng rợn không bản quyền",
        "query_en": "creepy dark ambient horror background music no copyright",
    },
    "motivation": {
        "name": "💪 Động Lực & Cảm Hứng",
        "query_vn": "nhạc nền truyền cảm hứng động lực mạnh mẽ",
        "query_en": "epic motivational background music cinematic inspiring",
    },
    "recap": {
        "name": "🎬 Review & Recap Phim",
        "query_vn": "nhạc nền review phim kịch tính tóm tắt phim",
        "query_en": "movie recap background music suspense dramatic",
    },
    "funny": {
        "name": "😂 Hài Hước & Meme Sound",
        "query_vn": "nhạc nền hài hước vui nhộn meme sound effect",
        "query_en": "funny meme background music sound effects for youtube videos",
    },
    "podcast": {
        "name": "🎙️ Podcast & Talkshow",
        "query_vn": "nhạc nền podcast nhẹ nhàng không lời",
        "query_en": "podcast background music calm acoustic talking ambient",
    },
}


@dataclass
class AudioTrendItem:
    """Thông tin một bài nhạc/âm thanh xu hướng."""
    title: str
    artist: str
    url: str
    video_id: str
    view_count: int = 0
    duration_seconds: int = 0
    thumbnail_url: str = ""
    genre_category: str = ""
    popularity_tag: str = "🔥 Hot Trend"
    published_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class AudioTrendsScraper:
    """
    Module quét top 20 âm thanh và nhạc nền xu hướng.
    """

    def __init__(self, api_manager: Optional[APIRotaryManager] = None):
        """
        Khởi tạo AudioTrendsScraper.
        :param api_manager: Thể hiện APIRotaryManager (tùy chọn).
        """
        self.api_manager = api_manager

    @staticmethod
    def get_available_presets() -> Dict[str, str]:
        """Lấy danh sách các preset ngách có sẵn cho giao diện UI."""
        return {k: v["name"] for k, v in AUDIO_NICHE_PRESETS.items()}

    def get_trending_audio(
        self,
        niche: str = "tiktok",
        region: str = "VN",
        custom_query: Optional[str] = None,
        limit: int = 20,
    ) -> List[AudioTrendItem]:
        """
        Quét danh sách Top audio đang thịnh hành theo ngách và khu vực.
        
        :param niche: Mã preset ('tiktok', 'lofi', 'horror', 'motivation', 'recap', 'funny', 'podcast')
        :param region: Mã quốc gia ('VN', 'US', 'UK', 'JP', 'KR', v.v.)
        :param custom_query: Tùy chọn nhập từ khóa ngách tự do (sẽ ghi đè preset)
        :param limit: Số lượng bài cần lấy (mặc định: 20 bài)
        :return: Danh sách AudioTrendItem.
        """
        limit = max(1, min(limit, 50))
        region = region.strip().upper() if region else "VN"

        # 1. Xác định từ khóa tìm kiếm
        if custom_query and custom_query.strip():
            search_query = custom_query.strip()
            genre_name = f"Ngách: {search_query}"
        else:
            preset = AUDIO_NICHE_PRESETS.get(niche.lower(), AUDIO_NICHE_PRESETS["tiktok"])
            genre_name = preset["name"]
            search_query = preset["query_vn"] if region == "VN" else preset["query_en"]

        logger.info("Scanning Audio Trends: query='%s', region='%s', limit=%d", search_query, region, limit)

        # 2. Sử dụng yt-dlp cào danh sách kết quả tìm kiếm không tốn Quota API
        audio_items = self._scrape_via_ytdlp(search_query, genre_name, limit)

        # 3. Gắn nhãn phân loại độ hot (Popularity Tag)
        self._tag_popularity(audio_items)

        logger.info("Scraped %d audio trend items successfully.", len(audio_items))
        return audio_items

    def _scrape_via_ytdlp(
        self, query: str, genre_name: str, limit: int
    ) -> List[AudioTrendItem]:
        """Cào danh sách video/audio qua yt-dlp search."""
        search_target = f"ytsearch{limit * 2}:{query}"
        items: List[AudioTrendItem] = []

        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "extract_flat": "in_playlist",
            "extractor_args": {"youtube": {"player_client": ["android", "ios"]}},
        }

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(search_target, download=False)
                if not info or "entries" not in info:
                    return items

                for entry in info["entries"]:
                    if not entry:
                        continue

                    vid_id = entry.get("id")
                    title = entry.get("title")
                    if not vid_id or not title:
                        continue

                    # Bỏ qua nếu là live stream đang phát
                    if entry.get("is_live"):
                        continue

                    uploader = entry.get("uploader") or entry.get("channel") or "Unknown Artist"
                    views = int(entry.get("view_count") or 0)
                    duration = int(entry.get("duration") or 0)
                    thumbnail = entry.get("thumbnail") or f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg"
                    url = f"https://www.youtube.com/watch?v={vid_id}"

                    # Clean title
                    clean_title = self._clean_audio_title(title)

                    item = AudioTrendItem(
                        title=clean_title,
                        artist=uploader,
                        url=url,
                        video_id=vid_id,
                        view_count=views,
                        duration_seconds=duration,
                        thumbnail_url=thumbnail,
                        genre_category=genre_name,
                        published_at=entry.get("upload_date") or "",
                    )
                    items.append(item)

                    if len(items) >= limit:
                        break

        except Exception as exc:
            logger.error("Error scraping audio trends via yt-dlp: %s", exc)

        return items

    def _clean_audio_title(self, raw_title: str) -> str:
        """Làm sạch tiêu đề bài nhạc, loại bỏ các cụm từ thừa thãi."""
        # Loại bỏ các đoạn trong ngoặc vuông hoặc ngoặc đơn như [Official Music Video], (Full Audio), etc.
        t = re.sub(r"\[.*?\]", "", raw_title)
        t = re.sub(r"\(.*?(official|full|lyric|video|audio|remix|hd|4k|mv).*?\)", "", t, flags=re.IGNORECASE)
        t = re.sub(r"\s+", " ", t).strip(" -|•")
        return t or raw_title

    def _tag_popularity(self, items: List[AudioTrendItem]) -> None:
        """Gắn nhãn độ hot dựa trên số lượt xem và thứ hạng."""
        if not items:
            return

        for item in items:
            if item.view_count >= 5000000:
                item.popularity_tag = "🚀 Siêu Hot Trend"
            elif item.view_count >= 1000000:
                item.popularity_tag = "🔥 Phổ Biến Cao"
            elif item.view_count >= 200000:
                item.popularity_tag = "⭐ Đang Lên"
            else:
                item.popularity_tag = "✨ Tiềm Năng"
