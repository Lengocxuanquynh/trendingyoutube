"""
YouTube Niche & Analyze Pro - Desktop Web Application (ui/app.py)
Flask Backend Server cung cấp toàn bộ REST APIs cho 10 Tabs chức năng:
1. Trang Chủ Đề Xuất (Homepage Trending)
2. Tìm Kênh & Săn Ngách (Search & Auto-Hunter)
3. Phân Tích Đối Thủ (Spy Deep-Dive)
4. AI Đánh Giá Kênh Faceless (AI Evaluation)
5. Tối Ưu SEO 3 Tầng (SEO Cleaner)
6. Audio Trending (Sound & BGM)
7. Check Bật Kiếm Tiền (BKT Checker)
8. Kiểm Duyệt Chính Sách (Policy Guard)
9. Bảng Theo Dõi Đối Thủ (Tracking Database)
10. Cài Đặt API & Cấu Hình (Settings)
"""

import json
import logging
import os
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from flask import Flask, jsonify, render_template, request, send_file

from core.api_rotary import APIRotaryManager
from core.filter_engine import FilterCriteria, FilterEngine
from scrapers.audio_trends import AUDIO_NICHE_PRESETS, AudioTrendsScraper
from scrapers.bkt_checker import BKTChecker
from scrapers.channel_resolver import ChannelResolver
from scrapers.homepage_scraper import HomepageScraper
from scrapers.keyword_suggest import KeywordSuggester
from services.ai_evaluator import AIEvaluator
from services.ai_manager import AIManager, AIProvider, mask_api_key
from services.auto_hunter import AutoHunter, AutoHunterProgress
from services.policy_guard import PolicyGuard
from services.seo_cleaner import SEOCleaner
from services.spy_analyzer import SpyAnalyzer
from storage.exporter import DataExporter
from storage.tracking_db import TrackingDatabase

logger = logging.getLogger(__name__)

# Base directory paths
BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"
STATIC_DIR = Path(__file__).resolve().parent / "static"

app = Flask(
    __name__,
    template_folder=str(TEMPLATE_DIR),
    static_folder=str(STATIC_DIR),
)

# Shared Service Instances
config_path = BASE_DIR / "config.json"
ai_manager = AIManager(config_path=config_path)

# Initialize API Rotary Manager with keys from config.json
api_rotary = APIRotaryManager(keys=ai_manager.youtube_api_keys)
channel_resolver = ChannelResolver(api_manager=api_rotary)
homepage_scraper = HomepageScraper(api_manager=api_rotary)
keyword_suggester = KeywordSuggester()
filter_engine = FilterEngine()
spy_analyzer = SpyAnalyzer(api_manager=api_rotary, channel_resolver=channel_resolver)
ai_evaluator = AIEvaluator(ai_manager=ai_manager)
seo_cleaner = SEOCleaner(ai_manager=ai_manager)
bkt_checker = BKTChecker(resolver=channel_resolver)
policy_guard = PolicyGuard(ai_manager=ai_manager)
audio_scraper = AudioTrendsScraper(api_manager=api_rotary)
tracking_db = TrackingDatabase(
    db_path=BASE_DIR / "niche_tracking.db",
    api_manager=api_rotary,
    resolver=channel_resolver,
)

# Active AutoHunter Task State
current_hunter: Optional[AutoHunter] = None
hunter_status: Dict[str, Any] = {
    "is_running": False,
    "progress": None,
    "results": [],
}


DIST_DIR = Path(__file__).resolve().parent / "dist"


# -------------------------------------------------------------------------
# Web Page Route
# -------------------------------------------------------------------------

@app.route("/")
def index():
    """Render giao diện chính: Ưu tiên bản build TSX (ui/dist), fallback về template HTML."""
    if (DIST_DIR / "index.html").exists():
        return send_file(DIST_DIR / "index.html")
    return render_template("index.html")


@app.route("/assets/<path:filename>")
def serve_dist_assets(filename):
    """Phục vụ các file JS/CSS/Assets của giao diện TSX đã biên dịch."""
    dist_assets = DIST_DIR / "assets"
    if dist_assets.exists():
        from flask import send_from_directory
        return send_from_directory(str(dist_assets), filename)
    return "", 404


@app.route("/favicon.ico")
def favicon():
    """Xử lý yêu cầu favicon để tránh log 404."""
    if (DIST_DIR / "favicon.svg").exists():
        return send_file(DIST_DIR / "favicon.svg")
    return "", 204



# -------------------------------------------------------------------------
# Tab 1: Trang Chủ Đề Xuất (Homepage Trending)
# -------------------------------------------------------------------------

@app.route("/api/homepage/trending", methods=["GET"])
def get_homepage_trending():
    region = request.args.get("region", "VN").strip().upper()
    time_window = request.args.get("time_window", "today")
    query = request.args.get("query", "").strip()
    limit = int(request.args.get("limit", 20))

    try:
        videos = homepage_scraper.scrape_trending(region=region, limit=limit, query=query if query else None)
        raw_keywords = homepage_scraper.extract_hot_niche_keywords(videos, top_n=10)
        clean_keywords = [k[0] if isinstance(k, (list, tuple)) else str(k) for k in raw_keywords]
        return jsonify({
            "success": True,
            "region": region,
            "query": query,
            "time_window": time_window,
            "total_videos": len(videos),
            "videos": [v.to_dict() for v in videos],
            "hot_keywords": clean_keywords,
        })
    except Exception as exc:
        logger.error("Error in homepage trending: %s", exc)
        return jsonify({"success": False, "error": str(exc)}), 500


# -------------------------------------------------------------------------
# Tab 2: Tìm Kênh & Săn Ngách (Search & Auto-Hunter)
# -------------------------------------------------------------------------

@app.route("/api/search/suggestions", methods=["GET"])
def get_keyword_suggestions():
    keyword = request.args.get("q", "").strip()
    if not keyword:
        return jsonify({"success": True, "suggestions": []})

    suggestions = keyword_suggester.get_basic_suggestions(keyword)
    return jsonify({"success": True, "keyword": keyword, "suggestions": suggestions})


@app.route("/api/search/deep-suggestions", methods=["GET"])
def get_deep_suggestions():
    keyword = request.args.get("q", "").strip()
    lang = request.args.get("lang", "vi")
    if not keyword:
        return jsonify({"success": True, "suggestions": []})

    deep_list = keyword_suggester.expand_niche_matrix(keyword, lang=lang, max_results=30)
    return jsonify({"success": True, "keyword": keyword, "suggestions": deep_list})


@app.route("/api/hunter/start", methods=["POST"])
def start_auto_hunter():
    global current_hunter, hunter_status
    if hunter_status["is_running"]:
        return jsonify({"success": False, "error": "Một tác vụ Săn Ngách đang chạy!"}), 400

    data = request.json or {}
    seed_keyword = data.get("seed_keyword", "").strip()
    target_count = int(data.get("target_count", 10))

    if not seed_keyword:
        return jsonify({"success": False, "error": "Vui lòng nhập từ khóa ngách ban đầu!"}), 400

    # Build criteria
    criteria = FilterCriteria(
        min_subs=int(data.get("min_subs", 0)),
        max_subs=int(data.get("max_subs", 100000000)),
        min_views=int(data.get("min_views", 0)),
        max_views=int(data.get("max_views", 10000000000)),
        min_videos=int(data.get("min_videos", 0)),
        max_videos=int(data.get("max_videos", 100000)),
        min_view_sub_ratio=float(data.get("min_view_sub_ratio", 0.0)),
        min_views_per_day=float(data.get("min_views_per_day", 0.0)),
    )

    hunter_status["is_running"] = True
    hunter_status["results"] = []
    hunter_status["progress"] = {
        "status_message": "Đang khởi tạo...",
        "target_channels": target_count,
        "found_channels": 0,
        "progress_percent": 0.0,
    }

    current_hunter = AutoHunter(
        api_manager=api_rotary,
        channel_resolver=channel_resolver,
        keyword_suggester=keyword_suggester,
        filter_engine=filter_engine,
    )

    def run_worker():
        global hunter_status
        def on_prog(prog: AutoHunterProgress):
            prog_dict = prog.to_dict()
            hunter_status["progress"] = prog_dict
            if prog.current_results:
                hunter_status["results"] = prog.current_results

        try:
            results = current_hunter.hunt(
                seed_keyword=seed_keyword,
                criteria=criteria,
                target_channel_count=target_count,
                progress_callback=on_prog,
            )
            hunter_status["results"] = [r.to_dict() for r in results]
        except Exception as e:
            logger.error("AutoHunter error: %s", e)
            hunter_status["error"] = str(e)
        finally:
            hunter_status["is_running"] = False

    t = threading.Thread(target=run_worker, daemon=True)
    t.start()

    return jsonify({"success": True, "message": "Đã bắt đầu săn ngách tự động!"})


@app.route("/api/hunter/status", methods=["GET"])
def get_hunter_status():
    return jsonify(hunter_status)


@app.route("/api/hunter/stop", methods=["POST"])
def stop_auto_hunter():
    global current_hunter
    if current_hunter:
        current_hunter.stop()
    return jsonify({"success": True, "message": "Đã gửi tín hiệu dừng."})


@app.route("/api/hunter/export", methods=["POST"])
def export_hunter_csv():
    data = request.json or {}
    channels_raw = data.get("channels", [])
    if not channels_raw:
        return jsonify({"success": False, "error": "Không có dữ liệu kênh để xuất!"}), 400

    from core.filter_engine import ChannelStats
    channels_objs = [ChannelStats(**c) for c in channels_raw]
    file_path = DataExporter.export_channels_to_csv(channels_objs)
    return jsonify({"success": True, "file_path": file_path, "filename": Path(file_path).name})


# -------------------------------------------------------------------------
# Tab 3: Phân Tích Đối Thủ (Spy Deep-Dive)
# -------------------------------------------------------------------------

@app.route("/api/spy/analyze", methods=["POST"])
def analyze_competitor_channel():
    data = request.json or {}
    channel_input = data.get("channel_input", "").strip()
    max_videos = int(data.get("max_videos", 30))

    if not channel_input:
        return jsonify({"success": False, "error": "Vui lòng nhập Link kênh hoặc @handle!"}), 400

    try:
        report = spy_analyzer.analyze_channel(channel_input=channel_input, max_videos=max_videos)
        return jsonify({"success": True, "report": report.to_dict()})
    except Exception as exc:
        logger.error("Spy analyze error: %s", exc)
        return jsonify({"success": False, "error": str(exc)}), 500


@app.route("/api/spy/export", methods=["POST"])
def export_spy_report():
    data = request.json or {}
    report_dict = data.get("report")
    if not report_dict:
        return jsonify({"success": False, "error": "Dữ liệu báo cáo trống!"}), 400

    from services.spy_analyzer import RecentVideoInfo, SpyAnalysisReport
    recent_vids = [RecentVideoInfo(**v) for v in report_dict.get("recent_videos", [])]
    report_dict["recent_videos"] = recent_vids
    rep_obj = SpyAnalysisReport(**report_dict)

    file_path = DataExporter.export_spy_report_to_csv(rep_obj)
    return jsonify({"success": True, "file_path": file_path, "filename": Path(file_path).name})


# -------------------------------------------------------------------------
# Tab 4: AI Đánh Giá Kênh Faceless (AI Evaluation)
# -------------------------------------------------------------------------

@app.route("/api/ai/evaluate-channel", methods=["POST"])
def evaluate_channel_ai():
    data = request.json or {}
    report_data = data.get("report_data")
    if not report_data:
        return jsonify({"success": False, "error": "Vui lòng nhập dữ liệu kênh cần thẩm định!"}), 400

    try:
        result = ai_evaluator.evaluate_channel(report_data=report_data)
        return jsonify({"success": True, "evaluation": result.to_dict()})
    except Exception as exc:
        logger.error("AI Evaluation error: %s", exc)
        return jsonify({"success": False, "error": str(exc)}), 500


@app.route("/api/ai/export-evaluation", methods=["POST"])
def export_evaluation():
    data = request.json or {}
    eval_dict = data.get("evaluation")
    fmt = data.get("format", "md")
    if not eval_dict:
        return jsonify({"success": False, "error": "Dữ liệu đánh giá trống!"}), 400

    from services.ai_evaluator import AIEvaluationResult
    eval_obj = AIEvaluationResult(**eval_dict)

    export_dir = BASE_DIR / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)

    if fmt == "txt":
        out = ai_evaluator.export_report_to_text(eval_obj, output_path=export_dir / f"Tham_Dinh_{eval_obj.channel_id}.txt")
    else:
        out = ai_evaluator.export_report_to_markdown(eval_obj, output_path=export_dir / f"Bao_Cao_{eval_obj.channel_id}.md")

    return jsonify({"success": True, "file_path": str(out), "filename": out.name})


# -------------------------------------------------------------------------
# Tab 5: Tối Ưu SEO 3 Tầng (SEO Cleaner)
# -------------------------------------------------------------------------

@app.route("/api/seo/optimize", methods=["POST"])
def optimize_seo():
    data = request.json or {}
    raw_tags = data.get("raw_tags", [])
    titles = data.get("video_titles", [])
    topic = data.get("niche_topic", "YouTube Niche")

    try:
        res = seo_cleaner.optimize_seo(
            raw_tags=raw_tags,
            video_titles=titles,
            niche_topic=topic,
        )
        return jsonify({"success": True, "seo": res.to_dict()})
    except Exception as exc:
        logger.error("SEO optimization error: %s", exc)
        return jsonify({"success": False, "error": str(exc)}), 500


@app.route("/api/seo/export", methods=["POST"])
def export_seo_txt():
    data = request.json or {}
    seo_dict = data.get("seo")
    if not seo_dict:
        return jsonify({"success": False, "error": "Dữ liệu SEO trống!"}), 400

    from services.seo_cleaner import SEOCleanResult
    seo_obj = SEOCleanResult(**seo_dict)
    export_dir = BASE_DIR / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    out = seo_cleaner.export_to_txt(seo_obj, output_path=export_dir / f"SEO_{seo_obj.niche_topic}.txt")
    return jsonify({"success": True, "file_path": str(out), "filename": out.name})


# -------------------------------------------------------------------------
# Tab 6: Audio Trending
# -------------------------------------------------------------------------

@app.route("/api/audio/presets", methods=["GET"])
def get_audio_presets():
    presets = audio_scraper.get_available_presets()
    return jsonify({"success": True, "presets": presets})


@app.route("/api/audio/trending", methods=["GET"])
def get_trending_audio():
    niche = request.args.get("niche", "tiktok")
    region = request.args.get("region", "VN")
    custom_query = request.args.get("query")
    limit = int(request.args.get("limit", 20))

    try:
        items = audio_scraper.get_trending_audio(
            niche=niche,
            region=region,
            custom_query=custom_query,
            limit=limit,
        )
        return jsonify({"success": True, "audio_items": [i.to_dict() for i in items]})
    except Exception as exc:
        logger.error("Audio trends error: %s", exc)
        return jsonify({"success": False, "error": str(exc)}), 500


# -------------------------------------------------------------------------
# Tab 7: Check Bật Kiếm Tiền (BKT)
# -------------------------------------------------------------------------

@app.route("/api/bkt/check", methods=["POST"])
def check_bkt():
    data = request.json or {}
    target = data.get("target", "").strip()
    if not target:
        return jsonify({"success": False, "error": "Vui lòng nhập Link Kênh hoặc Video!"}), 400

    try:
        result = bkt_checker.check(target)
        return jsonify({"success": True, "result": result.to_dict()})
    except Exception as exc:
        logger.error("BKT check error: %s", exc)
        return jsonify({"success": False, "error": str(exc)}), 500


# -------------------------------------------------------------------------
# Tab 8: Kiểm Duyệt Chính Sách (Policy Guard)
# -------------------------------------------------------------------------

@app.route("/api/policy/check", methods=["POST"])
def check_policy():
    data = request.json or {}
    new_title = data.get("new_title", "").strip()
    history = data.get("channel_history", [])
    channel_name = data.get("channel_name")
    niche_topic = data.get("niche_topic")

    if not new_title:
        return jsonify({"success": False, "error": "Vui lòng nhập tiêu đề video dự kiến!"}), 400

    try:
        result = policy_guard.check_title(
            new_title=new_title,
            channel_history=history,
            channel_name=channel_name,
            niche_topic=niche_topic,
        )
        return jsonify({"success": True, "result": result.to_dict()})
    except Exception as exc:
        logger.error("Policy check error: %s", exc)
        return jsonify({"success": False, "error": str(exc)}), 500


# -------------------------------------------------------------------------
# Tab 9: Bảng Theo Dõi Đối Thủ (Tracking Database)
# -------------------------------------------------------------------------

@app.route("/api/tracking/channels", methods=["GET"])
def get_tracked_channels():
    order = request.args.get("order", "delta_sub_today DESC")
    channels = tracking_db.get_all_channels(order_by=order)
    return jsonify({"success": True, "channels": [c.to_dict() for c in channels]})


@app.route("/api/tracking/channels", methods=["POST"])
def add_tracked_channel():
    data = request.json or {}
    channel_input = data.get("channel_input", "").strip()
    niche_tag = data.get("niche_tag", "").strip()
    notes = data.get("notes", "").strip()

    if not channel_input:
        return jsonify({"success": False, "error": "Vui lòng nhập link kênh đối thủ!"}), 400

    ch = tracking_db.add_channel(channel_input=channel_input, niche_tag=niche_tag, notes=notes)
    if ch:
        return jsonify({"success": True, "channel": ch.to_dict()})
    return jsonify({"success": False, "error": "Không thể thêm kênh vào database!"}), 400


@app.route("/api/tracking/channels/<channel_id>", methods=["DELETE"])
def remove_tracked_channel(channel_id):
    deleted = tracking_db.remove_channel(channel_id)
    return jsonify({"success": deleted})


@app.route("/api/tracking/channels/<channel_id>/history", methods=["GET"])
def get_channel_history(channel_id):
    history = tracking_db.get_channel_history(channel_id, limit_days=30)
    return jsonify({"success": True, "history": [s.to_dict() for s in history]})


@app.route("/api/tracking/update-today", methods=["POST"])
def update_today_tracking():
    try:
        res = tracking_db.update_today()
        channels = tracking_db.get_all_channels()
        return jsonify({
            "success": True,
            "summary": res,
            "channels": [c.to_dict() for c in channels],
        })
    except Exception as exc:
        logger.error("Update today tracking error: %s", exc)
        return jsonify({"success": False, "error": str(exc)}), 500


@app.route("/api/tracking/export-csv", methods=["GET"])
def export_tracking_csv():
    export_dir = BASE_DIR / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    out = tracking_db.export_to_csv(output_path=export_dir / "niche_tracking.csv")
    return send_file(out, as_attachment=True, download_name="niche_tracking.csv")


# -------------------------------------------------------------------------
# Tab 10: Cài Đặt API & Cấu Hình (Settings)
# -------------------------------------------------------------------------

@app.route("/api/config", methods=["GET"])
def get_config():
    masked = ai_manager.get_masked_config()
    masked["youtube_api_keys"] = [mask_api_key(k) for k in ai_manager.youtube_api_keys]
    masked["youtube_api_keys_raw"] = ai_manager.youtube_api_keys
    masked["active_ai_provider"] = ai_manager.active_provider
    masked["app_settings"] = ai_manager.app_settings
    return jsonify({"success": True, "config": masked})


@app.route("/api/config", methods=["POST"])
def save_config_endpoint():
    data = request.json or {}
    
    # Update AI Provider settings
    active_prov = data.get("active_ai_provider")
    if active_prov:
        ai_manager.set_active_provider(active_prov)

    ai_providers_data = data.get("ai_providers", {})
    for prov_name, prov_cfg in ai_providers_data.items():
        if isinstance(prov_cfg, dict):
            ai_manager.update_provider_config(
                provider=prov_name,
                api_key=prov_cfg.get("api_key"),
                model=prov_cfg.get("model"),
                base_url=prov_cfg.get("base_url"),
            )

    # Update YouTube API keys
    yt_keys = data.get("youtube_api_keys")
    if isinstance(yt_keys, list):
        ai_manager.youtube_api_keys = [str(k).strip() for k in yt_keys if str(k).strip()]
        api_rotary.set_keys(ai_manager.youtube_api_keys)

    # App settings
    for k in ["theme", "default_region"]:
        if k in data:
            ai_manager.app_settings[k] = data[k]

    saved = ai_manager.save_config()
    return jsonify({"success": saved, "message": "Đã lưu cài đặt thành công!"})


@app.route("/api/config/test-ai", methods=["POST"])
def test_ai_connection():
    data = request.json or {}
    provider = data.get("provider")
    success, msg = ai_manager.test_connection(provider=provider)
    return jsonify({"success": success, "message": msg})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
