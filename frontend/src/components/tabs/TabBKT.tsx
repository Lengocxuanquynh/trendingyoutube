import React, { useState, useEffect } from 'react';
import { api } from '../../api/client';
import { BKTCheckResult } from '../../types';
import {
  DollarSign,
  Search,
  CheckCircle2,
  XCircle,
  AlertCircle,
  HelpCircle,
  ShieldCheck,
  Check,
  X,
} from 'lucide-react';

interface TabBKTProps {
  initialTarget?: string;
}

export const TabBKT: React.FC<TabBKTProps> = ({ initialTarget = '' }) => {
  const [targetInput, setTargetInput] = useState(initialTarget);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<BKTCheckResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (initialTarget) {
      setTargetInput(initialTarget);
      handleCheck(initialTarget);
    }
  }, [initialTarget]);

  const handleCheck = async (target = targetInput) => {
    if (!target.trim()) {
      setError('Vui lòng nhập Link Kênh hoặc Link Video cần kiểm tra!');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await api.checkBKT(target.trim());
      setResult(res.result);
    } catch (err: any) {
      setError(err.message || 'Lỗi kiểm tra bật kiếm tiền');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h2 className="text-xl font-bold text-white brand-font flex items-center gap-2">
          <span>💰 Check Bật Kiếm Tiền (BKT Checker)</span>
        </h2>
        <p className="text-xs text-slate-400 mt-0.5">
          Quét chữ ký mã nguồn, cấu trúc quảng cáo và tính năng hội viên để xác định kênh đã bật kiếm tiền chưa
        </p>
      </div>

      {/* Input Box */}
      <div className="glass-card rounded-2xl p-4 border border-slate-800 flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
        <div className="relative flex-1">
          <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400" />
          <input
            type="text"
            value={targetInput}
            onChange={(e) => setTargetInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && !loading && handleCheck()}
            placeholder="Dán Link Kênh (https://youtube.com/@handle) hoặc Link 1 Video bất kỳ..."
            className="w-full pl-10 pr-4 py-2.5 bg-slate-900/90 border border-slate-700 rounded-xl text-sm text-white placeholder-slate-400 focus:outline-none focus:border-blue-500"
          />
        </div>
        <button
          onClick={() => handleCheck()}
          disabled={loading}
          className="px-6 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white text-xs font-bold transition-all shadow-md shadow-emerald-600/20 flex items-center justify-center gap-2"
        >
          {loading ? (
            <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
          ) : (
            <span>Kiểm Tra Ngay 🔍</span>
          )}
        </button>
      </div>

      {error && (
        <div className="glass-card rounded-2xl p-4 border border-rose-500/30 text-rose-400 text-xs text-center">
          {error}
        </div>
      )}

      {/* Result Card */}
      {result && (
        <div className="space-y-5">
          {/* Main Status Banner */}
          <div
            className={`glass-card rounded-2xl p-6 border flex flex-col sm:flex-row items-center justify-between gap-5 ${
              result.is_monetized
                ? 'border-emerald-500/40 bg-gradient-to-r from-emerald-950/20 via-slate-900 to-emerald-950/20'
                : 'border-rose-500/40 bg-gradient-to-r from-rose-950/20 via-slate-900 to-rose-950/20'
            }`}
          >
            <div className="flex items-center gap-4 text-center sm:text-left">
              <div
                className={`w-16 h-16 rounded-2xl flex items-center justify-center shrink-0 ${
                  result.is_monetized
                    ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 shadow-lg shadow-emerald-500/10'
                    : 'bg-rose-500/20 text-rose-400 border border-rose-500/30 shadow-lg shadow-rose-500/10'
                }`}
              >
                {result.is_monetized ? (
                  <CheckCircle2 className="w-9 h-9" />
                ) : (
                  <XCircle className="w-9 h-9" />
                )}
              </div>
              <div>
                <div className="text-xs text-slate-400 font-mono">
                  Kênh: <span className="font-semibold text-slate-200">{result.channel_name || result.channel_id}</span>
                </div>
                <h3
                  className={`text-2xl font-black brand-font tracking-wide mt-1 ${
                    result.is_monetized ? 'text-emerald-400' : 'text-rose-400'
                  }`}
                >
                  {result.is_monetized ? 'KÊNH ĐÃ BẬT KIẾM TIỀN' : 'KÊNH CHƯA BẬT KIẾM TIỀN'}
                </h3>
                <p className="text-xs text-slate-300 mt-1">
                  {result.reason || (result.is_monetized ? 'Phát hiện tín hiệu quảng cáo & đối tác YPP.' : 'Chưa có cấu hình kiếm tiền thương mại.')}
                </p>
              </div>
            </div>

            <div className="p-3.5 rounded-xl bg-slate-900/80 border border-slate-800 text-center shrink-0">
              <div className="text-[10px] text-slate-400 uppercase font-semibold">Độ Tin Cậy</div>
              <div className="text-lg font-bold text-white font-mono mt-0.5">
                {result.confidence || '99%'}
              </div>
            </div>
          </div>

          {/* Signals Breakdown */}
          {result.signals && result.signals.length > 0 && (
            <div className="glass-card rounded-2xl p-5 border border-slate-800 space-y-3">
              <h4 className="text-xs font-bold text-slate-300 uppercase tracking-wider flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-blue-400" />
                <span>Chi Tiết Tín Hiệu Thẩm Định Kỹ Thuật:</span>
              </h4>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {result.signals.map((sig, idx) => (
                  <div
                    key={idx}
                    className="p-3.5 rounded-xl bg-slate-900/80 border border-slate-800 flex items-center justify-between gap-3"
                  >
                    <div>
                      <div className="text-xs font-semibold text-slate-200">{sig.name}</div>
                      <div className="text-[11px] text-slate-400 mt-0.5">{sig.detail}</div>
                    </div>
                    <span
                      className={`px-2 py-0.5 rounded-md font-mono text-[11px] font-bold flex items-center gap-1 ${
                        sig.status
                          ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
                          : 'bg-slate-800 text-slate-500'
                      }`}
                    >
                      {sig.status ? <Check className="w-3 h-3" /> : <X className="w-3 h-3" />}
                      <span>{sig.status ? 'CÓ' : 'KHÔNG'}</span>
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
