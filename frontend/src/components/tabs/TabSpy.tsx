import React, { useState, useEffect } from 'react';
import { api } from '../../api/client';
import { SpyChannelData, SpyVideo } from '../../types';
import {
  Search,
  ExternalLink,
  Download,
  Bot,
  Tag,
  Calendar,
  Eye,
  Video as VideoIcon,
  Users,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';

interface TabSpyProps {
  initialTarget?: string;
  onSendToAI: (reportData: SpyChannelData) => void;
}

export const TabSpy: React.FC<TabSpyProps> = ({ initialTarget = '', onSendToAI }) => {
  const [inputVal, setInputVal] = useState(initialTarget);
  const [loading, setLoading] = useState(false);
  const [report, setReport] = useState<SpyChannelData | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [sortField, setSortField] = useState<keyof SpyVideo>('views');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');

  useEffect(() => {
    if (initialTarget) {
      setInputVal(initialTarget);
      handleAnalyze(initialTarget);
    }
  }, [initialTarget]);

  const handleAnalyze = async (target = inputVal) => {
    if (!target.trim()) {
      setError('Vui lòng nhập Link kênh, @handle hoặc Link video!');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await api.analyzeCompetitor(target.trim(), 30);
      setReport(data.report);
    } catch (err: any) {
      setError(err.message || 'Lỗi phân tích kênh đối thủ');
    } finally {
      setLoading(false);
    }
  };

  const handleSort = (field: keyof SpyVideo) => {
    if (sortField === field) {
      setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc');
    } else {
      setSortField(field);
      setSortOrder('desc');
    }
  };

  const sortedVideos = [...(report?.recent_videos || [])].sort((a, b) => {
    let valA = a[sortField] !== undefined ? a[sortField] : (a as any).view_count;
    let valB = b[sortField] !== undefined ? b[sortField] : (b as any).view_count;
    if (sortField === 'views') {
      valA = a.views ?? (a as any).view_count ?? 0;
      valB = b.views ?? (b as any).view_count ?? 0;
    }
    return sortOrder === 'asc' ? (valA > valB ? 1 : -1) : valA < valB ? 1 : -1;
  });

  const formatNumber = (num?: number) => {
    if (!num) return '0';
    if (num >= 1_000_000) return (num / 1_000_000).toFixed(1) + 'M';
    if (num >= 1_000) return (num / 1_000).toFixed(1) + 'K';
    return num.toLocaleString();
  };

  const handleExportCSV = async () => {
    if (!report) return;
    try {
      const res = await api.exportSpyCSV(report);
      alert(`Đã xuất báo cáo CSV: ${res.filename}`);
    } catch (err: any) {
      alert(`Lỗi xuất file: ${err.message}`);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-white brand-font flex items-center gap-2">
            <span>🕵️ Phân Tích Đối Thủ Chuyên Sâu (Spy Deep-Dive)</span>
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Bóc tách toàn diện hiệu suất, video outlier, thẻ tags và chiến lược nội dung
          </p>
        </div>

        {report && (
          <div className="flex items-center gap-2">
            <button
              onClick={() => onSendToAI(report)}
              className="px-3.5 py-2 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white text-xs font-semibold flex items-center gap-1.5 shadow-md transition-colors"
            >
              <Bot className="w-3.5 h-3.5" />
              <span>Chuyển Sang AI Thẩm Định</span>
            </button>
            <button
              onClick={handleExportCSV}
              className="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium transition-all flex items-center gap-1.5 border border-slate-700"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Xuất CSV</span>
            </button>
          </div>
        )}
      </div>

      {/* Input Bar */}
      <div className="glass-card rounded-2xl p-4 border border-slate-800 flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
        <div className="relative flex-1">
          <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
          <input
            type="text"
            value={inputVal}
            onChange={(e) => setInputVal(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && !loading && handleAnalyze()}
            placeholder="Dán Link Kênh, @handle (vd: @MrBeast) hoặc link 1 video bất kỳ..."
            className="w-full pl-10 pr-4 py-2.5 bg-slate-900/90 border border-slate-700 rounded-xl text-sm text-white placeholder-slate-400 focus:outline-none focus:border-blue-500"
          />
        </div>
        <button
          onClick={() => handleAnalyze()}
          disabled={loading}
          className="px-6 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-bold transition-all shadow-md shadow-blue-600/20 flex items-center justify-center gap-2"
        >
          {loading ? (
            <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
          ) : (
            <span>Phân Tích Ngay 🚀</span>
          )}
        </button>
      </div>

      {error && (
        <div className="glass-card rounded-2xl p-4 border border-rose-500/30 text-rose-400 text-xs text-center">
          {error}
        </div>
      )}

      {/* Report View */}
      {report && (
        <div className="space-y-6">
          {/* Channel Summary Card */}
          <div className="glass-card rounded-2xl p-5 border border-slate-800 flex flex-col md:flex-row items-start md:items-center justify-between gap-5 bg-gradient-to-br from-slate-900/90 to-blue-950/20">
            <div className="flex items-center gap-4">
              <img
                src={report.avatar_url || 'https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=120'}
                alt={report.channel_title || (report as any).channel_name}
                className="w-16 h-16 rounded-2xl object-cover border-2 border-blue-500/30 shadow-lg shrink-0"
              />
              <div>
                <h3 className="text-lg font-bold text-white flex items-center gap-2">
                  <span>{report.channel_title || (report as any).channel_name}</span>
                  <a
                    href={`https://youtube.com/channel/${report.channel_id}`}
                    target="_blank"
                    rel="noreferrer"
                    className="text-slate-400 hover:text-blue-400 transition-colors"
                  >
                    <ExternalLink className="w-4 h-4" />
                  </a>
                </h3>
                <p className="text-xs text-slate-400 mt-0.5 line-clamp-1 max-w-xl">
                  {report.description || 'Không có mô tả kênh.'}
                </p>
                <div className="flex items-center gap-3 mt-2 text-[11px] text-slate-400">
                  <span className="flex items-center gap-1">
                    <Calendar className="w-3.5 h-3.5 text-slate-500" />
                    <span>Thành lập: {report.created_at || (report as any).channel_created_at || 'N/A'}</span>
                  </span>
                  <span>•</span>
                  <span>Quốc gia: {report.country || 'Toàn cầu'}</span>
                </div>
              </div>
            </div>

            {/* Stats Pills Grid */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 w-full md:w-auto">
              <div className="p-3 rounded-xl bg-slate-900/80 border border-slate-800 text-center">
                <div className="text-[10px] text-slate-400 uppercase font-semibold">Subscribers</div>
                <div className="text-base font-bold text-white font-mono mt-0.5">
                  {formatNumber(report.subscribers ?? (report as any).total_subscribers)}
                </div>
              </div>
              <div className="p-3 rounded-xl bg-slate-900/80 border border-slate-800 text-center">
                <div className="text-[10px] text-slate-400 uppercase font-semibold">Tổng Views</div>
                <div className="text-base font-bold text-emerald-400 font-mono mt-0.5">
                  {formatNumber(report.views ?? (report as any).total_views)}
                </div>
              </div>
              <div className="p-3 rounded-xl bg-slate-900/80 border border-slate-800 text-center">
                <div className="text-[10px] text-slate-400 uppercase font-semibold">Số Video</div>
                <div className="text-base font-bold text-indigo-400 font-mono mt-0.5">
                  {(report.videos_count ?? (report as any).total_videos)?.toLocaleString() || '0'}
                </div>
              </div>
              <div className="p-3 rounded-xl bg-slate-900/80 border border-slate-800 text-center">
                <div className="text-[10px] text-slate-400 uppercase font-semibold">Avg Views Gần Đây</div>
                <div className="text-base font-bold text-amber-400 font-mono mt-0.5">
                  {formatNumber(report.avg_views_recent ?? (report as any).avg_recent_views_5)}
                </div>
              </div>
            </div>
          </div>

          {/* Top Tags Cloud */}
          {report.top_tags && report.top_tags.length > 0 && (
            <div className="glass-card rounded-2xl p-4 border border-slate-800 space-y-2">
              <div className="text-xs font-bold text-slate-300 flex items-center gap-1.5 uppercase tracking-wider">
                <Tag className="w-3.5 h-3.5 text-blue-400" />
                <span>Bộ Thẻ Tags Đối Thủ Dùng Nhiều Nhất:</span>
              </div>
              <div className="flex flex-wrap gap-2">
                {report.top_tags.map((t, idx) => (
                  <span
                    key={idx}
                    className="px-2.5 py-1 rounded-lg bg-slate-900/90 border border-slate-700/60 text-xs text-slate-300 font-medium"
                  >
                    #{t.tag} <span className="text-blue-400 font-mono font-bold">({t.count})</span>
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Recent Videos Table */}
          <div className="glass-card rounded-2xl overflow-hidden border border-slate-800">
            <div className="p-4 border-b border-slate-800 flex items-center justify-between">
              <h4 className="text-sm font-bold text-white flex items-center gap-2">
                <VideoIcon className="w-4 h-4 text-blue-400" />
                <span>Video Gần Nhất & Phân Tích Outlier ({report.recent_videos?.length || 0})</span>
              </h4>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs text-slate-300">
                <thead className="bg-slate-900/90 text-slate-400 border-b border-slate-800 uppercase font-semibold text-[11px]">
                  <tr>
                    <th className="p-3.5">Video</th>
                    <th
                      onClick={() => handleSort('views')}
                      className="p-3.5 cursor-pointer hover:text-white transition-colors"
                    >
                      <div className="flex items-center gap-1">
                        <span>Lượt View</span>
                        {sortField === 'views' && (sortOrder === 'asc' ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />)}
                      </div>
                    </th>
                    <th
                      onClick={() => handleSort('published_at')}
                      className="p-3.5 cursor-pointer hover:text-white transition-colors"
                    >
                      <div className="flex items-center gap-1">
                        <span>Ngày Đăng</span>
                        {sortField === 'published_at' && (sortOrder === 'asc' ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />)}
                      </div>
                    </th>
                    <th
                      onClick={() => handleSort('outlier_ratio')}
                      className="p-3.5 cursor-pointer hover:text-white transition-colors"
                    >
                      <div className="flex items-center gap-1">
                        <span>Đột Biến (Outlier)</span>
                        {sortField === 'outlier_ratio' && (sortOrder === 'asc' ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />)}
                      </div>
                    </th>
                    <th className="p-3.5">Xem</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {sortedVideos.map((v) => (
                    <tr key={v.video_id} className="hover:bg-slate-800/40 transition-colors">
                      <td className="p-3.5">
                        <div className="flex items-center gap-3">
                          <img
                            src={v.thumbnail || (v as any).thumbnail_url || `https://i.ytimg.com/vi/${v.video_id}/hqdefault.jpg`}
                            alt={v.title}
                            className="w-16 h-10 rounded-lg object-cover border border-slate-800 shrink-0"
                            onError={(e) => {
                              (e.target as HTMLImageElement).src = `https://i.ytimg.com/vi/${v.video_id}/hqdefault.jpg`;
                            }}
                          />
                          <div className="truncate max-w-md font-medium text-slate-100">
                            {v.title}
                          </div>
                        </div>
                      </td>
                      <td className="p-3.5 font-mono font-bold text-emerald-400">
                        {formatNumber(v.views ?? (v as any).view_count)}
                      </td>
                      <td className="p-3.5 font-mono text-slate-400">
                        {v.published_at?.split('T')[0] || v.published_at || (v as any).published_date_formatted || 'N/A'}
                      </td>
                      <td className="p-3.5">
                        <span
                          className={`px-2 py-0.5 rounded-md font-mono font-bold text-[11px] ${
                            ((v.outlier_ratio ?? (v as any).outlier_score) || 1.0) >= 2.0
                              ? 'bg-rose-500/20 text-rose-400 border border-rose-500/30'
                              : ((v.outlier_ratio ?? (v as any).outlier_score) || 1.0) >= 1.2
                              ? 'bg-amber-500/20 text-amber-400 border border-amber-500/30'
                              : 'bg-slate-800 text-slate-400'
                          }`}
                        >
                          {v.outlier_ratio ? `${v.outlier_ratio.toFixed(1)}x` : (v as any).outlier_score ? `${(v as any).outlier_score.toFixed(1)}x` : '1.0x'}
                        </span>
                      </td>
                      <td className="p-3.5">
                        <a
                          href={`https://youtube.com/watch?v=${v.video_id}`}
                          target="_blank"
                          rel="noreferrer"
                          className="p-1.5 text-slate-400 hover:text-white inline-block"
                        >
                          <ExternalLink className="w-4 h-4" />
                        </a>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
