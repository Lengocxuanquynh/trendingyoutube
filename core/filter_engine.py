"""
Filter Engine Module
Bộ lọc kênh thông minh và tính toán các chỉ số vàng cho việc thẩm định ngách YouTube:
1. Tỷ lệ View / Sub (View-to-Subscriber Ratio): Chỉ số quan trọng nhất đánh giá độ viral và đề xuất.
2. Lượt xem mỗi ngày (Views per Day): Tốc độ tăng trưởng thực tế từ khi tạo kênh.
3. Người đăng ký mỗi ngày (Subs per Day).
4. Tuổi kênh (Channel Age in Days).
5. Tự động gắn nhãn trạng thái kênh (🚀 Cực Ngon, ⭐ Tiềm Năng, ⚠️ Ngáp Ruồi, 💀 Xác Ướp).
"""

from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)


@dataclass
class FilterCriteria:
    """Bộ tiêu chí lọc kênh."""
    min_subs: Optional[int] = None
    max_subs: Optional[int] = None
    min_views: Optional[int] = None
    max_views: Optional[int] = None
    min_videos: Optional[int] = None
    max_videos: Optional[int] = None
    min_view_sub_ratio: Optional[float] = None  # Tỷ lệ View/Sub tối thiểu
    max_view_sub_ratio: Optional[float] = None
    min_views_per_day: Optional[float] = None   # Views/ngày tối thiểu
    max_views_per_day: Optional[float] = None
    min_channel_age_days: Optional[int] = None  # Tuổi kênh tối thiểu (ngày)
    max_channel_age_days: Optional[int] = None  # Tuổi kênh tối đa (ngày - săn kênh mới nổi)


@dataclass
class ChannelStats:
    """Dữ liệu thống kê và các chỉ số vàng của một kênh YouTube."""
    channel_id: str
    title: str
    custom_url: str = ""
    description: str = ""
    published_at: str = ""
    thumbnail_url: str = ""
    country: str = ""
    
    # Số liệu thô (Raw metrics)
    total_views: int = 0
    total_subs: int = 0
    total_videos: int = 0
    
    # Chỉ số vàng tính toán (Calculated Golden Metrics)
    channel_age_days: int = 1
    view_to_sub_ratio: float = 0.0
    views_per_day: float = 0.0
    subs_per_day: float = 0.0
    
    # Đánh giá & phân loại
    status_label: str = "Bình thường"
    status_color: str = "#64748b"

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["channel_name"] = self.title
        d["avatar_url"] = self.thumbnail_url
        d["total_subscribers"] = self.total_subs
        d["view_sub_ratio"] = self.view_to_sub_ratio
        return d


class FilterEngine:
    """
    Bộ máy tính toán chỉ số và lọc danh sách kênh theo điều kiện.
    """

    @staticmethod
    def calculate_metrics(raw_data: Dict[str, Any]) -> ChannelStats:
        """
        Trích xuất số liệu và tính toán các chỉ số vàng từ dữ liệu YouTube API hoặc Scraper.

        Args:
            raw_data: Dictionary chứa thông tin kênh (từ YouTube API hoặc Scraper)
        """
        # Trích xuất thông tin cơ bản
        cid = raw_data.get("id") or raw_data.get("channel_id") or ""
        snippet = raw_data.get("snippet", {})
        statistics = raw_data.get("statistics", {})

        title = snippet.get("title") or raw_data.get("title") or "Không tên"
        custom_url = snippet.get("customUrl") or raw_data.get("custom_url") or ""
        description = snippet.get("description") or raw_data.get("description") or ""
        pub_at_str = snippet.get("publishedAt") or raw_data.get("published_at") or ""
        country = snippet.get("country") or raw_data.get("country") or ""

        # Thumbnails
        thumbs = snippet.get("thumbnails", {})
        thumb_url = ""
        if isinstance(thumbs, dict) and thumbs:
            thumb_url = thumbs.get("medium", {}).get("url") or thumbs.get("default", {}).get("url") or ""
        elif isinstance(raw_data.get("thumbnails"), str):
            thumb_url = raw_data.get("thumbnails")

        # Số liệu thống kê
        try:
            total_views = int(statistics.get("viewCount") or raw_data.get("total_views") or raw_data.get("views") or 0)
        except (ValueError, TypeError):
            total_views = 0

        try:
            total_subs = int(statistics.get("subscriberCount") or raw_data.get("total_subs") or raw_data.get("subs") or 0)
        except (ValueError, TypeError):
            total_subs = 0

        try:
            total_videos = int(statistics.get("videoCount") or raw_data.get("total_videos") or raw_data.get("videos") or 0)
        except (ValueError, TypeError):
            total_videos = 0

        # 1. Tính toán tuổi kênh (Channel Age in Days)
        age_days = 1
        if pub_at_str:
            try:
                # Định dạng ISO 8601: 2021-05-12T08:30:00Z
                clean_date = pub_at_str.replace("Z", "+00:00")
                pub_date = datetime.fromisoformat(clean_date)
                now = datetime.now(timezone.utc)
                age_days = max(1, (now - pub_date).days)
            except Exception:
                age_days = 1

        # 2. Tính Tỷ lệ View / Sub (Golden Ratio)
        # Nếu kênh ẩn Sub hoặc Sub = 0: tạm thời đặt ratio bằng 0.0
        if total_subs > 0:
            view_sub_ratio = round(total_views / total_subs, 2)
        else:
            view_sub_ratio = 0.0

        # 3. Tính Lượt xem trung bình mỗi ngày (Views per Day)
        views_per_day = round(total_views / age_days, 1)

        # 4. Tính Lượt đăng ký trung bình mỗi ngày (Subs per Day)
        subs_per_day = round(total_subs / age_days, 1)

        # 5. Phân loại nhãn trạng thái kênh (Status Categorization)
        status_label, status_color = FilterEngine._evaluate_channel_status(
            total_subs=total_subs,
            total_views=total_views,
            total_videos=total_videos,
            ratio=view_sub_ratio,
            views_per_day=views_per_day,
            age_days=age_days
        )

        return ChannelStats(
            channel_id=cid,
            title=title,
            custom_url=custom_url,
            description=description,
            published_at=pub_at_str,
            thumbnail_url=thumb_url,
            country=country,
            total_views=total_views,
            total_subs=total_subs,
            total_videos=total_videos,
            channel_age_days=age_days,
            view_to_sub_ratio=view_sub_ratio,
            views_per_day=views_per_day,
            subs_per_day=subs_per_day,
            status_label=status_label,
            status_color=status_color
        )

    @staticmethod
    def _evaluate_channel_status(
        total_subs: int,
        total_views: int,
        total_videos: int,
        ratio: float,
        views_per_day: float,
        age_days: int
    ) -> tuple:
        """
        Đánh giá trạng thái kênh theo thuật toán chuẩn của YouTube Niche Pro:
        - 🚀 Cực Ngon: Kênh cắn đề xuất mạnh, View/Sub cao (> 100) và Views/ngày bùng nổ (> 1,000 views/ngày).
        - ⭐ Tiềm Năng: Kênh phát triển đều đặn, sống dai, view/sub tốt (> 30).
        - ⚠️ Ngáp Ruồi: Kênh lay lắt, View/Sub quá thấp (< 10) hoặc view lèo tèo so với tuổi kênh.
        - 💀 Xác Ướp: Kênh chết lâm sàng, hầu như không có view hoặc đóng băng.
        """
        if total_videos == 0 or (total_views < 500 and age_days > 60):
            return "💀 Kênh Xác Ướp", "#dc2626"

        if ratio >= 80.0 and views_per_day >= 800:
            return "🚀 Cực Ngon (Cắn Đề Xuất)", "#16a34a"

        if ratio >= 25.0 and views_per_day >= 200:
            return "⭐ Tiềm Năng (Tăng Đều)", "#2563eb"

        if ratio < 10.0 or (views_per_day < 50 and age_days > 90):
            return "⚠️ Cảnh Báo Ngáp Ruồi", "#d97706"

        return "✅ Bình Thường", "#64748b"

    @staticmethod
    def matches(channel: ChannelStats, criteria: FilterCriteria) -> bool:
        """Kiểm tra xem một kênh có thỏa mãn toàn bộ tiêu chí lọc hay không."""
        # Lọc theo Subscribers
        if criteria.min_subs is not None and channel.total_subs < criteria.min_subs:
            return False
        if criteria.max_subs is not None and channel.total_subs > criteria.max_subs:
            return False

        # Lọc theo Views
        if criteria.min_views is not None and channel.total_views < criteria.min_views:
            return False
        if criteria.max_views is not None and channel.total_views > criteria.max_views:
            return False

        # Lọc theo Videos
        if criteria.min_videos is not None and channel.total_videos < criteria.min_videos:
            return False
        if criteria.max_videos is not None and channel.total_videos > criteria.max_videos:
            return False

        # Lọc theo Tỷ lệ View / Sub
        if criteria.min_view_sub_ratio is not None and channel.view_to_sub_ratio < criteria.min_view_sub_ratio:
            return False
        if criteria.max_view_sub_ratio is not None and channel.view_to_sub_ratio > criteria.max_view_sub_ratio:
            return False

        # Lọc theo Views/Ngày
        if criteria.min_views_per_day is not None and channel.views_per_day < criteria.min_views_per_day:
            return False
        if criteria.max_views_per_day is not None and channel.views_per_day > criteria.max_views_per_day:
            return False

        # Lọc theo Tuổi kênh (ngày)
        if criteria.min_channel_age_days is not None and channel.channel_age_days < criteria.min_channel_age_days:
            return False
        if criteria.max_channel_age_days is not None and channel.channel_age_days > criteria.max_channel_age_days:
            return False

        return True

    @classmethod
    def filter_channels(
        cls, 
        channels: List[ChannelStats], 
        criteria: FilterCriteria
    ) -> List[ChannelStats]:
        """
        Lọc danh sách các kênh thỏa mãn điều kiện.
        """
        return [c for c in channels if cls.matches(c, criteria)]

    @staticmethod
    def sort_channels(
        channels: List[ChannelStats], 
        sort_by: str = "ratio", 
        ascending: bool = False
    ) -> List[ChannelStats]:
        """
        Sắp xếp danh sách kênh theo chỉ số mong muốn.
        sort_by có thể là: 'ratio', 'views_per_day', 'subs', 'views', 'videos', 'age'
        """
        sort_key_map = {
            "ratio": lambda x: x.view_to_sub_ratio,
            "views_per_day": lambda x: x.views_per_day,
            "subs": lambda x: x.total_subs,
            "views": lambda x: x.total_views,
            "videos": lambda x: x.total_videos,
            "age": lambda x: x.channel_age_days,
        }
        key_fn = sort_key_map.get(sort_by, lambda x: x.view_to_sub_ratio)
        return sorted(channels, key=key_fn, reverse=not ascending)
