import React, { useState } from 'react';
import { api } from '../../api/client';
import { PolicyCheckResult } from '../../types';
import {
  ShieldAlert,
  ShieldCheck,
  AlertTriangle,
  CheckCircle2,
  Lightbulb,
} from 'lucide-react';

export const TabPolicy: React.FC = () => {
  const [newTitle, setNewTitle] = useState('');
  const [channelName, setChannelName] = useState('');
  const [nicheTopic, setNicheTopic] = useState('');
  const [historyText, setHistoryText] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<PolicyCheckResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleCheck = async () => {
    if (!newTitle.trim()) {
      setError('Vui lòng nhập tiêu đề video dự kiến!');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const history = historyText
        .split('\n')
        .map((t) => t.trim())
        .filter(Boolean);

      const res = await api.checkPolicy(newTitle.trim(), channelName.trim(), nicheTopic.trim(), history);
      setResult(res.result);
    } catch (err: any) {
      setError(err.message || 'Lỗi kiểm duyệt chính sách');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h2 className="text-xl font-bold text-white brand-font flex items-center gap-2">
          <span>🛡️ Kiểm Duyệt Bản Quyền & Chính Sách (Policy Guard)</span>
        </h2>
        <p className="text-xs text-slate-400 mt-0.5">
          Quét nguy cơ vi phạm Reused Content, Repetitious Content và từ khóa hạn chế quảng cáo trước khi bấm đăng
        </p>
      </div>

      {/* Input Form */}
      <div className="glass-card rounded-2xl p-5 border border-slate-800 space-y-4">
        <div>
          <label className="text-xs font-semibold text-slate-300 block mb-1.5">
            Tiêu Đề Video Dự Kiến Xuất Bản: <span className="text-rose-400">*</span>
          </label>
          <input
            type="text"
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            placeholder="vd: 10 Bí Mật Kinh Hoàng Mà Giới Siêu Giàu Không Muốn Bạn Biết..."
            className="w-full px-3.5 py-2.5 bg-slate-900 border border-slate-700 rounded-xl text-sm text-white placeholder-slate-400 focus:outline-none focus:border-blue-500"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="text-xs font-semibold text-slate-300 block mb-1.5">Tên Kênh:</label>
            <input
              type="text"
              value={channelName}
              onChange={(e) => setChannelName(e.target.value)}
              placeholder="vd: Kênh Tài Chính Thông Minh"
              className="w-full px-3.5 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white placeholder-slate-400"
            />
          </div>

          <div>
            <label className="text-xs font-semibold text-slate-300 block mb-1.5">Chủ Đề Ngách:</label>
            <input
              type="text"
              value={nicheTopic}
              onChange={(e) => setNicheTopic(e.target.value)}
              placeholder="vd: Tài chính cá nhân / Lịch sử / Truyện kinh dị"
              className="w-full px-3.5 py-2 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white placeholder-slate-400"
            />
          </div>
        </div>

        <div>
          <label className="text-xs font-semibold text-slate-300 block mb-1.5">
            Lịch Sử Tiêu Đề Các Video Gần Nhất (Giúp phát hiện lặp nội dung Repetitious):
          </label>
          <textarea
            rows={3}
            value={historyText}
            onChange={(e) => setHistoryText(e.target.value)}
            placeholder="5 Bí Mật Về Tiền Bạc&#10;7 Quy Tắc Đầu Tư..."
            className="w-full p-3 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white placeholder-slate-400 font-mono"
          />
        </div>

        <button
          onClick={handleCheck}
          disabled={loading}
          className="w-full py-3 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-bold transition-all shadow-lg shadow-blue-600/20 flex items-center justify-center gap-2 glow-btn"
        >
          {loading ? (
            <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
          ) : (
            <>
              <ShieldAlert className="w-4 h-4" />
              <span>Quét Rủi Ro Chính Sách Bằng AI</span>
            </>
          )}
        </button>

        {error && <div className="text-xs text-rose-400 text-center">{error}</div>}
      </div>

      {/* Result Cards */}
      {result && (
        <div className="space-y-5">
          {/* Status Header */}
          <div
            className={`glass-card rounded-2xl p-6 border flex items-center justify-between gap-4 ${
              result.is_safe
                ? 'border-emerald-500/40 bg-emerald-950/10'
                : 'border-rose-500/40 bg-rose-950/10'
            }`}
          >
            <div className="flex items-center gap-4">
              <div
                className={`w-14 h-14 rounded-2xl flex items-center justify-center shrink-0 ${
                  result.is_safe
                    ? 'bg-emerald-500/20 text-emerald-400'
                    : 'bg-rose-500/20 text-rose-400'
                }`}
              >
                {result.is_safe ? <ShieldCheck className="w-8 h-8" /> : <AlertTriangle className="w-8 h-8" />}
              </div>
              <div>
                <h3
                  className={`text-xl font-bold brand-font ${
                    result.is_safe ? 'text-emerald-400' : 'text-rose-400'
                  }`}
                >
                  {result.is_safe ? 'AN TOÀN - TIÊU ĐỀ HỢP LỆ' : 'CẢNH BÁO NGUY CƠ VI PHẠM'}
                </h3>
                <p className="text-xs text-slate-300 mt-0.5">
                  {result.is_safe
                    ? 'Tiêu đề tuân thủ tốt nguyên tắc cộng đồng và kiếm tiền YouTube.'
                    : 'Phát hiện các điểm có nguy cơ bị phạt thuật toán hoặc hạn chế quảng cáo.'}
                </p>
              </div>
            </div>

            <div className="p-3 rounded-xl bg-slate-900 border border-slate-800 text-center">
              <div className="text-[10px] text-slate-400 uppercase font-semibold">Điểm An Toàn</div>
              <div
                className={`text-2xl font-black font-mono mt-0.5 ${
                  result.risk_score <= 30
                    ? 'text-emerald-400'
                    : result.risk_score <= 60
                    ? 'text-amber-400'
                    : 'text-rose-400'
                }`}
              >
                {100 - result.risk_score}/100
              </div>
            </div>
          </div>

          {/* Violations Details */}
          {result.violations && result.violations.length > 0 && (
            <div className="glass-card rounded-2xl p-5 border border-slate-800 space-y-3">
              <h4 className="text-xs font-bold text-rose-400 uppercase tracking-wider flex items-center gap-2">
                <AlertTriangle className="w-4 h-4" />
                <span>Chi Tiết Điểm Cần Chú Ý:</span>
              </h4>
              <div className="space-y-2">
                {result.violations.map((v, i) => (
                  <div key={i} className="p-3.5 rounded-xl bg-slate-900 border border-slate-800 space-y-1">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-slate-200">{v.rule}</span>
                      <span className="text-[10px] px-2 py-0.5 rounded bg-rose-500/20 text-rose-400 border border-rose-500/30 uppercase font-bold">
                        {v.severity || 'Cảnh báo'}
                      </span>
                    </div>
                    <p className="text-xs text-slate-400">{v.explanation}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Recommendations */}
          {result.recommendations && result.recommendations.length > 0 && (
            <div className="glass-card rounded-2xl p-5 border border-slate-800 space-y-3">
              <h4 className="text-xs font-bold text-blue-400 uppercase tracking-wider flex items-center gap-2">
                <Lightbulb className="w-4 h-4" />
                <span>Khuyến Nghị Sửa Đổi Để An Toàn Tuyệt Đối:</span>
              </h4>
              <ul className="space-y-2 text-xs text-slate-300">
                {result.recommendations.map((rec, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <span className="text-blue-400 font-bold">•</span>
                    <span>{rec}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
