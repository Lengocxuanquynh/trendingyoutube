"""
Channel Resolver Module
Bóc tách và phân giải mọi định dạng đường dẫn YouTube về Channel ID chuẩn (dạng UC...).
Ưu tiên cào Web & oEmbed (0 Quota API, không dính 429 rate-limit) và fallback sang YouTube Data API khi cần thiết.
"""

import re
import logging
from typing import Optional, Dict
from urllib.parse import urlparse, parse_qs, quote
import requests
from bs4 import BeautifulSoup

from core.api_rotary import APIRotaryManager

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9,vi;q=0.8",
}


class ChannelResolutionError(Exception):
    """Không thể phân giải input thành Channel ID hợp lệ."""
    pass


class ChannelResolver:
    """
    Bộ phân giải đa năng nhận diện mọi liên kết hoặc handle YouTube về Channel ID chuẩn.
    Có tích hợp bộ nhớ đệm (In-memory Cache) để tối ưu tốc độ.
    """

    def __init__(self, api_manager: Optional[APIRotaryManager] = None):
        self.api_manager = api_manager
        self._cache: Dict[str, str] = {}

    @staticmethod
    def is_canonical_channel_id(val: str) -> bool:
        """Kiểm tra xem chuỗi có phải là Channel ID chuẩn (UC + 22 ký tự)."""
        return bool(re.match(r"^UC[\w-]{22}$", val.strip()))

    @classmethod
    def clean_input(cls, input_str: str) -> str:
        """Làm sạch chuỗi nhập vào."""
        s = input_str.strip()
        return s.strip("<>\"' \t\n\r")

    def resolve(self, input_str: str) -> str:
        """
        Phân giải input thành Channel ID chuẩn (UC...).

        Args:
            input_str: Bất kỳ định dạng nào (Link kênh, @handle, Link video, shorts, tên kênh).

        Returns:
            Channel ID dạng UC...
        """
        target = self.clean_input(input_str)
        if not target:
            raise ChannelResolutionError("Chuỗi đầu vào rỗng!")

        # 0. Kiểm tra cache
        if target in self._cache:
            return self._cache[target]

        # 1. Trường hợp là Channel ID chuẩn luôn
        if self.is_canonical_channel_id(target):
            self._cache[target] = target
            return target

        # 2. Bóc tách từ URL trực tiếp
        if "youtube.com" in target or "youtu.be" in target or target.startswith("http"):
            channel_id = self._resolve_from_url(target)
            if channel_id:
                self._cache[target] = channel_id
                return channel_id

        # 2.5. Trường hợp là Video ID đơn thuần (11 ký tự, vd: Gw3RqumY4D8, h8VE9_aHd94...)
        if re.match(r"^[\w-]{11}$", target):
            if self.api_manager and self.api_manager.available_keys_count > 0:
                channel_id = self._resolve_video_via_api(target)
                if channel_id:
                    self._cache[target] = channel_id
                    return channel_id
            channel_id = self._resolve_via_oembed(f"https://www.youtube.com/watch?v={target}")
            if channel_id:
                self._cache[target] = channel_id
                return channel_id
            channel_id = self._resolve_video_via_web(target)
            if channel_id:
                self._cache[target] = channel_id
                return channel_id

        # 3. Trường hợp là Handle (@name hoặc name)
        if target.startswith("@") or re.match(r"^[\w.-]{3,30}$", target):
            handle = target if target.startswith("@") else f"@{target}"
            channel_id = self._resolve_handle_via_web(handle)
            if channel_id:
                self._cache[target] = channel_id
                return channel_id
            if self.api_manager and self.api_manager.available_keys_count > 0:
                channel_id = self._resolve_handle_via_api(handle)
                if channel_id:
                    self._cache[target] = channel_id
                    return channel_id

        # 4. Trường hợp tìm kiếm bằng tên kênh qua API
        if self.api_manager and self.api_manager.available_keys_count > 0:
            channel_id = self._search_channel_via_api(target)
            if channel_id:
                self._cache[target] = channel_id
                return channel_id

        raise ChannelResolutionError(
            f"Không thể nhận diện Channel ID từ: '{input_str}'. "
            "Vui lòng kiểm tra lại đường dẫn hoặc nhập Channel ID chuẩn (bắt đầu bằng UC...)."
        )

    def _resolve_from_url(self, url: str) -> Optional[str]:
        """Bóc tách Channel ID từ các dạng URL YouTube khác nhau."""
        if not url.startswith("http://") and not url.startswith("https://"):
            url = f"https://{url}"

        # 1. Nếu URL đã chứa sẵn /channel/UC...
        match_chan = re.search(r"channel/(UC[\w-]{22})", url)
        if match_chan:
            return match_chan.group(1)

        parsed = urlparse(url)
        path = parsed.path.strip("/")

        # 2. Dạng /@handle
        match_handle = re.search(r"@([\w.-]+)", url)
        if match_handle:
            handle = f"@{match_handle.group(1)}"
            cid = self._resolve_handle_via_web(handle)
            if cid:
                return cid

        # 3. Video Watch URL (watch?v=VIDEO_ID) hoặc Short URL (youtu.be/VIDEO_ID) hoặc /shorts/VIDEO_ID
        is_video = (
            "youtu.be" in parsed.netloc
            or "watch" in path
            or "shorts" in path
        )

        if is_video:
            # Thử phương thức oEmbed trước (siêu nhanh, không bao giờ bị 429)
            cid = self._resolve_via_oembed(url)
            if cid:
                return cid

            # Fallback sang bóc tách video ID trực tiếp
            video_id = None
            if "youtu.be" in parsed.netloc:
                video_id = path.split("/")[0] if path else None
            elif "watch" in path:
                qs = parse_qs(parsed.query)
                video_id = qs.get("v", [None])[0]
            elif "shorts" in path:
                parts = path.split("/")
                if "shorts" in parts:
                    idx = parts.index("shorts")
                    if idx + 1 < len(parts):
                        video_id = parts[idx + 1]

            if video_id:
                cid = self._resolve_video_via_web(video_id)
                if cid:
                    return cid
                if self.api_manager and self.api_manager.available_keys_count > 0:
                    cid = self._resolve_video_via_api(video_id)
                    if cid:
                        return cid

        # 4. Thử cào trực tiếp trang URL (với follow redirects)
        cid = self._extract_channel_id_from_page(url)
        if cid:
            return cid

        return None

    def _resolve_via_oembed(self, video_url: str) -> Optional[str]:
        """Sử dụng YouTube oEmbed API để lấy tác giả video mà không bị chặn rate-limit."""
        try:
            oembed_endpoint = f"https://www.youtube.com/oembed?url={quote(video_url)}&format=json"
            resp = requests.get(oembed_endpoint, timeout=6)
            if resp.status_code == 200:
                data = resp.json()
                author_url = data.get("author_url", "")
                if author_url:
                    # author_url thường có dạng: https://www.youtube.com/@handle hoặc https://www.youtube.com/channel/UC...
                    m = re.search(r"channel/(UC[\w-]{22})", author_url)
                    if m:
                        return m.group(1)
                    m_h = re.search(r"@([\w.-]+)", author_url)
                    if m_h:
                        return self._resolve_handle_via_web(f"@{m_h.group(1)}")
        except Exception as e:
            logger.debug(f"oEmbed fallback error for {video_url}: {e}")
        return None

    def _resolve_handle_via_web(self, handle: str) -> Optional[str]:
        """Cào trang handle https://www.youtube.com/@handle để trích xuất Channel ID."""
        if handle in self._cache:
            return self._cache[handle]
        url = f"https://www.youtube.com/{handle}"
        cid = self._extract_channel_id_from_page(url)
        if cid:
            self._cache[handle] = cid
        return cid

    def _resolve_video_via_web(self, video_id: str) -> Optional[str]:
        """Cào trang video https://www.youtube.com/watch?v=ID để lấy Channel ID của uploader."""
        url = f"https://www.youtube.com/watch?v={video_id}"
        return self._extract_channel_id_from_page(url)

    def _extract_channel_id_from_page(self, url: str) -> Optional[str]:
        """Gửi request tải HTML và trích xuất Channel ID qua các thẻ meta hoặc json script."""
        try:
            resp = requests.get(url, headers=HEADERS, timeout=10, allow_redirects=True)
            if resp.status_code != 200:
                return None

            # Kiểm tra xem URL sau redirect có chứa /channel/UC...
            m_final = re.search(r"channel/(UC[\w-]{22})", resp.url)
            if m_final:
                return m_final.group(1)

            html = resp.text

            # 1. Thẻ meta itemprop="channelId"
            soup = BeautifulSoup(html, "html.parser")
            meta_cid = soup.find("meta", {"itemprop": "channelId"})
            if meta_cid and meta_cid.get("content"):
                val = meta_cid["content"]
                if self.is_canonical_channel_id(val):
                    return val

            # 2. Thẻ meta property="og:url" hoặc link rel="canonical"
            for tag in soup.find_all(["meta", "link"]):
                content = tag.get("content") or tag.get("href") or ""
                m = re.search(r"channel/(UC[\w-]{22})", content)
                if m:
                    return m.group(1)

            # 3. Quét biểu thức chính quy trong raw HTML / JSON config
            patterns = [
                r'"channelId"\s*:\s*"(UC[\w-]{22})"',
                r'"externalId"\s*:\s*"(UC[\w-]{22})"',
                r'"externalChannelId"\s*:\s*"(UC[\w-]{22})"',
                r'"browseId"\s*:\s*"(UC[\w-]{22})"',
                r'/channel/(UC[\w-]{22})',
            ]
            for pat in patterns:
                m = re.search(pat, html)
                if m:
                    return m.group(1)

        except Exception as e:
            logger.debug(f"Lỗi khi cào web để resolve URL {url}: {e}")

        return None

    def _resolve_handle_via_api(self, handle: str) -> Optional[str]:
        """Dùng YouTube API v3 để tra cứu handle."""
        if not self.api_manager:
            return None
        clean_h = handle.lstrip("@")
        try:
            def _call(client):
                return client.channels().list(
                    part="id",
                    forHandle=clean_h
                ).execute()

            res = self.api_manager.execute_with_retry(_call)
            items = res.get("items", [])
            if items:
                return items[0].get("id")
        except Exception as e:
            logger.warning(f"Lỗi khi resolve handle qua API: {e}")
        return None

    def _resolve_video_via_api(self, video_id: str) -> Optional[str]:
        """Dùng YouTube API v3 để lấy channelId từ video."""
        if not self.api_manager:
            return None
        try:
            def _call(client):
                return client.videos().list(
                    part="snippet",
                    id=video_id
                ).execute()

            res = self.api_manager.execute_with_retry(_call)
            items = res.get("items", [])
            if items:
                return items[0].get("snippet", {}).get("channelId")
        except Exception as e:
            logger.warning(f"Lỗi khi resolve video qua API: {e}")
        return None

    def _search_channel_via_api(self, query: str) -> Optional[str]:
        """Tìm kiếm kênh theo tên/từ khóa bằng YouTube API."""
        if not self.api_manager:
            return None
        try:
            def _call(client):
                return client.search().list(
                    part="id",
                    q=query,
                    type="channel",
                    maxResults=1
                ).execute()

            res = self.api_manager.execute_with_retry(_call)
            items = res.get("items", [])
            if items:
                return items[0].get("id", {}).get("channelId")
        except Exception as e:
            logger.warning(f"Lỗi khi search kênh qua API: {e}")
        return None
