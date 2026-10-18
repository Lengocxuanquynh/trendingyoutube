"""
YouTube Niche & Analyze Pro - Desktop Application Launcher (ui/server.py)
Khởi chạy Flask Web Server cục bộ, tự động tìm cổng (port) trống khả dụng,
tự động mở trình duyệt web mặc định và quản lý tắt ứng dụng an toàn.
"""

import argparse
import logging
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path
from typing import Optional

# Đảm bảo thư mục gốc của project nằm trong sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from ui.app import app

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("DesktopLauncher")


def is_port_available(port: int, host: str = "127.0.0.1") -> bool:
    """Kiểm tra xem một cổng (port) TCP có đang trống để bind hay không."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        try:
            sock.bind((host, port))
            return True
        except (OSError, socket.error):
            return False


def find_available_port(start_port: int = 5000, max_attempts: int = 50, host: str = "127.0.0.1") -> int:
    """
    Tìm cổng TCP khả dụng bắt đầu từ start_port.
    Nếu start_port đã bị chiếm dụng, thử các cổng tiếp theo start_port + 1, ...
    """
    for port in range(start_port, start_port + max_attempts):
        if is_port_available(port, host=host):
            return port
    raise RuntimeError(f"Không tìm thấy cổng TCP nào khả dụng trong khoảng {start_port} - {start_port + max_attempts}")


def open_browser_delayed(url: str, delay_seconds: float = 1.2) -> None:
    """Mở trình duyệt mặc định sau một khoảng trễ nhỏ để server kịp lắng nghe."""
    def _target():
        time.sleep(delay_seconds)
        logger.info("Đang tự động mở trình duyệt tại: %s", url)
        try:
            webbrowser.open(url)
        except Exception as exc:
            logger.warning("Không thể tự động mở trình duyệt: %s. Vui lòng mở thủ công: %s", exc, url)

    thread = threading.Thread(target=_target, daemon=True)
    thread.start()


def print_banner(url: str, port: int) -> None:
    """In giao diện chào mừng đẹp mắt ra terminal."""
    banner = f"""
================================================================================
🚀 YOUTUBE NICHE & ANALYZE PRO v9.9 - CROSS-PLATFORM DESKTOP
================================================================================
  🖥️  Giao diện ứng dụng:  {url}
  🌐 Cổng hoạt động:      {port}
  💡 Nền tảng:            Python / Flask / Tailwind Dark Mode
  ✨ Trình duyệt mặc định sẽ tự động mở trong giây lát...
  ⌨️  Để dừng ứng dụng:   Nhấn tổ hợp phím [Ctrl + C] trên Terminal
================================================================================
"""
    print(banner, flush=True)


def start_server(
    host: str = "127.0.0.1",
    port: Optional[int] = None,
    open_browser: bool = True,
    debug: bool = False,
) -> None:
    """Khởi động ứng dụng Desktop."""
    if port is None:
        port = find_available_port(start_port=5000, host=host)
    else:
        if not is_port_available(port, host=host):
            logger.warning("Cổng %s đang bận, đang tự động dò tìm cổng khác...", port)
            port = find_available_port(start_port=port, host=host)

    app_url = f"http://{host}:{port}"
    print_banner(app_url, port)

    if open_browser:
        open_browser_delayed(app_url, delay_seconds=1.2)

    try:
        # Tắt reloader khi chạy production hoặc desktop app để tránh spawn 2 tiến trình
        app.run(
            host=host,
            port=port,
            debug=debug,
            use_reloader=False,
            threaded=True,
        )
    except (KeyboardInterrupt, SystemExit):
        print("\n👋 Đã tắt ứng dụng YouTube Niche & Analyze Pro an toàn. Hẹn gặp lại!", flush=True)
        sys.exit(0)


def main():
    parser = argparse.ArgumentParser(description="Khởi chạy YouTube Niche & Analyze Pro Desktop Application")
    parser.add_argument("--host", default="127.0.0.1", help="Địa chỉ Host (mặc định: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help="Cổng TCP (mặc định: tự động tìm từ 5000)")
    parser.add_argument("--no-browser", action="store_true", help="Không tự động mở trình duyệt web")
    parser.add_argument("--debug", action="store_true", help="Bật chế độ Flask Debug")

    args = parser.parse_args()
    start_server(
        host=args.host,
        port=args.port,
        open_browser=not args.no_browser,
        debug=args.debug,
    )


if __name__ == "__main__":
    main()
