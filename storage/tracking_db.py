"""
Tracking Database Module (storage/tracking_db.py)
Bảng theo dõi đối thủ dài hạn lưu trữ cục bộ (Local SQLite + JSON Export).

Chức năng chính:
- Lưu danh sách kênh đối thủ mục tiêu vào cơ sở dữ liệu SQLite đa nền tảng (niche_tracking.db).
- Nút bấm "Cập Nhật Hôm Nay" (update_today):
  + Tự động quét lại toàn bộ danh sách kênh theo dõi.
  + Tính toán độ lệch tăng trưởng hàng ngày:
    ΔSub = Sub_hôm nay - Sub_hôm trước
    ΔView = View_hôm nay - View_hôm trước
  + Gắn nhãn màu trực quan:
    🟢 🚀 TĂNG TRƯỞNG MẠNH (#22c55e): ΔSub > 500 hoặc ΔView > 50,000/ngày.
    🔵 ⭐ TĂNG ĐỀU (#3b82f6): ΔSub > 0 hoặc ΔView > 5,000/ngày.
    🟡 ⚠️ ĐI NGANG (#f59e0b): Tăng trưởng chậm hoặc chững lại.
    🔴 💀 SỤT GIẢM / ĐÓNG BĂNG (#ef4444): Giảm sub hoặc không có view mới.
- Lưu trữ lịch sử biến động (Snapshot time-series) phục vụ vẽ biểu đồ tăng trưởng.
- Hỗ trợ xuất dữ liệu ra file niche_tracking.json và file CSV chuẩn UTF-8 BOM.
"""

import json
import logging
import sqlite3
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from core.api_rotary import APIRotaryManager
from scrapers.channel_resolver import ChannelResolver
import yt_dlp

logger = logging.getLogger(__name__)


@dataclass
class ChannelSnapshot:
    """Ảnh chụp số liệu kênh tại một thời điểm."""
    channel_id: str
    snapshot_date: str  # YYYY-MM-DD
    subscribers: int = 0
    views: int = 0
    videos_count: int = 0
    delta_sub: int = 0
    delta_view: int = 0
    recorded_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class TrackedChannel:
    """Kênh YouTube trong danh sách theo dõi."""
    channel_id: str
    channel_name: str
    custom_url: str = ""
    avatar_url: str = ""
    niche_tag: str = ""
    notes: str = ""
    created_at: str = ""
    updated_at: str = ""

    # Số liệu hiện tại
    current_subscribers: int = 0
    current_views: int = 0
    current_videos: int = 0

    # Biến động hôm nay (Delta)
    delta_sub_today: int = 0
    delta_view_today: int = 0

    # Trạng thái cảnh báo & màu sắc
    growth_status: str = "Chưa có dữ liệu"
    status_color: str = "#64748b"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class TrackingDatabase:
    """
    Quản lý cơ sở dữ liệu theo dõi đối thủ bằng SQLite local.
    Tự động khởi tạo bảng và hỗ trợ tính toán delta theo dõi dài hạn.
    """

    DEFAULT_DB_PATH = Path("niche_tracking.db")

    def __init__(
        self,
        db_path: Optional[Union[str, Path]] = None,
        api_manager: Optional[APIRotaryManager] = None,
        resolver: Optional[ChannelResolver] = None,
    ):
        """
        Khởi tạo TrackingDatabase.
        :param db_path: Đường dẫn file SQLite database.
        :param api_manager: APIRotaryManager (tùy chọn) để gọi YouTube API.
        :param resolver: ChannelResolver để phân giải link kênh.
        """
        self.db_path = Path(db_path) if db_path else self.DEFAULT_DB_PATH
        self.api_manager = api_manager
        self.resolver = resolver or ChannelResolver(api_manager=api_manager)
        
        # Tạo thư mục cha nếu cần
        if self.db_path.parent.as_posix() != "":
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self._init_tables()

    def _get_connection(self) -> sqlite3.Connection:
        """Tạo kết nối SQLite an toàn với Row factory."""
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_tables(self) -> None:
        """Khởi tạo cấu trúc các bảng nếu chưa tồn tại."""
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Bảng danh sách kênh theo dõi
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS tracked_channels (
                channel_id TEXT PRIMARY KEY,
                channel_name TEXT NOT NULL,
                custom_url TEXT,
                avatar_url TEXT,
                niche_tag TEXT,
                notes TEXT,
                created_at TEXT,
                updated_at TEXT,
                current_subscribers INTEGER DEFAULT 0,
                current_views INTEGER DEFAULT 0,
                current_videos INTEGER DEFAULT 0,
                delta_sub_today INTEGER DEFAULT 0,
                delta_view_today INTEGER DEFAULT 0,
                growth_status TEXT DEFAULT 'Chưa có dữ liệu',
                status_color TEXT DEFAULT '#64748b'
            );
            """)

            # Bảng lịch sử số liệu từng ngày (Snapshots)
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS channel_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channel_id TEXT NOT NULL,
                snapshot_date TEXT NOT NULL,
                subscribers INTEGER DEFAULT 0,
                views INTEGER DEFAULT 0,
                videos_count INTEGER DEFAULT 0,
                delta_sub INTEGER DEFAULT 0,
                delta_view INTEGER DEFAULT 0,
                recorded_at TEXT,
                UNIQUE(channel_id, snapshot_date),
                FOREIGN KEY (channel_id) REFERENCES tracked_channels (channel_id) ON DELETE CASCADE
            );
            """)

            # Tạo index tối ưu truy vấn
            cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_snapshots_channel_date 
            ON channel_snapshots (channel_id, snapshot_date);
            """)

            conn.commit()

    # -------------------------------------------------------------------------
    # Channel Management (Thêm / Xóa / Lấy Kênh)
    # -------------------------------------------------------------------------

    def add_channel(
        self,
        channel_input: str,
        niche_tag: str = "",
        notes: str = "",
        fetch_initial_stats: bool = True,
    ) -> Optional[TrackedChannel]:
        """
        Thêm một kênh mới vào danh sách theo dõi đối thủ.
        Tự động phân giải link/handle về Channel ID chuẩn và cào số liệu ban đầu.
        
        :param channel_input: Link kênh (@handle, /channel/UC...), hoặc Channel ID.
        :param niche_tag: Gắn thẻ chủ đề ngách (ví dụ: "Truyện ma", "Lofi", "Review phim").
        :param notes: Ghi chú cá nhân về đối thủ.
        :param fetch_initial_stats: Có cào số liệu thống kê ban đầu ngay lập tức không.
        :return: TrackedChannel hoặc None nếu thất bại.
        """
        # 1. Phân giải Channel ID
        channel_id = self.resolver.resolve(channel_input)
        if not channel_id:
            logger.error("Không thể phân giải Channel ID từ: %s", channel_input)
            return None

        # Kiểm tra nếu kênh đã tồn tại trong DB
        existing = self.get_channel(channel_id)
        if existing:
            logger.info("Kênh %s đã tồn tại trong danh sách theo dõi.", channel_id)
            if niche_tag or notes:
                self.update_channel_metadata(channel_id, niche_tag=niche_tag, notes=notes)
            return self.get_channel(channel_id)

        # 2. Lấy số liệu ban đầu
        name = "Đang tải tên..."
        subs = 0
        views = 0
        vids = 0
        avatar = ""
        custom_url = ""

        if fetch_initial_stats:
            stats = self._fetch_live_stats(channel_id)
            if stats:
                name = stats.get("channel_name", name)
                subs = stats.get("subscribers", 0)
                views = stats.get("views", 0)
                vids = stats.get("videos_count", 0)
                avatar = stats.get("avatar_url", "")
                custom_url = stats.get("custom_url", "")

        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        today_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        # 3. Lưu vào Database
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT INTO tracked_channels (
                channel_id, channel_name, custom_url, avatar_url,
                niche_tag, notes, created_at, updated_at,
                current_subscribers, current_views, current_videos,
                delta_sub_today, delta_view_today,
                growth_status, status_color
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 'Mới Thêm', '#3b82f6')
            """, (
                channel_id, name, custom_url, avatar,
                niche_tag, notes, now_utc, now_utc,
                subs, views, vids,
            ))

            # Lưu snapshot đầu tiên
            cursor.execute("""
            INSERT OR REPLACE INTO channel_snapshots (
                channel_id, snapshot_date, subscribers, views, videos_count,
                delta_sub, delta_view, recorded_at
            ) VALUES (?, ?, ?, ?, ?, 0, 0, ?)
            """, (channel_id, today_date, subs, views, vids, now_utc))

            conn.commit()

        logger.info("Added channel '%s' (%s) to tracking database.", name, channel_id)
        return self.get_channel(channel_id)

    def remove_channel(self, channel_id: str) -> bool:
        """Xóa một kênh khỏi danh sách theo dõi."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM channel_snapshots WHERE channel_id = ?", (channel_id,))
            cursor.execute("DELETE FROM tracked_channels WHERE channel_id = ?", (channel_id,))
            conn.commit()
            deleted = cursor.rowcount > 0
            if deleted:
                logger.info("Deleted channel %s from tracking database.", channel_id)
            return deleted

    def update_channel_metadata(
        self,
        channel_id: str,
        niche_tag: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> bool:
        """Cập nhật ghi chú hoặc thẻ ngách của kênh."""
        updates = []
        params = []
        if niche_tag is not None:
            updates.append("niche_tag = ?")
            params.append(niche_tag)
        if notes is not None:
            updates.append("notes = ?")
            params.append(notes)

        if not updates:
            return False

        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        updates.append("updated_at = ?")
        params.append(now_utc)
        params.append(channel_id)

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f"UPDATE tracked_channels SET {', '.join(updates)} WHERE channel_id = ?", params)
            conn.commit()
            return cursor.rowcount > 0

    def get_channel(self, channel_id: str) -> Optional[TrackedChannel]:
        """Lấy thông tin chi tiết một kênh theo dõi."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM tracked_channels WHERE channel_id = ?", (channel_id,))
            row = cursor.fetchone()
            if row:
                return TrackedChannel(**dict(row))
        return None

    def get_all_channels(self, order_by: str = "delta_sub_today DESC") -> List[TrackedChannel]:
        """Lấy toàn bộ danh sách kênh theo dõi, có sắp xếp."""
        valid_orders = [
            "delta_sub_today DESC", "delta_sub_today ASC",
            "delta_view_today DESC", "delta_view_today ASC",
            "current_subscribers DESC", "current_views DESC",
            "channel_name ASC", "updated_at DESC"
        ]
        sort_clause = order_by if order_by in valid_orders else "delta_sub_today DESC"

        channels = []
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f"SELECT * FROM tracked_channels ORDER BY {sort_clause}")
            for row in cursor.fetchall():
                channels.append(TrackedChannel(**dict(row)))
        return channels

    # -------------------------------------------------------------------------
    # Update Today & Delta Computation (Nghiệp Vụ Cốt Lõi)
    # -------------------------------------------------------------------------

    def update_today(
        self,
        progress_callback: Optional[Callable[[int, int, str], None]] = None,
    ) -> Dict[str, Any]:
        """
        Nút bấm 'Cập Nhật Hôm Nay':
        Quét lại toàn bộ danh sách kênh, so sánh với snapshot gần nhất trước đó
        để tính toán:
        ΔSub = Sub_hôm nay - Sub_hôm trước
        ΔView = View_hôm nay - View_hôm trước
        và cập nhật trạng thái màu sắc.
        
        :param progress_callback: Hàm callback(current_idx, total_count, channel_name)
        :return: Dict tổng kết số kênh đã cập nhật.
        """
        channels = self.get_all_channels()
        total = len(channels)
        if total == 0:
            return {"total_channels": 0, "updated": 0, "failed": 0}

        today_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

        updated_count = 0
        failed_count = 0

        for idx, ch in enumerate(channels, 1):
            if progress_callback:
                progress_callback(idx, total, ch.channel_name)

            stats = self._fetch_live_stats(ch.channel_id)
            if not stats:
                failed_count += 1
                continue

            new_subs = stats.get("subscribers", ch.current_subscribers)
            new_views = stats.get("views", ch.current_views)
            new_vids = stats.get("videos_count", ch.current_videos)
            new_name = stats.get("channel_name", ch.channel_name)
            avatar = stats.get("avatar_url", ch.avatar_url)

            # Lấy snapshot trước đó gần nhất (không tính hôm nay nếu đã có)
            prev_snapshot = self._get_latest_previous_snapshot(ch.channel_id, before_date=today_date)

            if prev_snapshot:
                delta_sub = new_subs - prev_snapshot.subscribers
                delta_view = new_views - prev_snapshot.views
            else:
                # Nếu chưa có ngày trước, delta bằng 0 hoặc so sánh với ngày đầu tiên
                delta_sub = new_subs - ch.current_subscribers
                delta_view = new_views - ch.current_views

            # Phân loại trạng thái và màu sắc cảnh báo
            status_text, status_color = self._determine_growth_status(delta_sub, delta_view)

            # Cập nhật DB
            with self._get_connection() as conn:
                cursor = conn.cursor()

                # Cập nhật tracked_channels
                cursor.execute("""
                UPDATE tracked_channels SET
                    channel_name = ?,
                    avatar_url = ?,
                    current_subscribers = ?,
                    current_views = ?,
                    current_videos = ?,
                    delta_sub_today = ?,
                    delta_view_today = ?,
                    growth_status = ?,
                    status_color = ?,
                    updated_at = ?
                WHERE channel_id = ?
                """, (
                    new_name, avatar, new_subs, new_views, new_vids,
                    delta_sub, delta_view, status_text, status_color,
                    now_utc, ch.channel_id
                ))

                # Ghi đè hoặc thêm snapshot hôm nay
                cursor.execute("""
                INSERT INTO channel_snapshots (
                    channel_id, snapshot_date, subscribers, views, videos_count,
                    delta_sub, delta_view, recorded_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(channel_id, snapshot_date) DO UPDATE SET
                    subscribers = excluded.subscribers,
                    views = excluded.views,
                    videos_count = excluded.videos_count,
                    delta_sub = excluded.delta_sub,
                    delta_view = excluded.delta_view,
                    recorded_at = excluded.recorded_at
                """, (
                    ch.channel_id, today_date, new_subs, new_views, new_vids,
                    delta_sub, delta_view, now_utc
                ))

                conn.commit()

            updated_count += 1

        logger.info("Finished update_today: %d updated, %d failed out of %d.", updated_count, failed_count, total)
        return {
            "total_channels": total,
            "updated": updated_count,
            "failed": failed_count,
            "updated_at": now_utc,
        }

    def _get_latest_previous_snapshot(
        self, channel_id: str, before_date: str
    ) -> Optional[ChannelSnapshot]:
        """Lấy snapshot gần nhất trước ngày chỉ định để tính delta."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT * FROM channel_snapshots 
            WHERE channel_id = ? AND snapshot_date < ?
            ORDER BY snapshot_date DESC LIMIT 1
            """, (channel_id, before_date))
            row = cursor.fetchone()
            if row:
                return ChannelSnapshot(
                    channel_id=row["channel_id"],
                    snapshot_date=row["snapshot_date"],
                    subscribers=row["subscribers"],
                    views=row["views"],
                    videos_count=row["videos_count"],
                    delta_sub=row["delta_sub"],
                    delta_view=row["delta_view"],
                    recorded_at=row["recorded_at"],
                )
        return None

    def get_channel_history(self, channel_id: str, limit_days: int = 30) -> List[ChannelSnapshot]:
        """Lấy chuỗi lịch sử snapshot của một kênh để vẽ biểu đồ tăng trưởng."""
        snapshots = []
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT * FROM channel_snapshots 
            WHERE channel_id = ? 
            ORDER BY snapshot_date ASC 
            LIMIT ?
            """, (channel_id, limit_days))
            for row in cursor.fetchall():
                snapshots.append(ChannelSnapshot(
                    channel_id=row["channel_id"],
                    snapshot_date=row["snapshot_date"],
                    subscribers=row["subscribers"],
                    views=row["views"],
                    videos_count=row["videos_count"],
                    delta_sub=row["delta_sub"],
                    delta_view=row["delta_view"],
                    recorded_at=row["recorded_at"],
                ))
        return snapshots

    @staticmethod
    def _determine_growth_status(delta_sub: int, delta_view: int) -> Tuple[str, str]:
        """
        Xác định nhãn trạng thái và mã màu cảnh báo tăng trưởng:
        🟢 🚀 TĂNG TRƯỞNG MẠNH: ΔSub >= 500 hoặc ΔView >= 50,000/ngày
        🔵 ⭐ TĂNG ĐỀU: ΔSub > 0 hoặc ΔView >= 5,000/ngày
        🟡 ⚠️ ĐI NGANG: ΔSub == 0 và ΔView < 5,000/ngày
        🔴 💀 SỤT GIẢM / ĐÓNG BĂNG: ΔSub < 0 hoặc ΔView <= 0
        """
        if delta_sub >= 500 or delta_view >= 50000:
            return "🚀 TĂNG TRƯỞNG MẠNH", "#22c55e"
        elif delta_sub > 0 or delta_view >= 5000:
            return "⭐ TĂNG ĐỀU", "#3b82f6"
        elif delta_sub < 0:
            return "💀 GIẢM SUB", "#ef4444"
        elif delta_view <= 0 and delta_sub == 0:
            return "💀 ĐÓNG BĂNG", "#ef4444"
        else:
            return "⚠️ ĐI NGANG", "#f59e0b"

    # -------------------------------------------------------------------------
    # Live Data Fetching Engine (API Rotary + yt-dlp 0 Quota)
    # -------------------------------------------------------------------------

    def _fetch_live_stats(self, channel_id: str) -> Optional[Dict[str, Any]]:
        """Lấy số liệu thống kê mới nhất của kênh qua API Rotary hoặc yt-dlp."""
        # 1. Thử lấy qua YouTube Data API v3 (nếu có API Manager)
        if self.api_manager:
            try:
                youtube = self.api_manager.get_client()
                resp = youtube.channels().list(
                    part="snippet,statistics",
                    id=channel_id,
                ).execute()

                items = resp.get("items", [])
                if items:
                    item = items[0]
                    snippet = item.get("snippet", {})
                    stats = item.get("statistics", {})
                    thumbnails = snippet.get("thumbnails", {})
                    avatar = thumbnails.get("default", {}).get("url", "")

                    return {
                        "channel_name": snippet.get("title", ""),
                        "custom_url": snippet.get("customUrl", ""),
                        "avatar_url": avatar,
                        "subscribers": int(stats.get("subscriberCount") or 0),
                        "views": int(stats.get("viewCount") or 0),
                        "videos_count": int(stats.get("videoCount") or 0),
                    }
            except Exception as e:
                logger.warning("YouTube API rotary fetch failed for %s, falling back to yt-dlp: %s", channel_id, e)

        # 2. Fallback sang yt-dlp (0 Quota)
        url = f"https://www.youtube.com/channel/{channel_id}"
        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "extract_flat": True,
            "extractor_args": {"youtube": {"player_client": ["android", "ios"]}},
        }
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                if info:
                    return {
                        "channel_name": info.get("uploader") or info.get("channel") or "",
                        "custom_url": info.get("uploader_url") or "",
                        "avatar_url": info.get("thumbnail") or "",
                        "subscribers": int(info.get("channel_follower_count") or 0),
                        "views": int(info.get("view_count") or 0),
                        "videos_count": int(info.get("playlist_count") or 0),
                    }
        except Exception as exc:
            logger.error("yt-dlp live stats fetch failed for %s: %s", channel_id, exc)

        return None

    # -------------------------------------------------------------------------
    # Xuất Dữ Liệu (JSON & CSV)
    # -------------------------------------------------------------------------

    def export_to_json(self, output_path: Optional[Union[str, Path]] = None) -> Path:
        """Xuất toàn bộ danh sách kênh theo dõi và snapshots ra file JSON."""
        path = Path(output_path) if output_path else Path("niche_tracking.json")
        channels = self.get_all_channels()

        export_data = []
        for ch in channels:
            d = ch.to_dict()
            d["snapshots"] = [s.to_dict() for s in self.get_channel_history(ch.channel_id, limit_days=30)]
            export_data.append(d)

        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)

        logger.info("Exported tracking data to JSON: %s", path)
        return path

    def export_to_csv(self, output_path: Optional[Union[str, Path]] = None) -> Path:
        """Xuất bảng theo dõi đối thủ ra file CSV chuẩn UTF-8 BOM hiển thị tiếng Việt trên Excel."""
        import csv

        path = Path(output_path) if output_path else Path("niche_tracking.csv")
        channels = self.get_all_channels()

        path.parent.mkdir(parents=True, exist_ok=True)
        # Sử dụng utf-8-sig để Excel trên Windows hiển thị đúng font tiếng Việt
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            # Tiêu đề cột
            writer.writerow([
                "Tên Kênh", "Channel ID", "Chủ Đề (Niche)", "Subscribers", "Tổng Views",
                "Số Video", "Δ Sub Hôm Nay", "Δ View Hôm Nay", "Trạng Thái", "Ghi Chú", "Cập Nhật Lúc"
            ])

            for ch in channels:
                writer.writerow([
                    ch.channel_name,
                    ch.channel_id,
                    ch.niche_tag,
                    ch.current_subscribers,
                    ch.current_views,
                    ch.current_videos,
                    ch.delta_sub_today,
                    ch.delta_view_today,
                    ch.growth_status,
                    ch.notes,
                    ch.updated_at,
                ])

        logger.info("Exported tracking data to CSV: %s", path)
        return path
