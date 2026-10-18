@echo off
chcp 65001 >nul
:: ==============================================================================
:: YouTube Niche & Analyze Pro v9.9 - 1-Click Launcher for Windows
:: Nhấp đúp chuột vào file này để khởi chạy ứng dụng mượt mà trên Windows 10/11
:: ==============================================================================

cd /d "%~dp0"

echo ================================================================================
echo  DANG KHOI CHAY YOUTUBE NICHE ^& ANALYZE PRO v9.9 TREN WINDOWS...
echo ================================================================================

if not exist ".venv\Scripts\python.exe" (
    echo [!] Chua tim thay moi truong ao .venv. Dang khoi tao...
    python -m venv .venv
    echo [*] Dang cai dat thu vien can thiet tu requirements.txt...
    .venv\Scripts\python.exe -m pip install --upgrade pip
    .venv\Scripts\pip.exe install -r requirements.txt
)

echo [*] Dang khoi dong may chu giao dien Desktop...
.venv\Scripts\python.exe ui\server.py

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [X] Da xay ra loi khi chay ung dung. Vui long kiem tra lai!
    pause
)
