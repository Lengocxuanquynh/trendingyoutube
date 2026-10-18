import {
  Video,
  HunterCriteria,
  HunterChannel,
  HunterProgress,
  SpyChannelData,
  AIEvalData,
  SEOCleanData,
  AudioItem,
  BKTCheckResult,
  PolicyCheckResult,
  TrackingChannelItem,
  SettingsData,
} from '../types';

const API_BASE = '/api';

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const errorData = await res.json().catch(() => ({}));
    throw new Error(errorData.error || `Lỗi máy chủ (${res.status})`);
  }
  const data = await res.json();
  if (data.success === false) {
    throw new Error(data.error || 'Thao tác không thành công');
  }
  return data;
}

export const api = {
  // Tab 1: Homepage Trending
  getTrending: async (region = 'VN', query = '', limit = 18): Promise<{ videos: Video[]; hot_keywords: (string | [string, number])[] }> => {
    const params = new URLSearchParams({ region, limit: String(limit) });
    if (query) params.set('query', query);
    const res = await fetch(`${API_BASE}/homepage/trending?${params.toString()}`);
    return handleResponse(res);
  },

  // Tab 2: Auto Hunter
  startHunter: async (seedKeyword: string, criteria: Partial<HunterCriteria>, targetCount = 10) => {
    const res = await fetch(`${API_BASE}/hunter/start`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ seed_keyword: seedKeyword, target_count: targetCount, ...criteria }),
    });
    return handleResponse(res);
  },

  getHunterStatus: async (): Promise<{ is_running: boolean; progress?: any; results: HunterChannel[]; error?: string }> => {
    const res = await fetch(`${API_BASE}/hunter/status`);
    return handleResponse(res);
  },

  stopHunter: async () => {
    const res = await fetch(`${API_BASE}/hunter/stop`, { method: 'POST' });
    return handleResponse(res);
  },

  exportHunterCSV: async (channels: HunterChannel[]) => {
    const res = await fetch(`${API_BASE}/hunter/export`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ channels }),
    });
    return handleResponse<{ file_path: string; filename: string }>(res);
  },

  // Tab 3: Spy Analyzer
  analyzeCompetitor: async (channelInput: string, maxVideos = 30): Promise<{ report: SpyChannelData }> => {
    const res = await fetch(`${API_BASE}/spy/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ channel_input: channelInput, max_videos: maxVideos }),
    });
    return handleResponse(res);
  },

  exportSpyCSV: async (report: any) => {
    const res = await fetch(`${API_BASE}/spy/export`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ report }),
    });
    return handleResponse<{ file_path: string; filename: string }>(res);
  },

  // Tab 4: AI Evaluation
  evaluateChannel: async (reportData: any): Promise<{ evaluation: AIEvalData }> => {
    const res = await fetch(`${API_BASE}/ai/evaluate-channel`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ report_data: reportData }),
    });
    return handleResponse(res);
  },

  exportEvaluation: async (evaluation: any, format = 'md') => {
    const res = await fetch(`${API_BASE}/ai/export-evaluation`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ evaluation, format }),
    });
    return handleResponse<{ file_path: string; filename: string }>(res);
  },

  // Tab 5: SEO Cleaner
  optimizeSEO: async (nicheTopic: string, rawTags: string[], videoTitles: string[]): Promise<{ seo: SEOCleanData }> => {
    const res = await fetch(`${API_BASE}/seo/optimize`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ niche_topic: nicheTopic, raw_tags: rawTags, video_titles: videoTitles }),
    });
    return handleResponse(res);
  },

  exportSEO: async (seo: any) => {
    const res = await fetch(`${API_BASE}/seo/export`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ seo }),
    });
    return handleResponse<{ file_path: string; filename: string }>(res);
  },

  // Tab 6: Audio Trends
  getAudioPresets: async (): Promise<{ presets: string[] }> => {
    const res = await fetch(`${API_BASE}/audio/presets`);
    return handleResponse(res);
  },

  getTrendingAudio: async (niche = 'tiktok', region = 'VN', query = '', limit = 20): Promise<{ audio_items: AudioItem[] }> => {
    const params = new URLSearchParams({ niche, region, limit: String(limit) });
    if (query) params.set('query', query);
    const res = await fetch(`${API_BASE}/audio/trending?${params.toString()}`);
    return handleResponse(res);
  },

  // Tab 7: BKT Checker
  checkBKT: async (target: string): Promise<{ result: BKTCheckResult }> => {
    const res = await fetch(`${API_BASE}/bkt/check`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ target }),
    });
    return handleResponse(res);
  },

  // Tab 8: Policy Guard
  checkPolicy: async (newTitle: string, channelName = '', nicheTopic = '', history: string[] = []): Promise<{ result: PolicyCheckResult }> => {
    const res = await fetch(`${API_BASE}/policy/check`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ new_title: newTitle, channel_name: channelName, niche_topic: nicheTopic, channel_history: history }),
    });
    return handleResponse(res);
  },

  // Tab 9: Tracking Database
  getTrackedChannels: async (order = 'delta_sub_today DESC'): Promise<{ channels: TrackingChannelItem[] }> => {
    const res = await fetch(`${API_BASE}/tracking/channels?order=${encodeURIComponent(order)}`);
    return handleResponse(res);
  },

  addTrackedChannel: async (channelInput: string, nicheTag = '', notes = ''): Promise<{ channel: TrackingChannelItem }> => {
    const res = await fetch(`${API_BASE}/tracking/channels`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ channel_input: channelInput, niche_tag: nicheTag, notes }),
    });
    return handleResponse(res);
  },

  deleteTrackedChannel: async (channelId: string) => {
    const res = await fetch(`${API_BASE}/tracking/channels/${channelId}`, { method: 'DELETE' });
    return handleResponse(res);
  },

  syncTodayTracking: async (): Promise<{ summary: any; channels: TrackingChannelItem[] }> => {
    const res = await fetch(`${API_BASE}/tracking/update-today`, { method: 'POST' });
    return handleResponse(res);
  },

  // Tab 10: Settings
  getConfig: async (): Promise<{ config: any }> => {
    const res = await fetch(`${API_BASE}/config`);
    return handleResponse(res);
  },

  saveConfig: async (configData: any) => {
    const res = await fetch(`${API_BASE}/config`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(configData),
    });
    return handleResponse(res);
  },

  testYouTubeKey: async (key: string) => {
    const res = await fetch(`${API_BASE}/settings/test-key`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ key }),
    });
    return handleResponse(res);
  },
};
