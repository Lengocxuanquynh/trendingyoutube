import React, { useState, useEffect } from 'react';
import { api } from '../../api/client';
import { AIEvalData, SpyChannelData } from '../../types';
import {
  Bot,
  Sparkles,
  Download,
  CheckCircle2,
  AlertTriangle,
  Lightbulb,
  Cpu,
  ArrowRight,
  ShieldCheck,
  TrendingUp,
  Search,
  X,
  ExternalLink,
} from 'lucide-react';

interface TabAIProps {
  incomingReport?: SpyChannelData | null;
}

const SAMPLE_CHANNELS = [
  { label: 'SatisVid (Slime ASMR)', query: '@satisvid' },
  { label: 'Master Carpet Cleaning', query: '@mastercleaningasmr' },
  { label: 'Daily Facts (AI Short)', query: '@dailyfacts' },
  { label: 'Pucca Satisfying Videos', query: '@puccasatisfyingvideo' },
];

export const TabAI: React.FC<TabAIProps> = ({ incomingReport }) => {
  const [channelInput, setChannelInput] = useState('');
  const [reportData, setReportData] = useState<any>(incomingReport || null);
  const [loading, setLoading] = useState(false);
  const [loadingStep, setLoadingStep] = useState<string>('');
  const [evaluation, setEvaluation] = useState<AIEvalData | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (incomingReport) {
      setReportData(incomingReport);
      setChannelInput(incomingReport.channel_title || incomingReport.channel_id || '');
      handleEvaluateDirect(incomingReport);
    }
  }, [incomingReport]);

  const handleEvaluateDirect = async (data: any) => {
    setLoading(true);
    setLoadingStep('AI đang thẩm định khả năng Faceless & rủi ro chính sách...');
    setError(null);
    try {
      const res = await api.evaluateChannel(data);
      setEvaluation(res.evaluation);
    } catch (err: any) {
      setError(err.message || 'Lỗi thẩm định AI');
    } finally {
      setLoading(false);
      setLoadingStep('');
    }
  };

  const handleAnalyzeAndEvaluate = async (targetQuery?: string) => {
    const query = (targetQuery !== undefined ? targetQuery : channelInput).trim();
    setError(null);

    // If query is empty but reportData already exists
    if (!query && reportData) {
      return handleEvaluateDirect(reportData);
    }

    if (!query) {
      setError('Vui lòng nhập Link Kênh, @handle, hoặc chọn một kênh mẫu bên dưới để thẩm định!');
      return;
    }

    setLoading(true);
    setError(null);
    try {
      setLoadingStep('1/2: Đang bóc tách thông số & video đối thủ...');
      const spyRes = await api.analyzeCompetitor(query);
      const rep = spyRes.report;
      setReportData(rep);

      setLoadingStep('2/2: AI đang thẩm định khả năng Faceless & rủi ro chính sách...');
      const evalRes = await api.evaluateChannel(rep);
      setEvaluation(evalRes.evaluation);
    } catch (err: any) {
      setError(err.message || 'Lỗi phân tích hoặc thẩm định AI');
    } finally {
      setLoading(false);
      setLoadingStep('');
    }
  };

  const handleClearTarget = () => {
    setReportData(null);
    setEvaluation(null);
    setChannelInput('');
    setError(null);
  };

  const handleExport = async (format: 'md' | 'txt') => {
    if (!evaluation) return;
    try {
      const res = await api.exportEvaluation(evaluation, format);
      alert(`Đã xuất báo cáo: ${res.filename}`);
    } catch (err: any) {
      alert(`Lỗi xuất báo cáo: ${err.message}`);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-white brand-font flex items-center gap-2">
            <span>🧠 AI Thẩm Định Kênh Faceless Chuyên Sâu</span>
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Sử dụng mô hình AI (Gemini / OpenAI / DeepSeek) để phân tích khả năng nhân bản và rủi ro chính sách
          </p>
        </div>

        {evaluation && (
          <div className="flex items-center gap-2">
            <button
              onClick={() => handleExport('md')}
              className="px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium border border-slate-700 flex items-center gap-1.5"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Xuất Markdown (.md)</span>
            </button>
            <button
              onClick={() => handleExport('txt')}
              className="px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium border border-slate-700 flex items-center gap-1.5"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Xuất TXT</span>
            </button>
          </div>
        )}
      </div>

      {/* Target Input & Action Card */}
      <div className="glass-card rounded-2xl p-5 border border-slate-800 space-y-4">
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
          <div className="relative flex-1">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-purple-400" />
            <input
              type="text"
              value={channelInput}
              onChange={(e) => setChannelInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && !loading && handleAnalyzeAndEvaluate()}
              placeholder="Nhập Link Kênh, @handle (vd: @satisvid), Channel ID hoặc Video ID..."
              className="w-full pl-10 pr-4 py-2.5 bg-slate-900/90 border border-slate-700 rounded-xl text-sm text-white placeholder-slate-400 focus:outline-none focus:border-purple-500"
            />
          </div>

          <button
            onClick={() => handleAnalyzeAndEvaluate()}
            disabled={loading}
            className="px-6 py-2.5 rounded-xl bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 disabled:opacity-50 text-white text-xs font-bold transition-all shadow-lg shadow-purple-600/20 flex items-center justify-center gap-2 glow-btn shrink-0 min-w-[190px]"
          >
            {loading ? (
              <>
                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
                <span className="truncate">{loadingStep || 'Đang xử lý...'}</span>
              </>
            ) : (
              <>
                <Sparkles className="w-4 h-4" />
                <span>Bắt Đầu Thẩm Định AI</span>
              </>
            )}
          </button>
        </div>

        {/* Quick Sample Selector */}
        <div className="flex flex-wrap items-center gap-2 pt-1 text-xs">
          <span className="text-slate-400 font-medium">Thử nhanh kênh mẫu:</span>
          {SAMPLE_CHANNELS.map((s, idx) => (
            <button
              key={idx}
              onClick={() => {
                setChannelInput(s.query);
                handleAnalyzeAndEvaluate(s.query);
              }}
              disabled={loading}
              className="px-2.5 py-1 rounded-lg bg-slate-800/80 hover:bg-purple-600/30 hover:border-purple-500/50 text-slate-300 hover:text-white border border-slate-700/60 transition-all font-mono text-[11px]"
            >
              {s.label}
            </button>
          ))}
        </div>

        {/* Target Channel Banner (If Selected) */}
        {reportData && (
          <div className="p-3.5 rounded-xl bg-purple-950/20 border border-purple-500/30 flex items-center justify-between gap-3">
            <div className="flex items-center gap-3 min-w-0">
              <div className="w-10 h-10 rounded-xl bg-purple-500/20 border border-purple-500/30 flex items-center justify-center text-purple-300 shrink-0">
                <Cpu className="w-5 h-5" />
              </div>
              <div className="min-w-0">
                <div className="text-xs font-semibold text-white flex items-center gap-2 truncate">
                  <span>Kênh mục tiêu: {reportData.channel_title || reportData.channel_name || reportData.channel_id}</span>
                  {reportData.channel_id && (
                    <a
                      href={`https://youtube.com/channel/${reportData.channel_id}`}
                      target="_blank"
                      rel="noreferrer"
                      className="text-slate-400 hover:text-white"
                      title="Mở trên YouTube"
                    >
                      <ExternalLink className="w-3.5 h-3.5" />
                    </a>
                  )}
                </div>
                <div className="text-[11px] text-slate-400 mt-0.5 truncate font-mono">
                  ID: {reportData.channel_id} • Subs: {reportData.subscribers?.toLocaleString() || reportData.total_subscribers?.toLocaleString() || 'N/A'} • Views: {reportData.views?.toLocaleString() || reportData.total_views?.toLocaleString() || 'N/A'}
                </div>
              </div>
            </div>

            <button
              onClick={handleClearTarget}
              className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-400 hover:text-white transition-colors text-xs flex items-center gap-1 shrink-0"
              title="Đổi kênh khác"
            >
              <X className="w-3.5 h-3.5" />
              <span className="hidden sm:inline text-[11px]">Đổi kênh</span>
            </button>
          </div>
        )}
      </div>

      {error && (
        <div className="glass-card rounded-2xl p-4 border border-rose-500/30 text-rose-400 text-xs text-center flex items-center justify-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Evaluation Results */}
      {evaluation && (
        <div className="space-y-6">
          {/* Key Metric Gauges */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="glass-card rounded-2xl p-5 border border-slate-800 flex flex-col items-center justify-center text-center">
              <div className="text-xs text-slate-400 uppercase font-semibold mb-2">Điểm Khả Thi Faceless</div>
              <div className="text-4xl font-black text-transparent bg-clip-text bg-gradient-to-r from-blue-400 to-indigo-400 font-mono">
                {evaluation.faceless_score}/100
              </div>
              <div className="w-full bg-slate-800 rounded-full h-2 mt-3 overflow-hidden">
                <div
                  className="bg-blue-500 h-2 rounded-full"
                  style={{ width: `${Math.min(100, evaluation.faceless_score)}%` }}
                ></div>
              </div>
            </div>

            <div className="glass-card rounded-2xl p-5 border border-slate-800 flex flex-col items-center justify-center text-center">
              <div className="text-xs text-slate-400 uppercase font-semibold mb-2">Tiềm Năng Kiếm Tiền</div>
              <div className="text-xl font-bold text-emerald-400 flex items-center gap-2">
                <TrendingUp className="w-5 h-5" />
                <span>{evaluation.monetization_potential || 'Khá Cao'}</span>
              </div>
              <span className="text-[11px] text-slate-500 mt-2">Dựa trên CPM ngách & khả năng nhận tài trợ</span>
            </div>

            <div className="glass-card rounded-2xl p-5 border border-slate-800 flex flex-col items-center justify-center text-center">
              <div className="text-xs text-slate-400 uppercase font-semibold mb-2">Mức Độ Rủi Ro Bản Quyền</div>
              <div className="text-xl font-bold text-amber-400 flex items-center gap-2">
                <ShieldCheck className="w-5 h-5" />
                <span>{evaluation.risk_level || 'Thấp'}</span>
              </div>
              <span className="text-[11px] text-slate-500 mt-2">Rủi ro vi phạm Reused Content</span>
            </div>
          </div>

          {/* AI Summary */}
          {evaluation.summary && (
            <div className="glass-card rounded-2xl p-5 border border-slate-800 space-y-2">
              <div className="text-xs font-bold text-slate-300 uppercase tracking-wider flex items-center gap-2">
                <Bot className="w-4 h-4 text-purple-400" />
                <span>Tổng Quan Thẩm Định Từ Chuyên Gia AI:</span>
              </div>
              <p className="text-xs text-slate-300 leading-relaxed whitespace-pre-line">
                {evaluation.summary}
              </p>
            </div>
          )}

          {/* Pros & Cons Columns */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Pros */}
            <div className="glass-card rounded-2xl p-5 border border-emerald-500/20 bg-emerald-950/10 space-y-3">
              <div className="text-xs font-bold text-emerald-400 flex items-center gap-2 uppercase tracking-wider">
                <CheckCircle2 className="w-4 h-4" />
                <span>Ưu Điểm & Tiềm Năng Bùng Nổ</span>
              </div>
              <ul className="space-y-2 text-xs text-slate-300">
                {(evaluation.pros || []).map((pro, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <span className="text-emerald-400 shrink-0 mt-0.5">•</span>
                    <span>{pro}</span>
                  </li>
                ))}
              </ul>
            </div>

            {/* Cons */}
            <div className="glass-card rounded-2xl p-5 border border-rose-500/20 bg-rose-950/10 space-y-3">
              <div className="text-xs font-bold text-rose-400 flex items-center gap-2 uppercase tracking-wider">
                <AlertTriangle className="w-4 h-4" />
                <span>Thách Thức & Rủi Ro Cần Lưu Ý</span>
              </div>
              <ul className="space-y-2 text-xs text-slate-300">
                {(evaluation.cons || []).map((con, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <span className="text-rose-400 shrink-0 mt-0.5">•</span>
                    <span>{con}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          {/* Suggested Angles & Production Tips */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="glass-card rounded-2xl p-5 border border-slate-800 space-y-3">
              <div className="text-xs font-bold text-blue-400 flex items-center gap-2 uppercase tracking-wider">
                <Lightbulb className="w-4 h-4" />
                <span>Góc Tiếp Cận Độc Đáo Để Chiến Thắng Đối Thủ</span>
              </div>
              <ul className="space-y-2 text-xs text-slate-300">
                {(evaluation.suggested_angles || []).map((ang, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <ArrowRight className="w-3.5 h-3.5 text-blue-400 shrink-0 mt-0.5" />
                    <span>{ang}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="glass-card rounded-2xl p-5 border border-slate-800 space-y-3">
              <div className="text-xs font-bold text-amber-400 flex items-center gap-2 uppercase tracking-wider">
                <Sparkles className="w-4 h-4" />
                <span>Mẹo Sản Xuất Faceless Tối Ưu Tốc Độ</span>
              </div>
              <ul className="space-y-2 text-xs text-slate-300">
                {(evaluation.production_tips || []).map((tip, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <ArrowRight className="w-3.5 h-3.5 text-amber-400 shrink-0 mt-0.5" />
                    <span>{tip}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
