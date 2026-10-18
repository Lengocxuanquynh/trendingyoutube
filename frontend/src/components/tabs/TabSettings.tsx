import React, { useState, useEffect } from 'react';
import { api } from '../../api/client';
import {
  Settings,
  Key,
  Bot,
  ShieldCheck,
  Plus,
  Trash2,
  CheckCircle2,
  Save,
  Check,
  Eye,
  EyeOff,
  Sparkles,
} from 'lucide-react';

export const TabSettings: React.FC = () => {
  const [loading, setLoading] = useState(false);
  const [config, setConfig] = useState<any>({});
  const [ytKeys, setYtKeys] = useState<string[]>([]);
  const [newYtKey, setNewYtKey] = useState('');
  const [testingKey, setTestingKey] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<{ [key: string]: boolean }>({});

  const [aiProvider, setAiProvider] = useState('gemini');
  const [aiKey, setAiKey] = useState('');
  const [aiModel, setAiModel] = useState('gemini-2.5-flash');
  const [showAiKey, setShowAiKey] = useState(false);
  const [quotaSaver, setQuotaSaver] = useState(true);

  const [savedSuccess, setSavedSuccess] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchConfig();
  }, []);

  const fetchConfig = async () => {
    setLoading(true);
    try {
      const res = await api.getConfig();
      if (res.config) {
        setConfig(res.config);
        setYtKeys(res.config.youtube_api_keys_raw || []);
        setAiProvider(res.config.active_ai_provider || 'gemini');
        setAiModel(res.config.app_settings?.ai_model || 'gemini-2.5-flash');
        setQuotaSaver(res.config.app_settings?.quota_saver !== false);
      }
    } catch (e: any) {
      setError(e.message || 'Lỗi tải cấu hình');
    } finally {
      setLoading(false);
    }
  };

  const handleAddYtKey = () => {
    if (!newYtKey.trim()) return;
    if (ytKeys.includes(newYtKey.trim())) {
      alert('Key này đã tồn tại trong danh sách!');
      return;
    }
    setYtKeys([...ytKeys, newYtKey.trim()]);
    setNewYtKey('');
  };

  const handleRemoveYtKey = (index: number) => {
    const updated = ytKeys.filter((_, i) => i !== index);
    setYtKeys(updated);
  };

  const handleTestKey = async (k: string) => {
    setTestingKey(k);
    try {
      await api.testYouTubeKey(k);
      setTestResult((prev) => ({ ...prev, [k]: true }));
    } catch (e) {
      setTestResult((prev) => ({ ...prev, [k]: false }));
    } finally {
      setTestingKey(null);
    }
  };

  const handleSaveConfig = async () => {
    setLoading(true);
    setSavedSuccess(false);
    setError(null);
    try {
      const payload: any = {
        youtube_api_keys: ytKeys,
        active_ai_provider: aiProvider,
        app_settings: {
          ...config.app_settings,
          ai_model: aiModel,
          quota_saver: quotaSaver,
        },
      };

      if (aiKey.trim()) {
        payload.providers = {
          ...config.providers,
          [aiProvider]: {
            ...config.providers?.[aiProvider],
            api_key: aiKey.trim(),
            model: aiModel,
          },
        };
      }

      await api.saveConfig(payload);
      setSavedSuccess(true);
      setTimeout(() => setSavedSuccess(false), 3000);
      fetchConfig();
    } catch (err: any) {
      setError(err.message || 'Lỗi lưu cấu hình');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6 max-w-4xl">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-white brand-font flex items-center gap-2">
            <span>⚙️ Cài Đặt API & Cấu Hình Hệ Thống</span>
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Quản lý vòng xoay YouTube Data API Rotary (vượt hạn mức Quota) và cài đặt mô hình AI
          </p>
        </div>

        <button
          onClick={handleSaveConfig}
          disabled={loading}
          className="px-5 py-2.5 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-bold transition-all shadow-lg shadow-blue-600/20 flex items-center gap-2 glow-btn"
        >
          {savedSuccess ? (
            <>
              <Check className="w-4 h-4 text-emerald-300" />
              <span>Đã Lưu Thành Công!</span>
            </>
          ) : (
            <>
              <Save className="w-4 h-4" />
              <span>Lưu Cấu Hình</span>
            </>
          )}
        </button>
      </div>

      {error && (
        <div className="glass-card rounded-2xl p-4 border border-rose-500/30 text-rose-400 text-xs">
          {error}
        </div>
      )}

      {/* YouTube Data API Rotary Keys */}
      <div className="glass-card rounded-2xl p-6 border border-slate-800 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <Key className="w-5 h-5 text-amber-400" />
            <div>
              <h3 className="text-sm font-bold text-white">Vòng Xoay YouTube Data API v3 (Rotary Pool)</h3>
              <p className="text-[11px] text-slate-400">
                Thêm nhiều key để tự động luân phiên khi hết 10,000 quota/ngày.
              </p>
            </div>
          </div>
          <span className="text-xs font-mono font-bold text-blue-400 bg-blue-500/10 px-2.5 py-1 rounded-lg border border-blue-500/20">
            {ytKeys.length} Keys Đang Kích Hoạt
          </span>
        </div>

        {/* Add Key Row */}
        <div className="flex items-center gap-2 pt-2">
          <input
            type="text"
            value={newYtKey}
            onChange={(e) => setNewYtKey(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleAddYtKey()}
            placeholder="Dán mã YouTube Data API v3 Key (AIzaSy...)"
            className="flex-1 px-3.5 py-2.5 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white placeholder-slate-500 font-mono"
          />
          <button
            onClick={handleAddYtKey}
            className="px-4 py-2.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold flex items-center gap-1.5 border border-slate-700"
          >
            <Plus className="w-4 h-4" />
            <span>Thêm Key</span>
          </button>
        </div>

        {/* Keys List */}
        <div className="space-y-2 pt-2">
          {ytKeys.map((k, idx) => (
            <div
              key={idx}
              className="p-3 rounded-xl bg-slate-900/80 border border-slate-800 flex items-center justify-between gap-3 text-xs"
            >
              <div className="flex items-center gap-2.5 font-mono text-slate-300">
                <span className="text-slate-500 font-bold">#{idx + 1}</span>
                <span className="truncate max-w-sm">{k}</span>
                {idx === 0 && (
                  <span className="text-[10px] px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-400 font-sans font-bold">
                    Mặc Định
                  </span>
                )}
              </div>

              <div className="flex items-center gap-2">
                <button
                  onClick={() => handleTestKey(k)}
                  disabled={testingKey === k}
                  className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 text-[11px] font-medium"
                >
                  {testingKey === k ? 'Đang Test...' : testResult[k] === true ? '✅ Hợp lệ' : testResult[k] === false ? '❌ Lỗi' : 'Kiểm Tra'}
                </button>
                <button
                  onClick={() => handleRemoveYtKey(idx)}
                  className="p-1 rounded-lg hover:bg-rose-500/20 text-slate-500 hover:text-rose-400 transition-colors"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* AI Provider & Models */}
      <div className="glass-card rounded-2xl p-6 border border-slate-800 space-y-4">
        <div className="flex items-center gap-2.5">
          <Bot className="w-5 h-5 text-purple-400" />
          <div>
            <h3 className="text-sm font-bold text-white">Mô Hình AI Thẩm Định (AI Provider)</h3>
            <p className="text-[11px] text-slate-400">
              Chọn bộ não AI cho chức năng Thẩm định Faceless và Tối ưu SEO 3 tầng.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2">
          <div>
            <label className="text-xs text-slate-400 block mb-1">Nhà Cung Cấp AI:</label>
            <select
              value={aiProvider}
              onChange={(e) => setAiProvider(e.target.value)}
              className="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white"
            >
              <option value="gemini">Google Gemini (Khuyên Dùng)</option>
              <option value="openai">OpenAI (ChatGPT)</option>
              <option value="deepseek">DeepSeek AI</option>
            </select>
          </div>

          <div>
            <label className="text-xs text-slate-400 block mb-1">Tên Model:</label>
            <input
              type="text"
              value={aiModel}
              onChange={(e) => setAiModel(e.target.value)}
              placeholder="gemini-2.5-flash / gpt-4o-mini"
              className="w-full px-3 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white font-mono"
            />
          </div>

          <div>
            <label className="text-xs text-slate-400 block mb-1">Cập Nhật API Key:</label>
            <div className="relative">
              <input
                type={showAiKey ? 'text' : 'password'}
                value={aiKey}
                onChange={(e) => setAiKey(e.target.value)}
                placeholder="Để trống nếu không đổi..."
                className="w-full pl-3 pr-8 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white font-mono"
              />
              <button
                type="button"
                onClick={() => setShowAiKey(!showAiKey)}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-white"
              >
                {showAiKey ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Quota Saver Feature */}
      <div className="glass-card rounded-2xl p-6 border border-slate-800 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div>
            <div className="text-sm font-bold text-white">Chế Độ Quota Saver (0 Quota API)</div>
            <div className="text-xs text-slate-400 mt-0.5">
              Ưu tiên kéo xu hướng và tiêu đề qua Web Scraper, chỉ tốn 0 đơn vị YouTube Quota
            </div>
          </div>
        </div>

        <label className="relative inline-flex items-center cursor-pointer">
          <input
            type="checkbox"
            checked={quotaSaver}
            onChange={(e) => setQuotaSaver(e.target.checked)}
            className="sr-only peer"
          />
          <div className="w-11 h-6 bg-slate-800 peer-focus:outline-none rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-[2px] after:left-[2px] after:bg-white after:border-slate-300 after:border after:rounded-full after:h-5 after:w-5 after:transition-all peer-checked:bg-emerald-600"></div>
        </label>
      </div>
    </div>
  );
};
