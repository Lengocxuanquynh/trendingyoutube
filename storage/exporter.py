"""
Data Exporter Module
Module xuất toàn bộ kết quả lọc và phân tích đối thủ ra file .csv.
Sử dụng mã hóa chuẩn UTF-8-SIG (UTF-8 with BOM) để đảm bảo khi mở bằng Microsoft Excel 
hoặc Apple Numbers trên cả Windows và macOS không bao giờ bị lỗi font tiếng Việt.
"""

from typing import List, Optional
import csv
import os
from datetime import datetime
from pathlib import Path
import logging

from core.filter_engine import ChannelStats
from services.spy_analyzer import SpyAnalysisReport

logger = logging.getLogger(__name__)


class DataExporter:
    """
    Dịch vụ xuất dữ liệu ra file CSV tương thích 100% với Excel (Windows & Mac).
    """

    @staticmethod
    def _get_default_export_dir() -> Path:
        """Tạo và trả về thư mục xuất file mặc định."""
        export_dir = Path("exports")
        export_dir.mkdir(parents=True, exist_ok=True)
        return export_dir

    @classmethod
    def export_channels_to_csv(
        cls,
        channels: List[ChannelStats],
        file_path: Optional[str] = None,
        prefix: str = "Danh_sach_kenh_ngach"
    ) -> str:
        """
        Xuất danh sách kênh đã lọc ra file CSV.

        Args:
            channels: Danh sách ChannelStats cần xuất.
            file_path: Đường dẫn file đích (nếu None sẽ tự sinh tên file kèm timestamp).
            prefix: Tiền tố tên file tự động.

        Returns:
            Đường dẫn tuyệt đối tới file CSV đã xuất.
        """
        if not file_path:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            export_dir = cls._get_default_export_dir()
            target_path = export_dir / f"{prefix}_{timestamp}.csv"
        else:
            target_path = Path(file_path)
            target_path.parent.mkdir(parents=True, exist_ok=True)

        headers = [
            "STT",
            "Tên Kênh",
            "Trạng Thái Đánh Giá",
            "Lượt Đăng Ký (Subs)",
            "Tổng Lượt Xem (Views)",
            "Số Lượng Video",
            "Tỷ Lệ View/Sub",
            "Views/Ngày",
            "Subs/Ngày",
            "Tuổi Kênh (Ngày)",
            "Ngày Tạo Kênh",
            "Channel ID",
            "Custom URL",
            "Quốc Gia",
            "Link Kênh",
        ]

        # encoding='utf-8-sig' chèn BOM (0xEF, 0xBB, 0xBF) ở đầu file
        # Giúp Microsoft Excel trên Windows tự động nhận diện chuẩn UTF-8, không bị lỗi font tiếng Việt
        with open(target_path, mode="w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(headers)

            for idx, ch in enumerate(channels, 1):
                channel_link = f"https://www.youtube.com/channel/{ch.channel_id}" if ch.channel_id else ""
                writer.writerow([
                    idx,
                    ch.title,
                    ch.status_label,
                    ch.total_subs,
                    ch.total_views,
                    ch.total_videos,
                    ch.view_to_sub_ratio,
                    ch.views_per_day,
                    ch.subs_per_day,
                    ch.channel_age_days,
                    ch.published_at[:10] if ch.published_at else "",
                    ch.channel_id,
                    ch.custom_url,
                    ch.country,
                    channel_link
                ])

        logger.info(f"Đã xuất thành công {len(channels)} kênh ra: {target_path}")
        return str(target_path.resolve())

    @classmethod
    def export_spy_report_to_csv(
        cls,
        report: SpyAnalysisReport,
        file_path: Optional[str] = None
    ) -> str:
        """
        Xuất toàn bộ báo cáo phân tích đối thủ và lịch sử video ra file CSV.

        Args:
            report: Đối tượng SpyAnalysisReport chứa thông tin kênh và danh sách video.
            file_path: Đường dẫn file đích (tùy chọn).

        Returns:
            Đường dẫn tuyệt đối tới file CSV đã xuất.
        """
        if not file_path:
            clean_name = "".join(c for c in report.channel_name if c.isalnum() or c in (" ", "_", "-")).strip()
            clean_name = clean_name.replace(" ", "_")[:30] or "Kenh"
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            export_dir = cls._get_default_export_dir()
            target_path = export_dir / f"Spy_{clean_name}_{timestamp}.csv"
        else:
            target_path = Path(file_path)
            target_path.parent.mkdir(parents=True, exist_ok=True)

        with open(target_path, mode="w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)

            # Khối 1: Bảng tóm tắt chỉ số kênh
            writer.writerow(["=== BÁO CÁO PHÂN TÍCH ĐỐI THỦ CHUYÊN SÂU ==="])
            writer.writerow(["Tên Kênh", report.channel_name])
            writer.writerow(["Channel ID", report.channel_id])
            writer.writerow(["Trạng Thái", report.status_label])
            writer.writerow(["Lý Do Đánh Giá", report.status_reason])
            writer.writerow(["Lượt Đăng Ký (Subs)", report.total_subscribers])
            writer.writerow(["Tổng Lượt Xem", report.total_views])
            writer.writerow(["Tổng Số Video", report.total_videos])
            writer.writerow(["View Trung Bình 5 Video Gần Nhất", report.avg_recent_views_5])
            writer.writerow(["View Trung Bình Toàn Bộ Video Cào Được", report.avg_views_all])
            writer.writerow(["Tần Suất Ra Video (Ngày/Video)", report.publishing_frequency_days])
            writer.writerow(["Số Ngày Từ Video Mới Nhất Đến Nay", report.days_since_last_upload])
            writer.writerow(["Video Đạt View Cao Nhất", f"{report.top_video_title} ({report.top_video_views:,} views)"])
            writer.writerow(["Link Video Top", report.top_video_url])
            writer.writerow([])  # Dòng trống ngăn cách

            # Khối 2: Chi tiết các video gần nhất
            writer.writerow([f"=== DANH SÁCH {len(report.recent_videos)} VIDEO GẦN NHẤT ==="])
            writer.writerow([
                "STT",
                "Tiêu Đề Video",
                "Lượt Xem (Views)",
                "Ngày Đăng",
                "Thời Lượng (Giây)",
                "Link Video",
                "Thẻ Tags (Từ khóa SEO)",
            ])

            for idx, v in enumerate(report.recent_videos, 1):
                tags_str = ", ".join(v.tags) if v.tags else ""
                writer.writerow([
                    idx,
                    v.title,
                    v.view_count,
                    v.published_date_formatted,
                    v.duration_seconds,
                    v.video_url,
                    tags_str
                ])

        logger.info(f"Đã xuất báo cáo Spy kênh {report.channel_name} ra: {target_path}")
        return str(target_path.resolve())

    @classmethod
    def export_keywords_to_csv(
        cls,
        keywords: List[str],
        file_path: Optional[str] = None,
        title: str = "Tu_khoa_SEO"
    ) -> str:
        """
        Xuất danh sách từ khóa ngách / thẻ tags SEO ra file CSV.
        """
        if not file_path:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            export_dir = cls._get_default_export_dir()
            target_path = export_dir / f"{title}_{timestamp}.csv"
        else:
            target_path = Path(file_path)
            target_path.parent.mkdir(parents=True, exist_ok=True)

        with open(target_path, mode="w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["STT", "Từ Khóa Ngách", "Số Từ (Word Count)"])
            for idx, kw in enumerate(keywords, 1):
                writer.writerow([idx, kw, len(kw.split())])

        return str(target_path.resolve())
