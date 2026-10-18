"""
Spy Analyzer Service Module
Phân tích chuyên sâu kênh đối thủ (Spy Tab):
- Cào dữ liệu 15 đến 30 video mới nhất (kết hợp YouTube API Rotary siêu tiết kiệm quota và yt-dlp fallback 0 quota).
- Thống kê các chỉ số hoạt động then chốt:
  + Tần suất đăng video trung bình (Publishing Frequency).
  + Lượt xem trung bình của 5 video gần nhất (Recent View Momentum).
  + Số ngày kể từ video mới nhất (Days Since Last Upload).
  + Video đạt view cao nhất (Top Performing Video).
- Gắn nhãn tự động chuẩn xác:
  + 🚀 Cực Ngon: View đột biến > 3x Sub, đang cắn đề xuất mạnh!
  + ⚠️ Ngáp Ruồi: View lay lắt (< 5% Sub), khó scale.
  + 💀 Kênh Xác Ướp: Đóng băng > 90 ngày không đăng video hoặc sụt giảm nghiêm trọng.
  + ⭐ Tiềm Năng: Kênh hoạt động đều đặn, view ổn định.
"""

from typing import List, Dict, Any, Optional
import logging
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
import re

from core.api_rotary import APIRotaryManager
from scrapers.channel_resolver import ChannelResolver
import yt_dlp
import requests

logger = logging.getLogger(__name__)


def parse_iso8601_duration(duration_str: str) -> int:
    """Chuyển đổi chuỗi thời lượng ISO 8601 của YouTube (PT1H15M30S, PT5M20S) thành số giây."""
    if not duration_str:
        return 0
    match = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", duration_str)
    if not match:
        return 0
    days, hours, minutes, seconds = match.groups()
    total = 0
    if days:
        total += int(days) * 86400
    if hours:
        total += int(hours) * 3600
    if minutes:
        total += int(minutes) * 60
    if seconds:
        total += int(seconds)
    return total


@dataclass
class RecentVideoInfo:
    """Thông tin một video trong lịch sử gần đây của kênh."""
    video_id: str
    title: str
    view_count: int = 0
    published_at: str = ""
    published_date_formatted: str = ""
    duration_seconds: int = 0
    thumbnail_url: str = ""
    video_url: str = ""
    tags: List[str] = field(default_factory=list)
    outlier_ratio: float = 1.0

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["views"] = self.view_count
        d["thumbnail"] = self.thumbnail_url or f"https://i.ytimg.com/vi/{self.video_id}/hqdefault.jpg"
        d["outlier_ratio"] = self.outlier_ratio
        return d


@dataclass
class SpyAnalysisReport:
    """Báo cáo phân tích đối thủ chuyên sâu."""
    channel_id: str
    channel_name: str
    custom_url: str = ""
    total_subscribers: int = 0
    total_views: int = 0
    total_videos: int = 0
    channel_created_at: str = ""
    avatar_url: str = ""
    description: str = ""
    country: str = ""
    top_tags: List[Dict[str, Any]] = field(default_factory=list)
    
    # Danh sách video gần nhất
    recent_videos: List[RecentVideoInfo] = field(default_factory=list)
    
    # Chỉ số thống kê sâu (Deep Analytics)
    avg_recent_views_5: float = 0.0
    avg_views_all: float = 0.0
    publishing_frequency_days: float = 0.0  # Tần suất: trung bình bao nhiêu ngày ra 1 video
    days_since_last_upload: int = 0         # Số ngày từ video mới nhất đến nay
    top_video_title: str = ""
    top_video_views: int = 0
    top_video_url: str = ""

    # Nhãn trạng thái & khuyến nghị
    status_label: str = "Bình thường"
    status_color: str = "#64748b"
    status_reason: str = ""

    @property
    def channel_title(self) -> str:
        return self.channel_name

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["channel_title"] = self.channel_name
        data["subscribers"] = self.total_subscribers
        data["views"] = self.total_views
        data["videos_count"] = self.total_videos
        data["created_at"] = self.channel_created_at
        data["avg_views_recent"] = self.avg_recent_views_5
        data["recent_videos"] = [v.to_dict() for v in self.recent_videos]
        return data


class SpyAnalyzer:
    """
    Dịch vụ phân tích chi tiết kênh đối thủ.
    """

    def __init__(
        self,
        api_manager: Optional[APIRotaryManager] = None,
        channel_resolver: Optional[ChannelResolver] = None
    ):
        self.api_manager = api_manager
        self.resolver = channel_resolver or ChannelResolver(api_manager=api_manager)

    def analyze_channel(
        self, 
        channel_input: str, 
        max_videos: int = 30
    ) -> SpyAnalysisReport:
        """
        Bóc tách và phân tích toàn diện một kênh YouTube.

        Args:
            channel_input: Link kênh, @handle, URL video hoặc Channel ID.
            max_videos: Số lượng video gần nhất cần phân tích (15 đến 30).

        Returns:
            SpyAnalysisReport chứa toàn bộ số liệu và nhãn đánh giá.
        """
        # 1. Chuẩn hóa về Channel ID dạng UC...
        channel_id = self.resolver.resolve(channel_input)

        # 2. Thu thập dữ liệu kênh và lịch sử video
        if self.api_manager and self.api_manager.available_keys_count > 0:
            try:
                report = self._analyze_via_api(channel_id, max_videos=max_videos)
                return report
            except Exception as e:
                logger.warning(f"Lỗi khi phân tích kênh qua API: {e}. Fallback sang yt-dlp...")

        # Fallback: Phân tích bằng yt-dlp (0 Quota)
        return self._analyze_via_ytdlp(channel_id, max_videos=min(max_videos, 15))

    def _analyze_via_api(self, channel_id: str, max_videos: int = 30) -> SpyAnalysisReport:
        """Thu thập thông tin và danh sách video thông qua YouTube Data API v3."""
        # Bước 1: Lấy chi tiết kênh và uploads playlist ID
        def _get_channel_meta(client):
            return client.channels().list(
                part="snippet,statistics,contentDetails",
                id=channel_id
            ).execute()

        chan_res = self.api_manager.execute_with_retry(_get_channel_meta)
        items = chan_res.get("items", [])
        if not items:
            raise ValueError(f"Không tìm thấy kênh với ID: {channel_id}")

        ch_data = items[0]
        snippet = ch_data.get("snippet", {})
        stats = ch_data.get("statistics", {})
        content_details = ch_data.get("contentDetails", {})

        title = snippet.get("title", "")
        custom_url = snippet.get("customUrl", "")
        published_at = snippet.get("publishedAt", "")
        total_subs = int(stats.get("subscriberCount", 0))
        total_views = int(stats.get("viewCount", 0))
        total_vids = int(stats.get("videoCount", 0))

        uploads_id = content_details.get("relatedPlaylists", {}).get("uploads")
        if not uploads_id:
            # Quy tắc YouTube: Upload playlist ID = "UU" + channel_id[2:]
            uploads_id = "UU" + channel_id[2:]

        # Bước 2: Lấy danh sách video IDs từ playlist uploads
        def _get_playlist_items(client):
            return client.playlistItems().list(
                part="snippet,contentDetails",
                playlistId=uploads_id,
                maxResults=min(max_videos, 50)
            ).execute()

        pl_res = self.api_manager.execute_with_retry(_get_playlist_items)
        pl_items = pl_res.get("items", [])
        video_ids = [
            it.get("contentDetails", {}).get("videoId")
            for it in pl_items
            if it.get("contentDetails", {}).get("videoId")
        ]

        recent_videos: List[RecentVideoInfo] = []

        # Bước 3: Lấy chi tiết view, tags, duration của danh sách video
        if video_ids:
            def _get_videos_meta(client):
                return client.videos().list(
                    part="snippet,statistics,contentDetails",
                    id=",".join(video_ids)
                ).execute()

            vid_res = self.api_manager.execute_with_retry(_get_videos_meta)
            for v_item in vid_res.get("items", []):
                vid_id = v_item.get("id")
                v_snip = v_item.get("snippet", {})
                v_stat = v_item.get("statistics", {})
                v_cd = v_item.get("contentDetails", {})

                v_title = v_snip.get("title", "")
                v_pub = v_snip.get("publishedAt", "")
                v_tags = v_snip.get("tags", [])
                v_views = int(v_stat.get("viewCount", 0))
                
                # Format duration ISO 8601 (PT10M30S)
                duration_sec = parse_iso8601_duration(v_cd.get("duration", ""))

                thumb = v_snip.get("thumbnails", {}).get("high", {}).get("url") or f"https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg"

                # Format ngày đăng
                date_formatted = v_pub[:10] if len(v_pub) >= 10 else v_pub

                recent_videos.append(RecentVideoInfo(
                    video_id=vid_id,
                    title=v_title,
                    view_count=v_views,
                    published_at=v_pub,
                    published_date_formatted=date_formatted,
                    duration_seconds=duration_sec,
                    thumbnail_url=thumb,
                    video_url=f"https://www.youtube.com/watch?v={vid_id}",
                    tags=v_tags
                ))

        avatar_url = (
            snippet.get("thumbnails", {}).get("high", {}).get("url")
            or snippet.get("thumbnails", {}).get("medium", {}).get("url")
            or snippet.get("thumbnails", {}).get("default", {}).get("url")
            or ""
        )
        description = snippet.get("description", "")
        country = snippet.get("country", "")

        # Bước 4: Tính toán thống kê và gắn nhãn
        return self._compute_report(
            channel_id=channel_id,
            channel_name=title,
            custom_url=custom_url,
            total_subs=total_subs,
            total_views=total_views,
            total_videos=total_vids,
            created_at=published_at,
            recent_videos=recent_videos,
            avatar_url=avatar_url,
            description=description,
            country=country,
        )

    @staticmethod
    def _parse_subscribers_text(text: str) -> int:
        """Parse chuỗi người đăng ký tiếng Việt hoặc tiếng Anh thành số nguyên."""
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
    def _parse_number_text(text: str) -> int:
        """Parse chuỗi số có dấu chấm/phẩy thành số nguyên."""
        if not text:
            return 0
        m = re.search(r"([\d\.,]+)", text)
        if m:
            digits = re.sub(r"[^\d]", "", m.group(1))
            return int(digits) if digits else 0
        return 0

    def _scrape_channel_meta(self, channel_id: str) -> Dict[str, Any]:
        """Cào siêu tốc thông tin tổng quan của kênh (Subs, Views, Tổng Video, Ngày tạo)."""
        url = f"https://www.youtube.com/channel/{channel_id}/about"
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
        }
        res = {
            "title": "",
            "subscribers": 0,
            "views": 0,
            "videos": 0,
            "created_at": "",
            "avatar_url": "",
        }
        try:
            resp = requests.get(url, headers=headers, timeout=4)
            if resp.status_code == 200:
                html = resp.text

                # Tên kênh
                title_m = re.search(r'<meta property="og:title" content="([^"]+)"', html)
                if title_m:
                    res["title"] = title_m.group(1)

                # Avatar
                img_m = re.search(r'<meta property="og:image" content="([^"]+)"', html)
                if img_m:
                    res["avatar_url"] = img_m.group(1)

                # Subscribers
                subs_m = re.search(r'"subscriberCountText":(?:\s*"([^"]+)"|\{[^}]*"label":"([^"]+)"|\{[^}]*"simpleText":"([^"]+)")', html)
                subs_str = subs_m.group(1) or subs_m.group(2) or subs_m.group(3) if subs_m else ""
                res["subscribers"] = self._parse_subscribers_text(subs_str)

                # Views
                views_m = re.search(r'"viewCountText":(?:\s*"([^"]+)"|\{[^}]*"label":"([^"]+)"|\{[^}]*"simpleText":"([^"]+)")', html)
                views_str = views_m.group(1) or views_m.group(2) or views_m.group(3) if views_m else ""
                res["views"] = self._parse_number_text(views_str)

                # Videos count
                vid_m = re.search(r'"videoCountText":(?:\s*"([^"]+)"|\{[^}]*"text":"([^"]+)"|\{[^}]*"content":"([^"]+)")', html)
                vid_str = vid_m.group(1) or vid_m.group(2) or vid_m.group(3) if vid_m else ""
                res["videos"] = self._parse_number_text(vid_str)

                # Ngày tạo
                joined_m = re.search(r'"joinedDateText":(?:\s*"([^"]+)"|\{[^}]*"text":"([^"]+)"|\{[^}]*"content":"([^"]+)")', html)
                if joined_m:
                    res["created_at"] = joined_m.group(1) or joined_m.group(2) or joined_m.group(3) or ""
        except Exception as e:
            logger.debug(f"Lỗi khi cào metadata kênh {channel_id}: {e}")

        return res

    def _analyze_via_ytdlp(self, channel_id: str, max_videos: int = 15) -> SpyAnalysisReport:
        """Phân tích kênh bằng yt-dlp mà không tốn Quota API."""
        uploads_id = "UU" + channel_id[2:]
        playlist_url = f"https://www.youtube.com/playlist?list={uploads_id}"

        # 1. Cào metadata tổng quan của kênh trước (Subscribers, Views, Video count, Ngày tạo)
        meta = self._scrape_channel_meta(channel_id)
        channel_name = meta.get("title") or channel_id
        total_subs = meta.get("subscribers") or 0
        total_views = meta.get("views") or 0
        total_vids = meta.get("videos") or 0
        created_at = meta.get("created_at") or ""

        ydl_opts_list = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": True,
            "skip_download": True,
            "playlistend": max_videos,
        }

        video_entries = []
        with yt_dlp.YoutubeDL(ydl_opts_list) as ydl:
            info = ydl.extract_info(playlist_url, download=False)
            if info:
                uploader = info.get("uploader") or info.get("channel")
                if uploader and (not channel_name or channel_name == channel_id):
                    channel_name = uploader
                video_entries = info.get("entries") or []

        # Lấy thông tin chi tiết từng video (khoảng 6-10 video đầu tiên)
        recent_videos: List[RecentVideoInfo] = []
        ydl_opts_single = {
            "quiet": True,
            "skip_download": True,
            "no_warnings": True,
            "extractor_args": {"youtube": {"player_client": ["android", "ios"]}}
        }

        with yt_dlp.YoutubeDL(ydl_opts_single) as ydl_vid:
            for item in video_entries[:min(max_videos, 10)]:
                if not item:
                    continue
                v_id = item.get("id")
                if not v_id:
                    continue
                try:
                    v_info = ydl_vid.extract_info(f"https://www.youtube.com/watch?v={v_id}", download=False)
                    if v_info:
                        views = int(v_info.get("view_count") or 0)
                        title = v_info.get("title") or item.get("title") or ""
                        upload_date = v_info.get("upload_date") or ""
                        # Convert 20240501 -> 2024-05-01
                        formatted_d = f"{upload_date[:4]}-{upload_date[4:6]}-{upload_date[6:]}" if len(upload_date) == 8 else upload_date

                        recent_videos.append(RecentVideoInfo(
                            video_id=v_id,
                            title=title,
                            view_count=views,
                            published_at=formatted_d,
                            published_date_formatted=formatted_d,
                            duration_seconds=int(v_info.get("duration") or 0),
                            thumbnail_url=v_info.get("thumbnail") or f"https://i.ytimg.com/vi/{v_id}/hqdefault.jpg",
                            video_url=f"https://www.youtube.com/watch?v={v_id}",
                            tags=v_info.get("tags") or []
                        ))
                except Exception:
                    # Nếu lỗi 1 video thì lấy thông tin cơ bản từ entry
                    v_views = int(item.get("view_count") or item.get("views") or 0)
                    v_title = item.get("title") or ""
                    v_thumb = item.get("thumbnail") or f"https://i.ytimg.com/vi/{v_id}/hqdefault.jpg"
                    recent_videos.append(RecentVideoInfo(
                        video_id=v_id,
                        title=v_title,
                        view_count=v_views,
                        published_at=item.get("upload_date") or "",
                        published_date_formatted=item.get("upload_date") or "",
                        thumbnail_url=v_thumb,
                        video_url=f"https://www.youtube.com/watch?v={v_id}"
                    ))

        avatar_url = meta.get("avatar_url") or ""
        description = meta.get("description") or ""
        country = meta.get("country") or ""

        return self._compute_report(
            channel_id=channel_id,
            channel_name=channel_name,
            custom_url="",
            total_subs=total_subs,
            total_views=total_views,
            total_videos=total_vids or len(recent_videos),
            created_at=created_at,
            recent_videos=recent_videos,
            avatar_url=avatar_url,
            description=description,
            country=country,
        )

    def _compute_report(
        self,
        channel_id: str,
        channel_name: str,
        custom_url: str,
        total_subs: int,
        total_views: int,
        total_videos: int,
        created_at: str,
        recent_videos: List[RecentVideoInfo],
        avatar_url: str = "",
        description: str = "",
        country: str = "",
    ) -> SpyAnalysisReport:
        """Tính toán các chỉ số chuyên sâu và phân loại trạng thái kênh."""
        now = datetime.now(timezone.utc)

        # 1. Tính toán Lượt xem trung bình 5 video gần nhất
        first_5 = recent_videos[:5]
        avg_5 = sum(v.view_count for v in first_5) / max(1, len(first_5)) if first_5 else 0.0

        # 2. Tính toán Lượt xem trung bình toàn bộ video đã cào
        avg_all = sum(v.view_count for v in recent_videos) / max(1, len(recent_videos)) if recent_videos else 0.0

        # 3. Tính outlier_ratio cho từng video
        base_views = avg_all if avg_all > 0 else (avg_5 if avg_5 > 0 else 1.0)
        for v in recent_videos:
            if base_views > 0:
                v.outlier_ratio = round(v.view_count / base_views, 2)
            else:
                v.outlier_ratio = 1.0

        # 4. Thống kê top tags dùng nhiều nhất
        tag_counter: Dict[str, int] = {}
        for v in recent_videos:
            for t in (v.tags or []):
                if t and isinstance(t, str):
                    clean_t = t.strip()
                    if clean_t:
                        tag_counter[clean_t] = tag_counter.get(clean_t, 0) + 1
        sorted_tags = sorted(tag_counter.items(), key=lambda x: x[1], reverse=True)[:15]
        top_tags = [{"tag": tag, "count": count} for tag, count in sorted_tags]

        # 5. Video đạt top view cao nhất
        top_vid = max(recent_videos, key=lambda x: x.view_count, default=None)
        top_title = top_vid.title if top_vid else ""
        top_views = top_vid.view_count if top_vid else 0
        top_url = top_vid.video_url if top_vid else ""

        # 6. Số ngày kể từ video gần nhất
        days_since_last = 0
        if recent_videos and recent_videos[0].published_at:
            try:
                date_str = recent_videos[0].published_at.replace("Z", "+00:00")
                if len(date_str) == 10:  # YYYY-MM-DD
                    last_date = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                else:
                    last_date = datetime.fromisoformat(date_str)
                days_since_last = max(0, (now - last_date).days)
            except Exception:
                days_since_last = 0

        # 7. Tần suất ra video trung bình (Publishing Frequency)
        freq_days = 0.0
        if len(recent_videos) >= 2:
            parsed_dates = []
            for v in recent_videos:
                if v.published_at:
                    try:
                        clean_d = v.published_at.replace("Z", "+00:00")
                        if len(clean_d) == 10:
                            dt = datetime.strptime(clean_d, "%Y-%m-%d").replace(tzinfo=timezone.utc)
                        else:
                            dt = datetime.fromisoformat(clean_d)
                        parsed_dates.append(dt)
                    except Exception:
                        pass

            if len(parsed_dates) >= 2:
                # Sắp xếp từ mới đến cũ
                parsed_dates.sort(reverse=True)
                total_span_days = (parsed_dates[0] - parsed_dates[-1]).days
                intervals = len(parsed_dates) - 1
                freq_days = round(total_span_days / max(1, intervals), 1)

        # 8. Gắn nhãn tự động chuẩn xác
        status_label, status_color, status_reason = self._classify_status(
            total_subs=total_subs,
            avg_recent_views_5=avg_5,
            days_since_last=days_since_last,
            freq_days=freq_days,
            recent_videos_count=len(recent_videos)
        )

        return SpyAnalysisReport(
            channel_id=channel_id,
            channel_name=channel_name,
            custom_url=custom_url,
            total_subscribers=total_subs,
            total_views=total_views,
            total_videos=total_videos,
            channel_created_at=created_at,
            avatar_url=avatar_url,
            description=description,
            country=country,
            top_tags=top_tags,
            recent_videos=recent_videos,
            avg_recent_views_5=round(avg_5, 1),
            avg_views_all=round(avg_all, 1),
            publishing_frequency_days=freq_days,
            days_since_last_upload=days_since_last,
            top_video_title=top_title,
            top_video_views=top_views,
            top_video_url=top_url,
            status_label=status_label,
            status_color=status_color,
            status_reason=status_reason
        )

    @staticmethod
    def _classify_status(
        total_subs: int,
        avg_recent_views_5: float,
        days_since_last: int,
        freq_days: float,
        recent_videos_count: int
    ) -> tuple:
        """
        Quy tắc gắn nhãn đối thủ:
        - 💀 Kênh Xác Ướp: Đóng băng > 90 ngày không đăng video hoặc view sụt giảm nghiêm trọng.
        - 🚀 Cực Ngon: View đột biến > 3x Sub và kênh vẫn đang ra video đều (< 30 ngày).
        - ⚠️ Ngáp Ruồi: View lay lắt (< 5% Sub) so với lượng sub hiện có.
        - ⭐ Tiềm Năng: View ổn định, kênh hoạt động đều đặn.
        """
        if recent_videos_count == 0:
            return "💀 Kênh Xác Ướp", "#dc2626", "Kênh chưa có video nào hoặc đã xóa hết video."

        # 1. Đóng băng trên 90 ngày không ra video
        if days_since_last > 90:
            return "💀 Kênh Xác Ướp", "#dc2626", f"Đã đóng băng {days_since_last} ngày không ra video mới."

        # 2. Nếu có số liệu sub:
        if total_subs > 0:
            ratio_recent = avg_recent_views_5 / total_subs

            # View đột biến > 3 lần Sub
            if ratio_recent >= 3.0 and days_since_last <= 30:
                return (
                    "🚀 Cực Ngon (Cắn Đề Xuất)", 
                    "#16a34a", 
                    f"View 5 video gần nhất ({avg_recent_views_5:,.0f}) gấp {ratio_recent:.1f}x lượng Sub! Hút kịch bản ngay!"
                )

            # View quá thấp so với Sub (< 5% Sub với kênh > 10k sub)
            if total_subs >= 10000 and ratio_recent < 0.05:
                return (
                    "⚠️ Cảnh Báo Ngáp Ruồi", 
                    "#d97706", 
                    f"View gần đây chỉ đạt {ratio_recent*100:.1f}% lượng Sub ({avg_recent_views_5:,.0f} views). Khó mở rộng."
                )

            # Kênh tiềm năng
            if ratio_recent >= 0.2:
                return (
                    "⭐ Tiềm Năng (Tăng Đều)", 
                    "#2563eb", 
                    f"Kênh sống khỏe, view đạt {ratio_recent*100:.1f}% Sub, tần suất ra video đều đặn (~{freq_days} ngày/video)."
                )

        # Mặc định nếu không rõ Sub
        if avg_recent_views_5 > 50000:
            return "🚀 Cực Ngon", "#16a34a", f"View trung bình gần đây rất cao: {avg_recent_views_5:,.0f} views/video."

        return "✅ Bình Thường", "#64748b", f"Video mới nhất cách đây {days_since_last} ngày."
