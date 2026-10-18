import React, { useState } from 'react';
import { TabId, SpyChannelData } from './types';
import { Sidebar } from './components/Sidebar';
import { Header } from './components/Header';

import { TabHome } from './components/tabs/TabHome';
import { TabHunter } from './components/tabs/TabHunter';
import { TabSpy } from './components/tabs/TabSpy';
import { TabAI } from './components/tabs/TabAI';
import { TabSEO } from './components/tabs/TabSEO';
import { TabAudio } from './components/tabs/TabAudio';
import { TabBKT } from './components/tabs/TabBKT';
import { TabPolicy } from './components/tabs/TabPolicy';
import { TabTracking } from './components/tabs/TabTracking';
import { TabSettings } from './components/tabs/TabSettings';

export const App: React.FC = () => {
  const [currentTab, setCurrentTab] = useState<TabId>('tab-home');

  // Cross-tab interaction payloads
  const [spyTarget, setSpyTarget] = useState<string>('');
  const [bktTarget, setBktTarget] = useState<string>('');
  const [aiReportData, setAiReportData] = useState<SpyChannelData | null>(null);
  const [hunterSeed, setHunterSeed] = useState<string>('');

  const handleQuickSpy = (target: string) => {
    setSpyTarget(target);
    setCurrentTab('tab-spy');
  };

  const handleQuickBKT = (target: string) => {
    setBktTarget(target);
    setCurrentTab('tab-bkt');
  };

  const handleSendToAI = (report: SpyChannelData) => {
    setAiReportData(report);
    setCurrentTab('tab-ai');
  };

  const handleQuickHunter = (keyword: string) => {
    setHunterSeed(keyword);
    setCurrentTab('tab-hunter');
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[#090d16] text-slate-100 font-sans">
      {/* 1. Left Sidebar Navigation */}
      <Sidebar currentTab={currentTab} onSelectTab={setCurrentTab} />

      {/* 2. Main Work Area */}
      <div className="flex-1 flex flex-col h-full overflow-hidden">
        {/* Top Header */}
        <Header quotaSaverActive={true} />

        {/* Dynamic Tab Body */}
        <main className="flex-1 overflow-y-auto p-6 md:p-8 space-y-6">
          {currentTab === 'tab-home' && (
            <TabHome onQuickSpy={handleQuickSpy} />
          )}

          {currentTab === 'tab-hunter' && (
            <TabHunter
              initialKeyword={hunterSeed}
              onQuickSpy={handleQuickSpy}
              onQuickBKT={handleQuickBKT}
            />
          )}

          {currentTab === 'tab-spy' && (
            <TabSpy
              initialTarget={spyTarget}
              onSendToAI={handleSendToAI}
            />
          )}

          {currentTab === 'tab-ai' && (
            <TabAI incomingReport={aiReportData} />
          )}

          {currentTab === 'tab-seo' && <TabSEO />}

          {currentTab === 'tab-audio' && <TabAudio />}

          {currentTab === 'tab-bkt' && (
            <TabBKT initialTarget={bktTarget} />
          )}

          {currentTab === 'tab-policy' && <TabPolicy />}

          {currentTab === 'tab-tracking' && (
            <TabTracking
              onQuickSpy={handleQuickSpy}
              onQuickBKT={handleQuickBKT}
            />
          )}

          {currentTab === 'tab-settings' && <TabSettings />}
        </main>
      </div>
    </div>
  );
};

export default App;
