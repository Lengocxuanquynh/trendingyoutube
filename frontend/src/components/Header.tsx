import React from 'react';
import { ShieldCheck, Zap } from 'lucide-react';

interface HeaderProps {
  quotaSaverActive?: boolean;
}

export const Header: React.FC<HeaderProps> = ({ quotaSaverActive = true }) => {
  return (
    <header className="h-16 px-6 glass-header flex items-center justify-between shrink-0 select-none">
      <div className="flex items-center gap-3">
        <span className="text-sm font-semibold text-slate-100 brand-font tracking-wide">
          YouTube Niche & Analyze Studio
        </span>
        <span className="text-xs text-slate-600">|</span>
        <span className="text-xs text-slate-400 hidden sm:inline">
          Tối ưu đề xuất & Thẩm định Faceless tự động
        </span>
      </div>

      <div className="flex items-center gap-3 text-xs">
        <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-900/90 border border-slate-700/80 text-slate-300 shadow-sm">
          <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
          <span className="text-slate-400">Quota Saver:</span>
          <span className="text-emerald-400 font-bold font-mono">
            {quotaSaverActive ? '100% Active' : 'Off'}
          </span>
        </div>

        <div className="flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-blue-500/10 border border-blue-500/20 text-blue-400 font-medium">
          <Zap className="w-3.5 h-3.5 text-amber-400" />
          <span className="font-mono text-[11px]">TSX Edition</span>
        </div>
      </div>
    </header>
  );
};
