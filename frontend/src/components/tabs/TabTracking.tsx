import React, { useState, useEffect } from 'react';
import { api } from '../../api/client';
import { TrackingChannelItem } from '../../types';
import {
  BarChart3,
  Plus,
  RefreshCw,
  Download,
  Trash2,
  ExternalLink,
  TrendingUp,
  UserPlus,
} from 'lucide-react';

interface TabTrackingProps {
  onQuickSpy: (channelId: string) => void;
  onQuickBKT: (channelId: string) => void;
}

export const TabTracking: React.FC<TabTrackingProps> = ({ onQuickSpy, onQuickBKT }) => {
  const [channels, setChannels] = useState<TrackingChannelItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [syncing, setSyncing] = useState(false);

  // Add Modal State
  const [showAddModal, setShowAddModal] = useState(false);
  const [inputUrl, setInputUrl] = useState('');
  const [nicheTag, setNicheTag] = useState('');
  const [notes, setNotes] = useState('');
  const [addError, setAddError] = useState<string | null>(null);

  const fetchChannels = async () => {
    setLoading(true);
    try {
      const res = await api.getTrackedChannels();
      setChannels(res.channels || []);
    } catch (e) {
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchChannels();
  }, []);

  const handleAddChannel = async () => {
    if (!inputUrl.trim()) {
      setAddError('Vui lòng nhập link kênh!');
      return;
    }
    setAddError(null);
    try {
      await api.addTrackedChannel(inputUrl.trim(), nicheTag.trim(), notes.trim());
      setShowAddModal(false);
      setInputUrl('');
      setNicheTag('');
      setNotes('');
      fetchChannels();
    } catch (err: any) {
      setAddError(err.message || 'Lỗi thêm kênh');
    }
  };

  const handleDelete = async (id: string) => {
    if (!window.confirm('Bạn có chắc muốn xóa kênh này khỏi danh sách theo dõi?')) return;
    try {
      await api.deleteTrackedChannel(id);
      fetchChannels();
    } catch (e) {}
  };

  const handleSyncToday = async () => {
    setSyncing(true);
    try {
      const res = await api.syncTodayTracking();
      if (res.channels) setChannels(res.channels);
      alert('Đã cập nhật chỉ số tăng trưởng hôm nay cho toàn bộ kênh!');
    } catch (err: any) {
      alert(`Lỗi cập nhật: ${err.message}`);
    } finally {
      setSyncing(false);
    }
  };

  const formatNumber = (num?: number) => {
    if (!num) return '0';
    if (num >= 1_000_000) return (num / 1_000_000).toFixed(1) + 'M';
    if (num >= 1_000) return (num / 1_000).toFixed(1) + 'K';
    return num.toLocaleString();
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-white brand-font flex items-center gap-2">
            <span>📊 Bảng Theo Dõi Đối Thủ & Radar Tăng Trưởng</span>
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Giám sát tự động biến động Subscriber, View hàng ngày để bắt kịp sóng đối thủ
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleSyncToday}
            disabled={syncing}
            className="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium border border-slate-700 flex items-center gap-1.5 transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${syncing ? 'animate-spin' : ''}`} />
            <span>Cập Nhật Hôm Nay</span>
          </button>
          <button
            onClick={() => setShowAddModal(true)}
            className="px-3.5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold flex items-center gap-1.5 shadow-md shadow-blue-600/20"
          >
            <Plus className="w-4 h-4" />
            <span>Thêm Kênh Theo Dõi</span>
          </button>
        </div>
      </div>

      {/* Tracked Channels Table */}
      <div className="glass-card rounded-2xl overflow-hidden border border-slate-800">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs text-slate-300">
            <thead className="bg-slate-900/90 text-slate-400 border-b border-slate-800 uppercase font-semibold text-[11px]">
              <tr>
                <th className="p-3.5">Kênh Đối Thủ</th>
                <th className="p-3.5">Subscribers & Tăng Trưởng</th>
                <th className="p-3.5">Tổng Views</th>
                <th className="p-3.5">Số Video</th>
                <th className="p-3.5">Cập Nhật Lần Cuối</th>
                <th className="p-3.5">Thao Tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {loading ? (
                <tr>
                  <td colSpan={6} className="p-10 text-center text-slate-500">
                    Đang nạp dữ liệu...
                  </td>
                </tr>
              ) : channels.length === 0 ? (
                <tr>
                  <td colSpan={6} className="p-10 text-center text-slate-500">
                    Chưa có kênh nào trong danh sách. Bấm "Thêm Kênh Theo Dõi" để bắt đầu giám sát!
                  </td>
                </tr>
              ) : (
                channels.map((ch) => (
                  <tr key={ch.channel_id} className="hover:bg-slate-800/40 transition-colors">
                    <td className="p-3.5">
                      <div className="flex items-center gap-3">
                        <img
                          src={ch.avatar_url || 'https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?w=100'}
                          alt={ch.channel_title}
                          className="w-9 h-9 rounded-full object-cover border border-slate-700 shrink-0"
                        />
                        <div>
                          <div className="font-semibold text-white">{ch.channel_title}</div>
                          <div className="text-[10px] text-slate-500 font-mono truncate max-w-[150px]">
                            {ch.channel_id}
                          </div>
                        </div>
                      </div>
                    </td>

                    <td className="p-3.5">
                      <div className="font-mono font-bold text-slate-100">{formatNumber(ch.subscribers)}</div>
                      {ch.daily_growth_subs !== undefined && ch.daily_growth_subs !== 0 && (
                        <div
                          className={`text-[10px] font-mono flex items-center gap-0.5 mt-0.5 ${
                            ch.daily_growth_subs > 0 ? 'text-emerald-400 font-bold' : 'text-slate-400'
                          }`}
                        >
                          <TrendingUp className="w-3 h-3" />
                          <span>+{formatNumber(ch.daily_growth_subs)} hôm nay</span>
                        </div>
                      )}
                    </td>

                    <td className="p-3.5 font-mono text-emerald-400 font-medium">
                      {formatNumber(ch.views)}
                    </td>

                    <td className="p-3.5 font-mono text-slate-300">
                      {ch.videos?.toLocaleString()}
                    </td>

                    <td className="p-3.5 font-mono text-slate-400 text-[11px]">
                      {ch.last_sync || 'Vừa xong'}
                    </td>

                    <td className="p-3.5">
                      <div className="flex items-center gap-1.5">
                        <button
                          onClick={() => onQuickSpy(ch.channel_id)}
                          className="px-2 py-1 rounded-lg bg-slate-800 hover:bg-blue-600 text-slate-200 hover:text-white transition-colors text-[11px]"
                          title="Phân tích sâu"
                        >
                          Spy
                        </button>
                        <button
                          onClick={() => onQuickBKT(ch.channel_id)}
                          className="px-2 py-1 rounded-lg bg-slate-800 hover:bg-emerald-600 text-slate-200 hover:text-white transition-colors text-[11px]"
                          title="Check BKT"
                        >
                          BKT
                        </button>
                        <button
                          onClick={() => handleDelete(ch.channel_id)}
                          className="p-1 rounded-lg hover:bg-rose-500/20 text-slate-500 hover:text-rose-400 transition-colors"
                          title="Xóa kênh khỏi theo dõi"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add Channel Modal */}
      {showAddModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-sm animate-fadeIn">
          <div className="glass-card rounded-2xl p-6 border border-slate-700 w-full max-w-md space-y-4 bg-slate-900 shadow-2xl">
            <h3 className="text-base font-bold text-white flex items-center gap-2">
              <UserPlus className="w-5 h-5 text-blue-400" />
              <span>Thêm Kênh Đối Thủ Cần Giám Sát</span>
            </h3>

            <div>
              <label className="text-xs text-slate-300 block mb-1">
                Link Kênh hoặc @handle: <span className="text-rose-400">*</span>
              </label>
              <input
                type="text"
                value={inputUrl}
                onChange={(e) => setInputUrl(e.target.value)}
                placeholder="https://youtube.com/@handle"
                className="w-full px-3 py-2 bg-slate-800 border border-slate-700 rounded-xl text-xs text-white"
              />
            </div>

            <div>
              <label className="text-xs text-slate-300 block mb-1">Thẻ Ngách (Tùy chọn):</label>
              <input
                type="text"
                value={nicheTag}
                onChange={(e) => setNicheTag(e.target.value)}
                placeholder="vd: tóm tắt phim, review sách"
                className="w-full px-3 py-2 bg-slate-800 border border-slate-700 rounded-xl text-xs text-white"
              />
            </div>

            <div>
              <label className="text-xs text-slate-300 block mb-1">Ghi Chú:</label>
              <input
                type="text"
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Kênh này đang lên view rất nhanh..."
                className="w-full px-3 py-2 bg-slate-800 border border-slate-700 rounded-xl text-xs text-white"
              />
            </div>

            {addError && <div className="text-xs text-rose-400">{addError}</div>}

            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => setShowAddModal(false)}
                className="px-4 py-2 rounded-xl text-xs text-slate-400 hover:text-white"
              >
                Hủy
              </button>
              <button
                onClick={handleAddChannel}
                className="px-5 py-2 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold shadow-md shadow-blue-600/20"
              >
                Lưu Vào Radar
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
