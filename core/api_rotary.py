"""
YouTube API Rotary Manager
Module quản lý và tự động xoay tua danh sách YouTube Data API v3 keys khi hết Quota.
Đảm bảo tiến trình quét không bị ngắt quãng khi gặp lỗi 403 (quotaExceeded / rateLimitExceeded).
"""

from typing import List, Optional, Callable, Any, Dict
import logging
from dataclasses import dataclass, field
from googleapiclient.discovery import build, Resource
from googleapiclient.errors import HttpError

logger = logging.getLogger(__name__)


class AllKeysExhaustedError(Exception):
    """Ngoại lệ ném ra khi toàn bộ API Keys trong danh sách đều đã hết Quota hoặc hỏng."""
    pass


class InvalidAPIKeyError(Exception):
    """Ngoại lệ khi API key không hợp lệ."""
    pass


@dataclass
class KeyStatus:
    key: str
    is_exhausted: bool = False
    is_invalid: bool = False
    error_msg: str = ""
    requests_count: int = 0


class APIRotaryManager:
    """
    Quản lý xoay vòng YouTube API Keys tự động.
    """

    def __init__(self, keys: Optional[List[str]] = None):
        self._keys_status: List[KeyStatus] = []
        self._current_index: int = 0
        self._client_cache: Dict[str, Resource] = {}
        if keys:
            self.set_keys(keys)

    def set_keys(self, keys: List[str]) -> None:
        """Cập nhật danh sách API keys mới."""
        cleaned_keys = [k.strip() for k in keys if k and k.strip()]
        # Giữ nguyên trạng thái nếu key đã tồn tại
        existing_status = {ks.key: ks for ks in self._keys_status}
        self._keys_status = [
            existing_status.get(k, KeyStatus(key=k))
            for k in cleaned_keys
        ]
        self._current_index = 0
        # Dọn dẹp cache không còn dùng
        for k in list(self._client_cache.keys()):
            if k not in cleaned_keys:
                del self._client_cache[k]

    def add_key(self, key: str) -> None:
        """Thêm 1 key mới vào danh sách."""
        cleaned = key.strip()
        if not cleaned:
            return
        if not any(ks.key == cleaned for ks in self._keys_status):
            self._keys_status.append(KeyStatus(key=cleaned))

    @property
    def total_keys(self) -> int:
        return len(self._keys_status)

    @property
    def available_keys_count(self) -> int:
        return sum(1 for ks in self._keys_status if not ks.is_exhausted and not ks.is_invalid)

    def get_current_key_info(self) -> Optional[KeyStatus]:
        if not self._keys_status:
            return None
        return self._keys_status[self._current_index]

    def get_active_key(self) -> Optional[str]:
        """Lấy API key đang hoạt động hiện tại."""
        info = self.get_current_key_info()
        return info.key if info else None

    def reset_status(self) -> None:
        """Đặt lại trạng thái của toàn bộ keys (ví dụ sang ngày mới reset quota)."""
        for ks in self._keys_status:
            ks.is_exhausted = False
            ks.is_invalid = False
            ks.error_msg = ""
        self._current_index = 0

    def _get_or_create_client(self, key: str) -> Resource:
        """Lấy client từ cache hoặc tạo mới."""
        if key not in self._client_cache:
            self._client_cache[key] = build(
                "youtube",
                "v3",
                developerKey=key,
                cache_discovery=False
            )
        return self._client_cache[key]

    def get_client(self) -> Resource:
        """
        Lấy YouTube API client của key đang hoạt động.
        Tự động tìm key còn khả dụng kế tiếp nếu key hiện tại bị đánh dấu lỗi.
        """
        if not self._keys_status:
            raise AllKeysExhaustedError("Danh sách API Key rỗng. Vui lòng nhập ít nhất 1 YouTube API Key!")

        total = len(self._keys_status)
        checked_count = 0

        while checked_count < total:
            status = self._keys_status[self._current_index]
            if not status.is_exhausted and not status.is_invalid:
                try:
                    return self._get_or_create_client(status.key)
                except Exception as e:
                    logger.warning(f"Không thể khởi tạo client cho key {status.key[:6]}...: {e}")
                    status.is_invalid = True
                    status.error_msg = str(e)

            # Chuyển sang key kế tiếp
            self._current_index = (self._current_index + 1) % total
            checked_count += 1

        raise AllKeysExhaustedError("Tất cả YouTube API Key đều đã hết Quota hoặc không hợp lệ!")

    def execute_with_retry(self, request_fn: Callable[[Resource], Any], max_rotations: Optional[int] = None) -> Any:
        """
        Thực thi một request gọi YouTube API.
        Nếu gặp lỗi quotaExceeded (403) hoặc key hỏng, tự động xoay sang key kế tiếp và retry.

        Args:
            request_fn: Hàm nhận vào `Resource` (youtube client) và trả về request `.execute()`
            max_rotations: Số lần thử tối đa (mặc định bằng tổng số key)

        Returns:
            Kết quả của API call.
        """
        if not self._keys_status:
            raise AllKeysExhaustedError("Chưa cài đặt YouTube API Key!")

        limit = max_rotations if max_rotations is not None else len(self._keys_status)
        attempts = 0

        while attempts < limit:
            client = self.get_client()
            current_status = self._keys_status[self._current_index]

            try:
                result = request_fn(client)
                current_status.requests_count += 1
                return result

            except HttpError as err:
                error_reason = ""
                error_code = err.resp.status

                # Trích xuất lý do lỗi
                try:
                    import json
                    content = json.loads(err.content.decode("utf-8"))
                    errors = content.get("error", {}).get("errors", [])
                    if errors:
                        error_reason = errors[0].get("reason", "")
                except Exception:
                    error_reason = str(err)

                logger.warning(
                    f"Key {current_status.key[:8]}... gặp lỗi HTTP {error_code} (reason: {error_reason})"
                )

                # Các mã lỗi chỉ ra Quota bị cạn kiệt
                is_quota = (
                    error_code == 403
                    and error_reason in [
                        "quotaExceeded",
                        "rateLimitExceeded",
                        "dailyLimitExceeded",
                        "userRateLimitExceeded"
                    ]
                )

                # Mã lỗi key không hợp lệ hoặc bị cấm
                is_bad_key = (
                    error_code in (400, 403)
                    and error_reason in ["badRequest", "keyInvalid", "forbidden", "accessNotConfigured"]
                )

                if is_quota:
                    current_status.is_exhausted = True
                    current_status.error_msg = f"Hết quota ({error_reason})"
                    logger.info(f"Đã đánh dấu key {current_status.key[:8]}... hết quota, xoay sang key tiếp theo...")
                elif is_bad_key:
                    current_status.is_invalid = True
                    current_status.error_msg = f"Key không hợp lệ ({error_reason})"
                    logger.info(f"Đã đánh dấu key {current_status.key[:8]}... không hợp lệ, xoay sang key tiếp theo...")
                else:
                    # Lỗi mạng hoặc lỗi khác không phải do Quota/Key thì ném lại ra ngoài
                    raise err

                # Xoay sang key tiếp theo
                self._current_index = (self._current_index + 1) % len(self._keys_status)
                attempts += 1

            except Exception as e:
                # Lỗi không liên quan HttpError (ví dụ lỗi mạng kết nối)
                logger.error(f"Lỗi không xác định khi gọi YouTube API: {e}")
                raise e

        raise AllKeysExhaustedError("Toàn bộ các API Keys đã được thử nhưng đều hết Quota hoặc không khả dụng!")
