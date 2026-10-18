#!/usr/bin/env bash

# ==============================================================================
# YouTube Niche & Analyze Pro v9.9 - 1-Click Launcher for macOS
# Nhấp đúp (Double-click) vào file này trong Finder để khởi chạy công cụ.
# ==============================================================================

# Chuyển về thư mục chứa file script
cd "$(dirname "$0")" || exit 1

echo "================================================================================"
echo "🚀 ĐANG KHỞI CHẠY YOUTUBE NICHE & ANALYZE PRO v9.9..."
echo "================================================================================"

# Kiểm tra môi trường ảo .venv
if [ ! -d ".venv" ]; then
    echo "⚠️  Chưa tìm thấy môi trường ảo .venv. Đang tự động khởi tạo..."
    python3 -m venv .venv
    echo "📦 Đang cài đặt các thư viện cần thiết từ requirements.txt..."
    .venv/bin/pip install --upgrade pip
    .venv/bin/pip install -r requirements.txt
fi

# Kích hoạt môi trường ảo
source .venv/bin/activate

# Khởi chạy Desktop Server
python ui/server.py
