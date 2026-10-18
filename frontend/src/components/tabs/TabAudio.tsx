import React, { useState, useEffect } from 'react';
import { api } from '../../api/client';
import { AudioItem } from '../../types';
import {
  Music,
  ExternalLink,
  Search,
  Radio,
  Flame,
  Volume2,
} from 'lucide-react';

export const TabAudio: React.FC = () => {
  const [presets, setPresets] = useState<string[]>([]);
  const [selectedPreset, setSelectedPreset] = useState('tiktok');
  const [region, setRegion] = useState('VN');
  const [customQuery, setCustomQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [audioItems, setAudioItems] = useState<AudioItem[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getAudioPresets().then((res) => {
      if (res.presets) setPresets(res.presets);
    }).catch(() => {});
    fetchAudio('tiktok', 'VN');
  }, []);

  const fetchAudio = async (preset = selectedPreset, reg = region, q = customQuery) => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getTrendingAudio(preset, reg, q, 20);
      setAudioItems(res.audio_items || []);
    } catch (err: any) {
      setError(err.message || 'Lỗi lấy danh sách âm thanh');
    } finally {
      setLoading(false);
    }
  };

  const handleSelectPreset = (p: string) => {
    setSelectedPreset(p);
    setCustomQuery('');
    fetchAudio(p, region, '');
  };

  const handleSearch = () => {
    fetchAudio(selectedPreset, region, customQuery.trim());
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-white brand-font flex items-center gap-2">
            <span>🎵 Xu Hướng Âm Thanh & BGM (Audio Trending)</span>
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Săn các đoạn nhạc nền, sound effect và âm thanh Shorts đang viral để kéo tương tác tự nhiên
          </p>
        </div>

        <select
          value={region}
          onChange={(e) => {
            setRegion(e.target.value);
            fetchAudio(selectedPreset, e.target.value, customQuery);
          }}
          className="bg-slate-900 border border-slate-700 text-xs rounded-xl px-3 py-2 text-slate-200 outline-none focus:border-blue-500 font-medium"
        >
          <option value="VN">🇻🇳 Việt Nam (VN)</option>
          <option value="US">🇺🇸 Hoa Kỳ (US)</option>
          <option value="UK">🇬🇧 Anh (UK)</option>
          <option value="JP">🇯🇵 Nhật Bản (JP)</option>
        </select>
      </div>

      {/* Preset Pills & Search Box */}
      <div className="glass-card rounded-2xl p-5 border border-slate-800 space-y-4">
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
            <input
              type="text"
              value={customQuery}
              onChange={(e) => setCustomQuery(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
              placeholder="Tìm nhạc nền theo thể loại (vd: phonk remix, lofi study, kinh dị creepy...)"
              className="w-full pl-10 pr-4 py-2.5 bg-slate-900/90 border border-slate-700 rounded-xl text-sm text-white placeholder-slate-400 focus:outline-none focus:border-blue-500"
            />
          </div>
          <button
            onClick={handleSearch}
            className="px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold flex items-center justify-center gap-1.5 shadow-md"
          >
            <Search className="w-3.5 h-3.5" />
            <span>Tìm Âm Thanh</span>
          </button>
        </div>

        {/* Presets Row */}
        <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-800/80">
          <span className="text-xs text-slate-400 font-medium flex items-center gap-1">
            <Radio className="w-3.5 h-3.5 text-blue-400" />
            <span>Chủ Đề Nhạc:</span>
          </span>
          {(presets.length > 0 ? presets : ['tiktok', 'lofi', 'podcast', 'cinematic', 'gaming', 'sad']).map((p) => (
            <button
              key={p}
              onClick={() => handleSelectPreset(p)}
              className={`px-3 py-1.5 rounded-xl text-xs font-medium capitalize transition-all border ${
                selectedPreset === p && !customQuery
                  ? 'bg-blue-600 text-white border-blue-400 font-bold shadow-md shadow-blue-500/20'
                  : 'bg-slate-900/90 hover:bg-slate-800 text-slate-300 border-slate-800'
              }`}
            >
              🎵 {p}
            </button>
          ))}
        </div>
      </div>

      {/* Grid of Audio Cards */}
      {loading ? (
        <div className="py-16 text-center text-slate-400 glass-card rounded-2xl">
          <div className="inline-block animate-spin rounded-full h-8 w-8 border-4 border-blue-500 border-t-transparent mb-3"></div>
          <p className="text-xs">Đang quét danh sách âm thanh xu hướng...</p>
        </div>
      ) : error ? (
        <div className="py-10 text-center text-rose-400 glass-card rounded-2xl text-xs">
          {error}
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {audioItems.map((item, idx) => (
            <div
              key={idx}
              className="glass-card rounded-2xl p-4 border border-slate-800 hover:border-blue-500/40 transition-all flex items-center gap-3.5 group"
            >
              <div className="w-12 h-12 rounded-xl bg-gradient-to-tr from-blue-600/30 to-purple-600/30 border border-blue-500/20 flex items-center justify-center text-blue-400 shrink-0 group-hover:scale-105 transition-transform">
                <Volume2 className="w-6 h-6" />
              </div>
              <div className="flex-1 min-w-0">
                <h4 className="text-sm font-semibold text-white truncate group-hover:text-blue-400 transition-colors">
                  {item.title}
                </h4>
                <p className="text-xs text-slate-400 truncate mt-0.5">{item.author || 'Tác giả'}</p>
                <div className="flex items-center justify-between mt-2 pt-2 border-t border-slate-800/80 text-[11px]">
                  <span className="text-emerald-400 font-mono font-medium flex items-center gap-1">
                    <Flame className="w-3 h-3 text-amber-500" />
                    <span>{item.usage_count || 'Hot'} video đã dùng</span>
                  </span>
                  <a
                    href={item.youtube_url || '#'}
                    target="_blank"
                    rel="noreferrer"
                    className="text-slate-400 hover:text-white flex items-center gap-1"
                  >
                    <span>Nghe</span>
                    <ExternalLink className="w-3 h-3" />
                  </a>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
