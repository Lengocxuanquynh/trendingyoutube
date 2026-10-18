import React, { useState, useEffect, useMemo } from 'react';
import { api } from '../../api/client';
import { Video } from '../../types';
import {
  Flame,
  Clock,
  Search,
  X,
  RefreshCw,
  ExternalLink,
  Eye,
  Crown,
  Medal,
  Sparkles,
  Calendar,
} from 'lucide-react';

interface TabHomeProps {
  onQuickSpy: (channelOrVideo: string) => void;
}

export const TabHome: React.FC<TabHomeProps> = ({ onQuickSpy }) => {
  const [region, setRegion] = useState('VN');
  const [searchQuery, setSearchQuery] = useState('');
  const [activeQuery, setActiveQuery] = useState('');
  const [sortMode, setSortMode] = useState<'views_desc' | 'views_asc' | 'newest'>('views_desc');
  const [minViews, setMinViews] = useState<number>(0);
  const [timeWindow, setTimeWindow] = useState<'all' | '24h' | '48h' | '7d' | '30d'>('all');

  const [videos, setVideos] = useState<Video[]>([]);
  const [hotKeywords, setHotKeywords] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchTrending = async (customQ = activeQuery, customRegion = region) => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getTrending(customRegion, customQ, 30);
      setVideos(data.videos || []);
      const kws = (data.hot_keywords || []).map((k) =>
        Array.isArray(k) ? k[0] : typeof k === 'string' ? k.split(',')[0].trim() : String(k)
      );
      setHotKeywords(kws);
    } catch (err: any) {
      setError(err.message || 'Lỗi kéo dữ liệu YouTube');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchTrending(activeQuery, region);
  }, [region, activeQuery]);

  const handleSearch = () => {
    setActiveQuery(searchQuery.trim());
  };

  const handleClearSearch = () => {
    setSearchQuery('');
    setActiveQuery('');
  };

  const handlePillClick = (word: string) => {
    setSearchQuery(word);
    setActiveQuery(word);
  };

  // Helper function to extract reliable millisecond timestamp for sorting & filtering
  const getVideoTimestamp = (v: Video): number => {
    if (v.published_date) {
      if (v.published_date.includes('T')) {
        const t = new Date(v.published_date).getTime();
        if (!isNaN(t) && t > 0) return t;
      } else if (v.published_date.length === 8 && !isNaN(Number(v.published_date))) {
        const y = Number(v.published_date.slice(0, 4));
        const m = Number(v.published_date.slice(4, 6)) - 1;
        const d = Number(v.published_date.slice(6, 8));
        const t = new Date(Date.UTC(y, m, d)).getTime();
        if (!isNaN(t) && t > 0) return t;
      } else {
        const t = new Date(v.published_date).getTime();
        if (!isNaN(t) && t > 0) return t;
      }
    }

    // Fallback: parse relative text in upload_date_formatted
    const text = (v.upload_date_formatted || '').toLowerCase();
    const now = Date.now();
    if (text.includes('vừa xong') || text.includes('phút trước')) {
      const minMatch = text.match(/(\d+)\s*phút/);
      const mins = minMatch ? Number(minMatch[1]) : 5;
      return now - mins * 60 * 1000;
    }
    const hourMatch = text.match(/(\d+)\s*giờ/);
    if (hourMatch) return now - Number(hourMatch[1]) * 3600 * 1000;
    if (text.includes('hôm qua')) return now - 24 * 3600 * 1000;
    const dayMatch = text.match(/(\d+)\s*ngày/);
    if (dayMatch) return now - Number(dayMatch[1]) * 86400 * 1000;
    const weekMatch = text.match(/(\d+)\s*tuần/);
    if (weekMatch) return now - Number(weekMatch[1]) * 7 * 86400 * 1000;
    const monthMatch = text.match(/(\d+)\s*tháng/);
    if (monthMatch) return now - Number(monthMatch[1]) * 30 * 86400 * 1000;
    const yearMatch = text.match(/(\d+)\s*năm/);
    if (yearMatch) return now - Number(yearMatch[1]) * 365 * 86400 * 1000;

    return 0;
  };

  // Filter & Sort
  const filteredVideos = useMemo(() => {
    let list = videos.filter((v) => (v.view_count || 0) >= minViews);

    // Filter by publish date window
    if (timeWindow !== 'all') {
      const now = Date.now();
      list = list.filter((v) => {
        const pubTime = getVideoTimestamp(v);
        if (!pubTime) return true; // keep if unknown to avoid wiping results
        const diffHours = (now - pubTime) / (1000 * 3600);

        if (timeWindow === '24h') return diffHours <= 24;
        if (timeWindow === '48h') return diffHours <= 48;
        if (timeWindow === '7d') return diffHours <= 24 * 7;
        if (timeWindow === '30d') return diffHours <= 24 * 30;
        return true;
      });
    }

    // Sort
    if (sortMode === 'views_desc') {
      list.sort((a, b) => (b.view_count || 0) - (a.view_count || 0));
    } else if (sortMode === 'views_asc') {
      list.sort((a, b) => (a.view_count || 0) - (b.view_count || 0));
    } else if (sortMode === 'newest') {
      list.sort((a, b) => getVideoTimestamp(b) - getVideoTimestamp(a));
    }
    return list;
  }, [videos, sortMode, minViews, timeWindow]);

  const formatNumber = (num: number) => {
    if (!num) return '0';
    if (num >= 1_000_000) return (num / 1_000_000).toFixed(1) + 'M';
    if (num >= 1_000) return (num / 1_000).toFixed(1) + 'K';
    return num.toLocaleString();
  };

  return (
    <div className="space-y-6">
      {/* Title & Controls Bar */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-white brand-font flex items-center gap-2">
            <span>🏠 Video Xu Hướng Mới Phát Hành & View Cao Nhất</span>
            <span className="text-[11px] px-2 py-0.5 rounded-full bg-emerald-500/20 text-emerald-400 font-mono border border-emerald-500/30 font-semibold">
              Live Trending Feed
            </span>
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Bắt trọn các video vừa phát hành đang dẫn đầu lượt xem và thịnh hành theo thời gian thực
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <select
            value={region}
            onChange={(e) => setRegion(e.target.value)}
            className="bg-slate-900 border border-slate-700 text-xs rounded-xl px-3 py-2 text-slate-200 outline-none focus:border-blue-500 font-medium"
          >
            <option value="VN">🇻🇳 Việt Nam (VN)</option>
            <option value="US">🇺🇸 Hoa Kỳ (US)</option>
            <option value="UK">🇬🇧 Anh (UK)</option>
            <option value="JP">🇯🇵 Nhật Bản (JP)</option>
            <option value="KR">🇰🇷 Hàn Quốc (KR)</option>
            <option value="IN">🇮🇳 Ấn Độ (IN)</option>
            <option value="BR">🇧🇷 Brazil (BR)</option>
          </select>

          <button
            onClick={() => fetchTrending()}
            disabled={loading}
            className="px-3.5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-medium transition-all flex items-center gap-1.5 shadow-lg shadow-blue-600/20"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span>Làm Mới</span>
          </button>
        </div>
      </div>

      {/* Quick Search & Hot Keywords */}
      <div className="glass-card rounded-2xl p-5 border border-slate-700/80 bg-gradient-to-br from-slate-900/90 via-[#0f172a] to-blue-950/30 shadow-xl space-y-4">
        {/* Search Row */}
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
              placeholder="Gõ từ khóa ngách cần tìm kiếm (vd: truyện ma, movie recap, lofi chill, review phim, tài chính...)"
              className="w-full pl-10 pr-10 py-2.5 bg-slate-900/90 border border-slate-700 rounded-xl text-sm text-white placeholder-slate-400 focus:outline-none focus:border-blue-500 transition-colors"
            />
            {searchQuery && (
              <button
                onClick={handleClearSearch}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={handleSearch}
              className="px-4 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold flex items-center gap-1.5 shadow-md transition-colors"
            >
              <Search className="w-3.5 h-3.5" />
              <span>Tìm Video</span>
            </button>
            <button
              onClick={() => onQuickSpy(activeQuery || searchQuery || 'phim ngắn')}
              className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white text-xs font-semibold flex items-center gap-1.5 shadow-md transition-colors"
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>Auto Săn Kênh</span>
            </button>
          </div>
        </div>

        {/* Hot Keywords Row */}
        {hotKeywords.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-800/80">
            <span className="text-xs text-slate-400 flex items-center gap-1 font-medium">
              <Flame className="w-3.5 h-3.5 text-amber-500" />
              <span>TỪ KHÓA ĐANG NỔI:</span>
            </span>
            {hotKeywords.map((kw, i) => (
              <button
                key={i}
                onClick={() => handlePillClick(kw)}
                className={`px-3 py-1 rounded-lg text-xs font-medium transition-colors border ${
                  activeQuery === kw
                    ? 'bg-blue-600 text-white border-blue-400 font-bold'
                    : 'bg-blue-500/10 hover:bg-blue-500/20 text-blue-400 border-blue-500/20'
                }`}
              >
                #{kw}
              </button>
            ))}
          </div>
        )}

        {/* 1. Time Window Filter Row */}
        <div className="pt-3 border-t border-slate-800/80 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-slate-300 font-semibold flex items-center gap-1 px-1">
              <Calendar className="w-3.5 h-3.5 text-blue-400" />
              <span>Thời Gian Phát Hành:</span>
            </span>
            {[
              { val: 'all', label: '⚡ Tất Cả Mới Hot' },
              { val: '24h', label: '⏱️ 24 Giờ Qua' },
              { val: '48h', label: '🚀 48 Giờ Qua' },
              { val: '7d', label: '📅 Tuần Này' },
              { val: '30d', label: '🗓️ Tháng Này' },
            ].map((tw) => (
              <button
                key={tw.val}
                onClick={() => setTimeWindow(tw.val as any)}
                className={`px-2.5 py-1.5 rounded-lg border font-medium transition-all ${
                  timeWindow === tw.val
                    ? 'bg-blue-600 text-white border-blue-400 font-bold shadow-md shadow-blue-500/25'
                    : 'bg-slate-900/80 text-slate-300 hover:text-white hover:bg-slate-800 border-slate-700/60'
                }`}
              >
                {tw.label}
              </button>
            ))}
          </div>

          {/* Min Views Threshold Pills */}
          <div className="flex items-center gap-1.5">
            <span className="text-slate-400 font-medium">🎯 Mốc View:</span>
            {[
              { val: 0, label: 'Tất cả' },
              { val: 10_000, label: '> 10K' },
              { val: 100_000, label: '> 100K' },
              { val: 500_000, label: '> 500K' },
              { val: 1_000_000, label: '👑 > 1M' },
            ].map((thresh) => (
              <button
                key={thresh.val}
                onClick={() => setMinViews(thresh.val)}
                className={`px-2.5 py-1.5 rounded-lg border font-medium transition-colors ${
                  minViews === thresh.val
                    ? 'bg-blue-500/20 text-blue-400 border-blue-500/40 font-bold'
                    : 'bg-slate-900/60 text-slate-400 hover:text-slate-200 border-slate-800'
                }`}
              >
                {thresh.label}
              </button>
            ))}
          </div>
        </div>

        {/* 2. Sorting Row */}
        <div className="pt-3 border-t border-slate-800/80 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-slate-400 flex items-center gap-1 font-medium">
              <Flame className="w-3.5 h-3.5 text-amber-400" />
              <span>Sắp xếp ưu tiên:</span>
            </span>
            <button
              onClick={() => setSortMode('views_desc')}
              className={`px-3 py-1.5 rounded-lg font-medium transition-all flex items-center gap-1.5 ${
                sortMode === 'views_desc'
                  ? 'bg-emerald-600 text-white font-bold shadow-md shadow-emerald-500/30 border border-emerald-400 ring-2 ring-emerald-500/20'
                  : 'bg-slate-900/80 text-slate-300 hover:text-white hover:bg-slate-800 border border-slate-700/60'
              }`}
            >
              <span>🔥 View Cao Nhất (Top 1 ➔ ...)</span>
              {sortMode === 'views_desc' && <span className="w-1.5 h-1.5 rounded-full bg-white animate-ping" />}
            </button>
            <button
              onClick={() => setSortMode('newest')}
              className={`px-3 py-1.5 rounded-lg font-medium transition-all flex items-center gap-1.5 ${
                sortMode === 'newest'
                  ? 'bg-blue-600 text-white font-bold shadow-md shadow-blue-500/30 border border-blue-400 ring-2 ring-blue-500/20'
                  : 'bg-slate-900/80 text-slate-300 hover:text-white hover:bg-slate-800 border border-slate-700/60'
              }`}
            >
              <span>🕒 Mới Nhất Vừa Đăng</span>
              {sortMode === 'newest' && <span className="w-1.5 h-1.5 rounded-full bg-white animate-ping" />}
            </button>
            <button
              onClick={() => setSortMode('views_asc')}
              className={`px-3 py-1.5 rounded-lg font-medium transition-all flex items-center gap-1.5 ${
                sortMode === 'views_asc'
                  ? 'bg-purple-600 text-white font-bold shadow-md shadow-purple-500/30 border border-purple-400 ring-2 ring-purple-500/20'
                  : 'bg-slate-900/80 text-slate-300 hover:text-white hover:bg-slate-800 border border-slate-700/60'
              }`}
            >
              <span>📈 View: Thấp ➔ Cao</span>
              {sortMode === 'views_asc' && <span className="w-1.5 h-1.5 rounded-full bg-white animate-ping" />}
            </button>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-[11px] text-slate-400 font-mono">
              Hiển thị: <strong className="text-white">{filteredVideos.length}</strong> / {videos.length} video
            </span>
            {(timeWindow !== 'all' || minViews > 0) && (
              <button
                onClick={() => {
                  setTimeWindow('all');
                  setMinViews(0);
                }}
                className="text-[11px] text-blue-400 hover:text-blue-300 underline font-medium"
              >
                (Xóa bộ lọc)
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Videos Grid */}
      {loading ? (
        <div className="py-20 text-center text-slate-400 glass-card rounded-2xl">
          <div className="inline-block animate-spin rounded-full h-8 w-8 border-4 border-blue-500 border-t-transparent mb-3"></div>
          <p className="text-sm">Đang kéo các video mới phát hành có lượt view cao nhất ({region})...</p>
        </div>
      ) : error ? (
        <div className="py-12 text-center text-rose-400 glass-card rounded-2xl">
          Lỗi: {error}
        </div>
      ) : filteredVideos.length === 0 ? (
        <div className="py-16 text-center text-slate-400 glass-card rounded-2xl space-y-3">
          <p className="text-sm">Không tìm thấy video nào phù hợp với bộ lọc thời gian & mốc view đã chọn.</p>
          <button
            onClick={() => {
              setTimeWindow('all');
              setMinViews(0);
            }}
            className="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold rounded-xl shadow-md transition-all inline-flex items-center gap-1.5"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Hiển thị tất cả video (Xóa bộ lọc)</span>
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {filteredVideos.map((v, idx) => (
            <div
              key={v.video_id || idx}
              className="glass-card rounded-2xl overflow-hidden flex flex-col group hover:-translate-y-1 transition-all duration-200 border border-slate-800 hover:border-blue-500/40"
            >
              {/* Thumbnail Container */}
              <div className="relative aspect-video overflow-hidden bg-slate-900">
                <img
                  src={v.thumbnail_url}
                  alt={v.title}
                  className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                  loading="lazy"
                />

                {/* Dynamic Rank Badge based on sortMode */}
                {idx === 0 && (
                  sortMode === 'views_desc' ? (
                    <span className="absolute top-2 left-2 px-2.5 py-1 rounded-lg bg-amber-500 text-slate-950 text-[11px] font-black tracking-wider shadow-lg flex items-center gap-1 border border-amber-300">
                      <Crown className="w-3.5 h-3.5 fill-current" /> #1 TOP VIEW MỚI
                    </span>
                  ) : sortMode === 'newest' ? (
                    <span className="absolute top-2 left-2 px-2.5 py-1 rounded-lg bg-emerald-500 text-slate-950 text-[11px] font-black tracking-wider shadow-lg flex items-center gap-1 border border-emerald-300">
                      <Clock className="w-3.5 h-3.5" /> ⚡ #1 MỚI NHẤT VỪA ĐĂNG
                    </span>
                  ) : (
                    <span className="absolute top-2 left-2 px-2.5 py-1 rounded-lg bg-purple-500 text-white text-[11px] font-black tracking-wider shadow-lg flex items-center gap-1 border border-purple-300">
                      <Sparkles className="w-3.5 h-3.5" /> 📈 #1 TIỀM NĂNG (VIEW THẤP)
                    </span>
                  )
                )}
                {idx === 1 && (
                  sortMode === 'views_desc' ? (
                    <span className="absolute top-2 left-2 px-2.5 py-1 rounded-lg bg-slate-200 text-slate-950 text-[11px] font-bold shadow-md flex items-center gap-1 border border-slate-300">
                      <Medal className="w-3.5 h-3.5" /> #2 TOP VIEW
                    </span>
                  ) : sortMode === 'newest' ? (
                    <span className="absolute top-2 left-2 px-2.5 py-1 rounded-lg bg-cyan-600 text-white text-[11px] font-bold shadow-md flex items-center gap-1 border border-cyan-400">
                      <Clock className="w-3.5 h-3.5" /> ⏱️ #2 VỪA ĐĂNG
                    </span>
                  ) : (
                    <span className="absolute top-2 left-2 px-2.5 py-1 rounded-lg bg-indigo-600 text-white text-[11px] font-bold shadow-md flex items-center gap-1 border border-indigo-400">
                      <Sparkles className="w-3.5 h-3.5" /> 📈 #2 TIỀM NĂNG
                    </span>
                  )
                )}
                {idx === 2 && (
                  sortMode === 'views_desc' ? (
                    <span className="absolute top-2 left-2 px-2.5 py-1 rounded-lg bg-amber-700 text-white text-[11px] font-bold shadow-md flex items-center gap-1 border border-amber-600">
                      <Medal className="w-3.5 h-3.5" /> #3 TOP VIEW
                    </span>
                  ) : sortMode === 'newest' ? (
                    <span className="absolute top-2 left-2 px-2.5 py-1 rounded-lg bg-blue-700 text-white text-[11px] font-bold shadow-md flex items-center gap-1 border border-blue-500">
                      <Clock className="w-3.5 h-3.5" /> ⏱️ #3 VỪA ĐĂNG
                    </span>
                  ) : (
                    <span className="absolute top-2 left-2 px-2.5 py-1 rounded-lg bg-purple-700 text-white text-[11px] font-bold shadow-md flex items-center gap-1 border border-purple-500">
                      <Sparkles className="w-3.5 h-3.5" /> 📈 #3 TIỀM NĂNG
                    </span>
                  )
                )}

                {/* Published Date Badge */}
                <span className="absolute bottom-2 right-2 px-2 py-0.5 rounded-md bg-black/85 text-[11px] font-mono font-medium text-white backdrop-blur-sm flex items-center gap-1 border border-white/10 shadow">
                  <Clock className="w-3 h-3 text-amber-400" />
                  <span>{v.upload_date_formatted || 'Mới'}</span>
                </span>
              </div>

              {/* Video Info */}
              <div className="p-4 flex-1 flex flex-col justify-between">
                <div>
                  <h3
                    className="text-sm font-semibold line-clamp-2 text-slate-100 group-hover:text-blue-400 transition-colors mb-1.5"
                    title={v.title}
                  >
                    {v.title}
                  </h3>
                  <p className="text-xs text-slate-400 flex items-center gap-1.5 mb-3">
                    <span className="w-2 h-2 rounded-full bg-blue-500"></span>
                    <span className="truncate">{v.channel_name || 'Kênh YouTube'}</span>
                  </p>
                </div>

                <div className="pt-3 border-t border-slate-700/50 flex items-center justify-between">
                  <span className="text-xs font-bold text-emerald-400 flex items-center gap-1 font-mono">
                    <Eye className="w-3.5 h-3.5" />
                    <span>{formatNumber(v.view_count)} views</span>
                  </span>

                  <div className="flex gap-1.5">
                    <button
                      onClick={() => onQuickSpy(v.channel_id || v.video_id)}
                      className="px-2.5 py-1 text-xs rounded-lg bg-slate-800 hover:bg-blue-600 text-slate-200 hover:text-white transition-colors flex items-center gap-1 font-medium"
                      title="Phân tích sâu kênh này"
                    >
                      <span>Spy</span>
                      <span>🕵️</span>
                    </button>
                    <a
                      href={`https://www.youtube.com/watch?v=${v.video_id}`}
                      target="_blank"
                      rel="noreferrer"
                      className="p-1 text-slate-400 hover:text-white"
                      title="Mở xem trên YouTube"
                    >
                      <ExternalLink className="w-4 h-4" />
                    </a>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
