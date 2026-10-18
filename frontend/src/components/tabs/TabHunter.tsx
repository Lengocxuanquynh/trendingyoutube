import React, { useState, useEffect, useRef } from 'react';
import { api } from '../../api/client';
import { HunterChannel, HunterProgress } from '../../types';
import {
  Compass,
  Play,
  Square,
  Download,
  Filter,
  CheckCircle2,
  ExternalLink,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';

interface TabHunterProps {
  initialKeyword?: string;
  onQuickSpy: (channelId: string) => void;
  onQuickBKT: (channelId: string) => void;
}

export const TabHunter: React.FC<TabHunterProps> = ({ initialKeyword = '', onQuickSpy, onQuickBKT }) => {
  const [keyword, setKeyword] = useState(initialKeyword);
  const [targetCount, setTargetCount] = useState(10);
  const [minSubs, setMinSubs] = useState(100);
  const [maxSubs, setMaxSubs] = useState(1000000);
  const [minViews, setMinViews] = useState(10000);
  const [minVideos, setMinVideos] = useState(5);
  const [minOutlierRatio, setMinOutlierRatio] = useState(1.5);
  const [facelessOnly, setFacelessOnly] = useState(false);

  const [isRunning, setIsRunning] = useState(false);
  const [progress, setProgress] = useState<HunterProgress | null>(null);
  const [channels, setChannels] = useState<HunterChannel[]>([]);
  const [sortField, setSortField] = useState<keyof HunterChannel>('subscriber_count');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');
  const [error, setError] = useState<string | null>(null);

  const pollTimerRef = useRef<any>(null);

  useEffect(() => {
    if (initialKeyword) {
      setKeyword(initialKeyword);
    }
  }, [initialKeyword]);

  useEffect(() => {
    // Check initial status on mount
    api.getHunterStatus().then((status) => {
      setIsRunning(status.is_running);
      if (status.results && status.results.length > 0) {
        setChannels(status.results);
      }
      if (status.is_running) {
        startPolling();
      }
    });

    return () => stopPolling();
  }, []);

  const startPolling = () => {
    stopPolling();
    pollTimerRef.current = setInterval(async () => {
      try {
        const status = await api.getHunterStatus();
        setIsRunning(status.is_running);
        if (status.progress) {
          setProgress(status.progress);
        }
        if (status.results) {
          setChannels(status.results);
        }
        if (!status.is_running) {
          stopPolling();
        }
      } catch (e) {
        stopPolling();
      }
    }, 1500);
  };

  const stopPolling = () => {
    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
  };

  const handleStartHunt = async () => {
    if (!keyword.trim()) {
      setError('Vui lòng nhập từ khóa ngách ban đầu!');
      return;
    }
    setError(null);
    try {
      await api.startHunter(
        keyword.trim(),
        {
          min_subs: minSubs,
          max_subs: maxSubs,
          min_views: minViews,
          min_videos: minVideos,
          min_outlier_ratio: minOutlierRatio,
          require_faceless: facelessOnly,
        },
        targetCount
      );
      setIsRunning(true);
      setChannels([]);
      startPolling();
    } catch (err: any) {
      setError(err.message || 'Không thể bắt đầu săn ngách');
    }
  };

  const handleStopHunt = async () => {
    await api.stopHunter();
    setIsRunning(false);
    stopPolling();
  };

  const handleExportCSV = async () => {
    if (channels.length === 0) return;
    try {
      const res = await api.exportHunterCSV(channels);
      alert(`Đã xuất file thành công: ${res.filename}`);
    } catch (err: any) {
      alert(`Lỗi xuất file: ${err.message}`);
    }
  };

  const handleSort = (field: keyof HunterChannel) => {
    if (sortField === field) {
      setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc');
    } else {
      setSortField(field);
      setSortOrder('desc');
    }
  };

  const sortedChannels = [...channels].sort((a, b) => {
    const valA = (a[sortField] as any) || 0;
    const valB = (b[sortField] as any) || 0;
    return sortOrder === 'asc' ? (valA > valB ? 1 : -1) : valA < valB ? 1 : -1;
  });

  const formatNumber = (num?: number) => {
    if (!num) return '0';
    if (num >= 1_000_000) return (num / 1_000_000).toFixed(1) + 'M';
    if (num >= 1_000) return (num / 1_000).toFixed(1) + 'K';
    return num.toLocaleString();
  };

  return (
    <div className="space-y-6">
      {/* Title */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-white brand-font flex items-center gap-2">
            <span>🎯 Săn Kênh Ngách Tiềm Năng (Auto-Hunter)</span>
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Tự động mở rộng từ khóa ngách, quét kênh đạt chuẩn và thẩm định outlier
          </p>
        </div>

        {channels.length > 0 && (
          <button
            onClick={handleExportCSV}
            className="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium transition-all flex items-center gap-1.5 border border-slate-700"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Xuất Excel/CSV ({channels.length})</span>
          </button>
        )}
      </div>

      {/* Control Configuration Panel */}
      <div className="glass-card rounded-2xl p-5 border border-slate-800 space-y-4">
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
          <div className="relative flex-1">
            <Compass className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
            <input
              type="text"
              value={keyword}
              onChange={(e) => setKeyword(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && !isRunning && handleStartHunt()}
              placeholder="Nhập từ khóa hạt giống (vd: review phim, tóm tắt sách, lofi chill, bí ẩn lịch sử...)"
              className="w-full pl-10 pr-4 py-2.5 bg-slate-900/90 border border-slate-700 rounded-xl text-sm text-white placeholder-slate-400 focus:outline-none focus:border-blue-500"
            />
          </div>

          <div className="flex items-center gap-2">
            {isRunning ? (
              <button
                onClick={handleStopHunt}
                className="px-5 py-2.5 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-xs font-bold flex items-center gap-2 shadow-lg shadow-rose-600/20"
              >
                <Square className="w-4 h-4 fill-current" />
                <span>Dừng Lại</span>
              </button>
            ) : (
              <button
                onClick={handleStartHunt}
                className="px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold flex items-center gap-2 shadow-lg shadow-blue-600/20 glow-btn"
              >
                <Play className="w-4 h-4 fill-current" />
                <span>Bắt Đầu Săn Ngách</span>
              </button>
            )}
          </div>
        </div>

        {/* Filters Grid */}
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3 pt-3 border-t border-slate-800/80 text-xs">
          <div>
            <label className="text-slate-400 block mb-1">Mục tiêu (Số kênh):</label>
            <input
              type="number"
              value={targetCount}
              onChange={(e) => setTargetCount(Number(e.target.value))}
              min={1}
              max={50}
              className="w-full px-2.5 py-1.5 bg-slate-900 border border-slate-700 rounded-lg text-white"
            />
          </div>
          <div>
            <label className="text-slate-400 block mb-1">Min Subs:</label>
            <input
              type="number"
              value={minSubs}
              onChange={(e) => setMinSubs(Number(e.target.value))}
              className="w-full px-2.5 py-1.5 bg-slate-900 border border-slate-700 rounded-lg text-white"
            />
          </div>
          <div>
            <label className="text-slate-400 block mb-1">Max Subs:</label>
            <input
              type="number"
              value={maxSubs}
              onChange={(e) => setMaxSubs(Number(e.target.value))}
              className="w-full px-2.5 py-1.5 bg-slate-900 border border-slate-700 rounded-lg text-white"
            />
          </div>
          <div>
            <label className="text-slate-400 block mb-1">Min Views:</label>
            <input
              type="number"
              value={minViews}
              onChange={(e) => setMinViews(Number(e.target.value))}
              className="w-full px-2.5 py-1.5 bg-slate-900 border border-slate-700 rounded-lg text-white"
            />
          </div>
          <div>
            <label className="text-slate-400 block mb-1">Min Videos:</label>
            <input
              type="number"
              value={minVideos}
              onChange={(e) => setMinVideos(Number(e.target.value))}
              className="w-full px-2.5 py-1.5 bg-slate-900 border border-slate-700 rounded-lg text-white"
            />
          </div>
          <div>
            <label className="text-slate-400 block mb-1">Tỷ Lệ Outlier:</label>
            <input
              type="number"
              step="0.1"
              value={minOutlierRatio}
              onChange={(e) => setMinOutlierRatio(Number(e.target.value))}
              className="w-full px-2.5 py-1.5 bg-slate-900 border border-slate-700 rounded-lg text-white"
            />
          </div>
        </div>

        {error && <div className="text-xs text-rose-400 pt-2">{error}</div>}
      </div>

      {/* Live Hunting Progress */}
      {isRunning && (
        <div className="glass-card rounded-2xl p-4 border border-blue-500/30 bg-blue-950/20 space-y-2.5">
          <div className="flex items-center justify-between text-xs">
            <span className="font-semibold text-blue-400 flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-blue-500 animate-ping"></span>
              <span>{progress?.status_message || progress?.message || 'Đang quét dữ liệu YouTube API Rotary...'}</span>
            </span>
            <span className="text-slate-300 font-mono">
              Đã tìm: {Math.max(channels.length, progress?.found_channels || progress?.channels_found || 0)} / {targetCount} kênh
            </span>
          </div>
          <div className="w-full bg-slate-800 rounded-full h-2 overflow-hidden">
            <div
              className="bg-gradient-to-r from-blue-500 to-indigo-500 h-2 transition-all duration-300"
              style={{
                width: `${Math.min(
                  100,
                  Math.round(
                    (Math.max(channels.length, progress?.found_channels || progress?.channels_found || 0) /
                      targetCount) *
                      100
                  )
                )}%`,
              }}
            ></div>
          </div>
        </div>
      )}

      {/* Completion Banner */}
      {!isRunning && channels.length > 0 && (
        <div className="glass-card rounded-2xl p-3.5 border border-emerald-500/30 bg-emerald-950/20 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-xs text-emerald-400">
          <span className="flex items-center gap-2 font-medium">
            <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
            <span>Đã gom thành công {channels.length} kênh đạt chuẩn ngách!</span>
          </span>
          <span className="text-slate-400 text-[11px]">
            Bấm "Spy" để soi chi tiết hoặc "Check BKT" để thẩm định bật kiếm tiền.
          </span>
        </div>
      )}

      {/* Channels Results Table */}
      <div className="glass-card rounded-2xl overflow-hidden border border-slate-800">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-slate-300">
            <thead className="bg-slate-900/90 text-slate-400 border-b border-slate-800 uppercase font-semibold text-[11px]">
              <tr>
                <th className="p-3.5">Kênh YouTube</th>
                <th
                  onClick={() => handleSort('subscriber_count')}
                  className="p-3.5 cursor-pointer hover:text-white transition-colors"
                >
                  <div className="flex items-center gap-1">
                    <span>Subscribers</span>
                    {sortField === 'subscriber_count' && (sortOrder === 'asc' ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />)}
                  </div>
                </th>
                <th
                  onClick={() => handleSort('view_count')}
                  className="p-3.5 cursor-pointer hover:text-white transition-colors"
                >
                  <div className="flex items-center gap-1">
                    <span>Tổng Views</span>
                    {sortField === 'view_count' && (sortOrder === 'asc' ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />)}
                  </div>
                </th>
                <th
                  onClick={() => handleSort('video_count')}
                  className="p-3.5 cursor-pointer hover:text-white transition-colors"
                >
                  <div className="flex items-center gap-1">
                    <span>Số Video</span>
                    {sortField === 'video_count' && (sortOrder === 'asc' ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />)}
                  </div>
                </th>
                <th
                  onClick={() => handleSort('outlier_score')}
                  className="p-3.5 cursor-pointer hover:text-white transition-colors"
                >
                  <div className="flex items-center gap-1">
                    <span>Outlier Score</span>
                    {sortField === 'outlier_score' && (sortOrder === 'asc' ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />)}
                  </div>
                </th>
                <th className="p-3.5">Thao Tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {sortedChannels.length === 0 ? (
                <tr>
                  <td colSpan={6} className="p-8 text-center text-slate-500">
                    {isRunning ? (
                      <div className="flex flex-col items-center justify-center gap-2 py-4">
                        <div className="w-6 h-6 border-2 border-blue-500 border-t-transparent rounded-full animate-spin"></div>
                        <span className="text-slate-300 font-medium">
                          {progress?.status_message || progress?.message || 'Đang quét dữ liệu YouTube & lọc kênh đạt chuẩn...'}
                        </span>
                      </div>
                    ) : (
                      'Chưa có dữ liệu kênh nào. Nhập từ khóa và bấm "Bắt Đầu Săn Ngách".'
                    )}
                  </td>
                </tr>
              ) : (
                sortedChannels.map((c) => (
                  <tr key={c.channel_id} className="hover:bg-slate-800/40 transition-colors">
                    <td className="p-3.5">
                      <div className="flex items-center gap-2.5">
                        <img
                          src={c.avatar_url || 'https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=100'}
                          alt={c.channel_title}
                          className="w-8 h-8 rounded-full object-cover border border-slate-700 shrink-0"
                        />
                        <div className="truncate max-w-[200px]">
                          <div className="font-semibold text-slate-100 truncate">{c.channel_title}</div>
                          <div className="text-[10px] text-slate-500 font-mono truncate">{c.channel_id}</div>
                        </div>
                      </div>
                    </td>
                    <td className="p-3.5 font-mono font-medium text-slate-200">
                      {formatNumber(c.subscriber_count)}
                    </td>
                    <td className="p-3.5 font-mono font-medium text-emerald-400">
                      {formatNumber(c.view_count)}
                    </td>
                    <td className="p-3.5 font-mono text-slate-300">
                      {c.video_count?.toLocaleString()}
                    </td>
                    <td className="p-3.5">
                      <span className="px-2 py-0.5 rounded-md bg-purple-500/20 text-purple-300 font-mono font-bold text-[11px] border border-purple-500/30">
                        {c.outlier_score ? `${c.outlier_score.toFixed(1)}x` : 'N/A'}
                      </span>
                    </td>
                    <td className="p-3.5">
                      <div className="flex items-center gap-1.5">
                        <button
                          onClick={() => onQuickSpy(c.channel_id)}
                          className="px-2 py-1 bg-slate-800 hover:bg-blue-600 text-slate-200 hover:text-white rounded-lg transition-colors text-[11px]"
                          title="Spy Kênh"
                        >
                          Spy 🕵️
                        </button>
                        <button
                          onClick={() => onQuickBKT(c.channel_id)}
                          className="px-2 py-1 bg-slate-800 hover:bg-emerald-600 text-slate-200 hover:text-white rounded-lg transition-colors text-[11px]"
                          title="Kiểm Tra Bật Kiếm Tiền"
                        >
                          Check BKT 💰
                        </button>
                        <a
                          href={`https://youtube.com/channel/${c.channel_id}`}
                          target="_blank"
                          rel="noreferrer"
                          className="p-1 text-slate-400 hover:text-white"
                        >
                          <ExternalLink className="w-3.5 h-3.5" />
                        </a>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
