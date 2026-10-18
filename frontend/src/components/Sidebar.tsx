import React from 'react';
import { TabId } from '../types';
import {
  Home,
  Compass,
  Search,
  Bot,
  Sparkles,
  Music,
  DollarSign,
  ShieldAlert,
  BarChart3,
  Settings,
  Flame,
} from 'lucide-react';

interface SidebarProps {
  currentTab: TabId;
  onSelectTab: (tab: TabId) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ currentTab, onSelectTab }) => {
  const tabs = [
    { id: 'tab-home' as TabId, label: 'Trang Chủ Đề Xuất', icon: Home, badge: 'Hot' },
    { id: 'tab-hunter' as TabId, label: 'Săn Kênh Ngách', icon: Compass },
    { id: 'tab-spy' as TabId, label: 'Phân Tích Đối Thủ', icon: Search },
    { id: 'tab-ai' as TabId, label: 'AI Thẩm Định Kênh', icon: Bot, badge: 'AI' },
    { id: 'tab-seo' as TabId, label: 'Tối Ưu SEO 3 Tầng', icon: Sparkles },
    { id: 'tab-audio' as TabId, label: 'Xu Hướng Âm Thanh', icon: Music },
    { id: 'tab-bkt' as TabId, label: 'Check Bật Kiếm Tiền', icon: DollarSign },
    { id: 'tab-policy' as TabId, label: 'Kiểm Duyệt Bản Quyền', icon: ShieldAlert },
    { id: 'tab-tracking' as TabId, label: 'Theo Dõi Kênh Đối Thủ', icon: BarChart3 },
  ];

  return (
    <aside className="w-64 bg-[#0f172a] border-r border-slate-800/80 flex flex-col shrink-0 select-none">
      {/* Brand Header */}
      <div className="h-16 px-5 border-b border-slate-800 flex items-center gap-3 bg-slate-900/50">
        <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-blue-600 via-indigo-600 to-purple-600 flex items-center justify-center shadow-lg shadow-blue-500/20 text-white font-black text-lg">
          ▶
        </div>
        <div>
          <h1 className="text-sm font-bold text-white tracking-wide brand-font flex items-center gap-1.5">
            NICHE STUDIO <span className="text-[10px] px-1.5 py-0.5 rounded bg-blue-500/20 text-blue-400 font-mono">v9.9</span>
          </h1>
          <p className="text-[11px] text-slate-400">YouTube Pro Workspace</p>
        </div>
      </div>

      {/* Navigation List */}
      <nav className="flex-1 overflow-y-auto p-3 space-y-1">
        <div className="text-[10px] font-bold text-slate-500 px-3 py-2 uppercase tracking-wider">
          Công Cụ Nghiên Cứu
        </div>

        {tabs.map((tab) => {
          const Icon = tab.icon;
          const isActive = currentTab === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => onSelectTab(tab.id)}
              className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-medium transition-all text-left group ${
                isActive
                  ? 'bg-gradient-to-r from-blue-600/25 to-purple-600/15 text-blue-400 border-l-4 border-blue-500 font-semibold shadow-sm'
                  : 'text-slate-300 hover:text-white hover:bg-slate-800/60'
              }`}
            >
              <Icon className={`w-4 h-4 shrink-0 transition-transform ${isActive ? 'text-blue-400 scale-110' : 'text-slate-400 group-hover:text-slate-200'}`} />
              <span className="flex-1 truncate">{tab.label}</span>
              {tab.badge && (
                <span
                  className={`text-[9px] px-1.5 py-0.5 rounded-full font-bold uppercase tracking-wider ${
                    tab.badge === 'Hot'
                      ? 'bg-rose-500/20 text-rose-400 border border-rose-500/30'
                      : 'bg-indigo-500/20 text-indigo-400 border border-indigo-500/30'
                  }`}
                >
                  {tab.badge}
                </span>
              )}
            </button>
          );
        })}

        <div className="pt-3 mt-3 border-t border-slate-800/60">
          <button
            onClick={() => onSelectTab('tab-settings')}
            className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-medium transition-all text-left ${
              currentTab === 'tab-settings'
                ? 'bg-blue-600/20 text-blue-400 border-l-4 border-blue-500 font-semibold'
                : 'text-slate-300 hover:text-white hover:bg-slate-800/60'
            }`}
          >
            <Settings className="w-4 h-4 text-slate-400" />
            <span className="flex-1 font-medium">Cài Đặt API & Cấu Hình</span>
          </button>
        </div>
      </nav>

      {/* Footer Info */}
      <div className="p-4 border-t border-slate-800/80 bg-slate-900/40 text-[11px] text-slate-400 flex items-center justify-between">
        <span>macOS & Windows</span>
        <span className="flex items-center gap-1.5 text-emerald-400 font-medium">
          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></span> TSX Active
        </span>
      </div>
    </aside>
  );
};
