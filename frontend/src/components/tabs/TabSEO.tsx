import React, { useState } from 'react';
import { api } from '../../api/client';
import { SEOCleanData } from '../../types';
import {
  Sparkles,
  Copy,
  Check,
  Download,
  Tag,
  FileText,
  Lightbulb,
} from 'lucide-react';

export const TabSEO: React.FC = () => {
  const [topic, setTopic] = useState('');
  const [rawTagsInput, setRawTagsInput] = useState('');
  const [titlesInput, setTitlesInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<SEOCleanData | null>(null);
  const [copiedField, setCopiedField] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleOptimize = async () => {
    if (!topic.trim()) {
      setError('Vui lòng nhập chủ đề ngách video!');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const tags = rawTagsInput
        .split(/[,;\n]/)
        .map((t) => t.trim())
        .filter(Boolean);
      const titles = titlesInput
        .split('\n')
        .map((t) => t.trim())
        .filter(Boolean);

      const res = await api.optimizeSEO(topic.trim(), tags, titles);
      setResult(res.seo);
    } catch (err: any) {
      setError(err.message || 'Lỗi tối ưu SEO');
    } finally {
      setLoading(false);
    }
  };

  const copyToClipboard = (text: string, fieldName: string) => {
    navigator.clipboard.writeText(text);
    setCopiedField(fieldName);
    setTimeout(() => setCopiedField(null), 2000);
  };

  const handleExport = async () => {
    if (!result) return;
    try {
      const res = await api.exportSEO(result);
      alert(`Đã xuất file SEO: ${res.filename}`);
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
            <span>🚀 Tối Ưu SEO 3 Tầng (SEO Cleaner & Generator)</span>
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Lọc thẻ tags rác, chống nhồi nhét từ khóa và tạo tiêu đề High-CTR chuẩn thuật toán
          </p>
        </div>

        {result && (
          <button
            onClick={handleExport}
            className="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium border border-slate-700 flex items-center gap-1.5"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Xuất Gói SEO (.txt)</span>
          </button>
        )}
      </div>

      {/* Input Form */}
      <div className="glass-card rounded-2xl p-5 border border-slate-800 space-y-4">
        <div>
          <label className="text-xs font-semibold text-slate-300 block mb-1.5">
            Chủ Đề Ngách / Từ Khóa Trọng Tâm: <span className="text-rose-400">*</span>
          </label>
          <input
            type="text"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="vd: Tóm tắt sách Đắc Nhân Tâm, Hướng dẫn dựng video AI, Truyện ma làng quê..."
            className="w-full px-3.5 py-2.5 bg-slate-900 border border-slate-700 rounded-xl text-sm text-white placeholder-slate-400 focus:outline-none focus:border-blue-500"
          />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="text-xs font-semibold text-slate-300 block mb-1.5">
              Thẻ Tags Thô (Cách nhau bằng dấu phẩy hoặc xuống dòng):
            </label>
            <textarea
              rows={4}
              value={rawTagsInput}
              onChange={(e) => setRawTagsInput(e.target.value)}
              placeholder="dac nhan tam, sach noi, review sach, sach hay moi ngay, phat trien ban than..."
              className="w-full p-3 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white placeholder-slate-400 focus:outline-none focus:border-blue-500 font-mono"
            />
          </div>

          <div>
            <label className="text-xs font-semibold text-slate-300 block mb-1.5">
              Tiêu Đề Dự Kiến Hoặc Tiêu Đề Của Đối Thủ (Mỗi dòng 1 tiêu đề):
            </label>
            <textarea
              rows={4}
              value={titlesInput}
              onChange={(e) => setTitlesInput(e.target.value)}
              placeholder="Bài Học Đắt Giá Từ Cuốn Sách Bán Chạy Nhất Thế Giới&#10;5 Nguyên Tắc Giao Tiếp Khiến Ai Cũng Quý Bạn..."
              className="w-full p-3 bg-slate-900 border border-slate-700 rounded-xl text-xs text-white placeholder-slate-400 focus:outline-none focus:border-blue-500"
            />
          </div>
        </div>

        <button
          onClick={handleOptimize}
          disabled={loading}
          className="w-full py-3 rounded-xl bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white text-xs font-bold transition-all shadow-lg shadow-blue-600/20 flex items-center justify-center gap-2 glow-btn"
        >
          {loading ? (
            <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
          ) : (
            <>
              <Sparkles className="w-4 h-4" />
              <span>Tối Ưu Hóa SEO Bằng AI</span>
            </>
          )}
        </button>

        {error && <div className="text-xs text-rose-400 text-center">{error}</div>}
      </div>

      {/* Result Cards */}
      {result && (
        <div className="space-y-5">
          {/* High-CTR Titles */}
          <div className="glass-card rounded-2xl p-5 border border-slate-800 space-y-3">
            <div className="flex items-center justify-between">
              <h4 className="text-xs font-bold text-amber-400 uppercase tracking-wider flex items-center gap-2">
                <Lightbulb className="w-4 h-4" />
                <span>Tiêu Đề Tối Ưu Tỷ Lệ Nhấp (High-CTR Hook):</span>
              </h4>
              <span className="text-[11px] text-slate-500 font-mono">Chuẩn A/B Testing</span>
            </div>

            <div className="space-y-2">
              {(result.high_ctr_titles || []).map((t, idx) => (
                <div
                  key={idx}
                  className="p-3 rounded-xl bg-slate-900/80 border border-slate-800 flex items-center justify-between gap-3 group hover:border-blue-500/40 transition-colors"
                >
                  <span className="text-sm font-medium text-slate-100 flex items-center gap-2.5">
                    <span className="text-xs font-bold text-blue-400 font-mono">#{idx + 1}</span>
                    <span>{t}</span>
                  </span>
                  <button
                    onClick={() => copyToClipboard(t, `title-${idx}`)}
                    className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 transition-colors text-xs flex items-center gap-1 shrink-0"
                  >
                    {copiedField === `title-${idx}` ? (
                      <Check className="w-3.5 h-3.5 text-emerald-400" />
                    ) : (
                      <Copy className="w-3.5 h-3.5" />
                    )}
                    <span>Copy</span>
                  </button>
                </div>
              ))}
            </div>
          </div>

          {/* Cleaned Tags */}
          <div className="glass-card rounded-2xl p-5 border border-slate-800 space-y-3">
            <div className="flex items-center justify-between">
              <h4 className="text-xs font-bold text-emerald-400 uppercase tracking-wider flex items-center gap-2">
                <Tag className="w-4 h-4" />
                <span>Thẻ Tags Đã Làm Sạch (Không Trùng Lặp, Chuẩn 500 Ký Tự):</span>
              </h4>
              <button
                onClick={() => copyToClipboard(result.tags_string, 'all-tags')}
                className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-300 font-medium flex items-center gap-1"
              >
                {copiedField === 'all-tags' ? (
                  <Check className="w-3.5 h-3.5 text-emerald-400" />
                ) : (
                  <Copy className="w-3.5 h-3.5" />
                )}
                <span>Sao Chép Toàn Bộ Tags</span>
              </button>
            </div>

            <div className="flex flex-wrap gap-2">
              {(result.seo_tags || []).map((tag, idx) => (
                <span
                  key={idx}
                  className="px-2.5 py-1 rounded-lg bg-slate-900 border border-slate-700/80 text-xs text-slate-300 font-medium"
                >
                  #{tag}
                </span>
              ))}
            </div>

            <div className="p-3 bg-slate-900/90 rounded-xl border border-slate-800 text-xs text-slate-400 font-mono break-all select-all">
              {result.tags_string}
            </div>
          </div>

          {/* Optimized Description */}
          {result.optimized_description && (
            <div className="glass-card rounded-2xl p-5 border border-slate-800 space-y-2">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-bold text-blue-400 uppercase tracking-wider flex items-center gap-2">
                  <FileText className="w-4 h-4" />
                  <span>Mô Tả Video Mẫu (Description):</span>
                </h4>
                <button
                  onClick={() => copyToClipboard(result.optimized_description, 'desc')}
                  className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-300 font-medium flex items-center gap-1"
                >
                  {copiedField === 'desc' ? (
                    <Check className="w-3.5 h-3.5 text-emerald-400" />
                  ) : (
                    <Copy className="w-3.5 h-3.5" />
                  )}
                  <span>Copy Mô Tả</span>
                </button>
              </div>
              <pre className="p-4 bg-slate-900/90 rounded-xl border border-slate-800 text-xs text-slate-300 font-sans whitespace-pre-wrap leading-relaxed">
                {result.optimized_description}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
